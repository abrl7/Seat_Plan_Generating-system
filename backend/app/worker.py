"""The worker: a separate program that sends the emails in the queue.

It also looks at the clock, and fills the queue itself when it is time.

python -m app.worker

It needs the same database as the API, and runs until you press Ctrl+C. You can stop
it at any moment, because the queue is in the database.
"""

import logging
import signal
import threading
from datetime import timedelta

from sqlalchemy import or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app import clock
from app.config import settings
from app.database import SessionLocal
from app.models import Email, Exam, ExamDay, SeatPlan, WorkerStatus
from app.services import email_timer
from app.services.mailer import EmailRefused, MailerProblem, create_mailer

CHECK_EVERY = 5  # seconds
MAX_ATTEMPTS = 3
RETRY_AFTER = timedelta(minutes=5)
PAUSE = timedelta(minutes=1)  # after a problem with the mail server
# An email that is "sending" for this long belongs to a worker that crashed.
STUCK_AFTER = timedelta(minutes=10)

logger = logging.getLogger("worker")


def send_next(db: Session, mailer) -> bool:
    """Send one email. False if none is waiting.

    Each step is saved before the next one. If the worker crashes after the server took
    the email but before we saved "sent", the email goes out twice. The other way round
    it could get lost, and a student without a seat is worse than one with two emails.
    """
    email = _claim(db)
    if email is None:
        return False
    held_on, start_time = db.execute(
        select(ExamDay.held_on, Exam.start_time)
        .join(Exam, ExamDay.exam_id == Exam.id)
        .where(ExamDay.id == email.exam_day_id)
    ).one()
    db.commit()  # keep no transaction open while we wait for the mail server
    try:
        if clock.now() >= clock.exam_start(held_on, start_time):
            raise EmailRefused("The exam had already started.", is_final=True)
        mailer.send(email)
    except EmailRefused as error:
        email.error = str(error)[:500]
        if error.is_final or email.attempts >= MAX_ATTEMPTS:
            email.status = "failed"
        else:
            email.status = "waiting"
            email.send_after = clock.now() + RETRY_AFTER
    except MailerProblem:
        # Not this email's fault, so it doesn't count as an attempt.
        email.status = "waiting"
        email.attempts -= 1
        db.commit()
        raise
    except Exception as error:
        # A mistake in our code. It must not stop the emails of everyone else.
        logger.exception("Email %s could not be sent.", email.id)
        email.status = "failed"
        email.error = f"Unexpected error: {error}"[:500]
    else:
        email.status = "sent"
        email.sent_at = clock.now()
        email.error = None
    db.commit()
    return True


def _claim(db: Session) -> Email | None:
    """Take one email, so that no other worker sends it too."""
    now = clock.now()
    db.execute(
        update(Email)
        .where(Email.status == "sending", Email.started_at < now - STUCK_AFTER)
        .values(status="waiting")
    )
    email = db.scalar(
        select(Email)
        .where(
            # Only while the plan is still the one that the email was written for.
            or_(
                Email.student_id.is_(None),
                select(SeatPlan.id)
                .where(
                    SeatPlan.exam_day_id == Email.exam_day_id,
                    SeatPlan.version == Email.plan_version,
                )
                .exists(),
            ),
            Email.status == "waiting",
            Email.mode == settings.email_mode,
            Email.send_after <= now,
        )
        # Reminders to admins first: they are few, and can't wait.
        .order_by(Email.student_id.is_not(None), Email.id)
        .limit(1)
        # SKIP LOCKED: if another worker is just taking this one, look at the next.
        .with_for_update(of=Email, skip_locked=True)
    )
    if email:
        email.status = "sending"
        email.started_at = now
        email.attempts += 1
    db.commit()
    return email


def report(db: Session, problem: str | None) -> None:
    """Tell the website that the worker is running, and what is wrong, if anything."""
    values = {
        "seen_at": clock.now(),
        "mode": settings.email_mode,
        "problem": problem,
    }
    db.execute(
        insert(WorkerStatus)
        .values(id=1, **values)
        .on_conflict_do_update(index_elements=["id"], set_=values)
    )
    db.commit()


def run(stop: threading.Event) -> None:
    mailer = create_mailer(settings)
    logger.info("Started. Emails go to: %s", settings.email_target)
    problem = None
    resume_at = clock.now()
    while not stop.is_set():
        try:
            with SessionLocal() as db:
                report(db, problem)
                email_timer.run_timers(db)
                if clock.now() >= resume_at:
                    send_waiting(db, mailer, stop)
                    problem = None
        except MailerProblem as error:
            problem = str(error)
            resume_at = clock.now() + PAUSE
            logger.error("%s Trying again in a minute.", problem)
            continue  # tell the website at once
        except OperationalError:
            logger.error("The database can't be reached. Trying again soon.")
        mailer.close()
        stop.wait(CHECK_EVERY)
    mailer.close()
    logger.info("Stopped.")


def send_waiting(db: Session, mailer, stop: threading.Event) -> None:
    """Send until the queue is empty."""
    sent = 0
    last_report = clock.now()
    while not stop.is_set() and send_next(db, mailer):
        sent += 1
        if clock.now() - last_report > timedelta(seconds=CHECK_EVERY):
            report(db, None)
            email_timer.run_timers(db)
            last_report = clock.now()
    if sent:
        logger.info("Handled %s emails.", sent)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    stop = threading.Event()
    # Finish the current email first, instead of stopping in the middle of it.
    for name in (signal.SIGINT, signal.SIGTERM):
        signal.signal(name, lambda *_: stop.set())
    run(stop)


if __name__ == "__main__":
    main()
