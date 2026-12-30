import { useCallback, useEffect, useState } from 'react'
import { useParams } from 'react-router'
import { getEmailStatus, sendEmails } from '../api.js'
import ConfirmButton from '../components/ConfirmButton.jsx'
import EmailTime from '../components/EmailTime.jsx'
import PageHeader, { PageError } from '../components/PageHeader.jsx'
import { formatDate } from '../dates.js'

const REFRESH_EVERY = 3000 // milliseconds

const emailText = (count) => (count === 1 ? '1 email' : `${count} emails`)

// Sends students their seats by email, and shows who was told and who wasn't.
export default function SeatEmails() {
  const { dayId } = useParams()
  const [status, setStatus] = useState(null)
  const [error, setError] = useState('')

  const load = useCallback(
    () =>
      getEmailStatus(dayId).then(
        (result) => {
          setStatus(result)
          setError('')
        },
        (problem) => setError(problem.message),
      ),
    [dayId],
  )

  useEffect(() => {
    load()
  }, [load])

  // The worker sends in the background, so keep asking while emails are waiting.
  // Each answer or error starts the next wait, so requests never pile up.
  useEffect(() => {
    if (!status?.waiting) return
    const timer = setTimeout(load, REFRESH_EVERY)
    return () => clearTimeout(timer)
  }, [status, error, load])

  if (!status) {
    if (!error) return <p>Loading…</p>
    return (
      <PageError message={error} to={`/exams/days/${dayId}`} label="Back to the date" />
    )
  }

  const { to_send, waiting, sent, failed, no_address } = status
  const count = to_send + failed.length

  async function handleSend() {
    await sendEmails(dayId)
    await load()
  }

  return (
    <>
      <PageHeader
        title="Emails to students"
        trail={[
          { to: '/exams', label: 'All exams' },
          { to: `/exams/${status.exam_id}`, label: status.exam_name },
          { to: `/exams/days/${dayId}`, label: formatDate(status.held_on) },
        ]}
      />
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <Target status={status} />
      <WorkerWarning status={status} />

      <ul className="counts" aria-live="polite">
        <Count label="Need an email" value={to_send} />
        <Count label="Waiting to be sent" value={waiting} />
        <Count label="Sent" value={sent} />
        <Count label="Failed" value={failed.length} />
        <Count label="No email address" value={no_address.length} />
      </ul>

      {status.has_started ? (
        <p className="hint">This exam has already started, so no more emails are sent.</p>
      ) : status.is_outdated ? (
        <p className="error">
          The seat plan is out of date. Update and publish it again before you send emails.
        </p>
      ) : count > 0 ? (
        <ConfirmButton
          // A new question if the numbers change while it is open.
          key={count}
          label={to_send === 0 ? 'Try the failed emails again' : 'Send emails'}
          question={confirmQuestion(status, count)}
          onConfirm={handleSend}
        />
      ) : (
        <p className="hint">
          {waiting > 0
            ? 'You can leave this page. The emails are sent in the background.'
            : 'Nobody needs an email at the moment.'}
        </p>
      )}

      {!status.has_started && <EmailTime dayId={dayId} status={status} onSaved={load} />}

      <Students title="Failed" students={failed}>
        Correct the address in the student list, or tell these students another way.
      </Students>
      <Students title="No email address" students={no_address}>
        Add an address in the student list, or tell these students another way.
      </Students>
    </>
  )
}

function confirmQuestion({ mode, test_address }, count) {
  if (mode === 'files') return `Write ${emailText(count)} to files? Nothing is sent.`
  if (mode === 'test') return `Send ${emailText(count)} to ${test_address}?`
  return `Send ${emailText(count)} to students? You can't take them back.`
}

function Target({ status }) {
  if (status.mode === 'students') return null
  return (
    <div className="notice">
      <p>
        <strong>Test mode.</strong>{' '}
        {status.mode === 'files'
          ? 'Emails are only written to files in backend/outbox.'
          : `All emails go to ${status.test_address}, and none to students.`}
      </p>
    </div>
  )
}

function WorkerWarning({ status }) {
  let text = null
  if (!status.is_worker_running) {
    text = 'The program that sends emails is not running. Emails wait until it starts.'
  } else if (status.worker_problem) {
    text = status.worker_problem
  }
  if (!text) return null
  return (
    <div className="notice warning" role="alert">
      <p>{text}</p>
    </div>
  )
}

function Count({ label, value }) {
  return (
    <li>
      <strong>{value}</strong> {label}
    </li>
  )
}

function Students({ title, students, children }) {
  if (students.length === 0) return null
  return (
    <section>
      <h2>
        {title} ({students.length})
      </h2>
      <p className="hint">{children}</p>
      <ul className="items">
        {students.map((student) => (
          <li key={student.student_id}>
            <div className="open">
              {student.roll_number} {student.full_name}
              <div className="details">
                {[student.room, student.address, student.error].filter(Boolean).join(' · ')}
              </div>
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}
