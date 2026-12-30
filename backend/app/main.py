"""Creates the FastAPI app and connects the routers."""

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import settings
from app.errors import (
    AppError,
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    NotLoggedInError,
)
from app.routers import (
    auth,
    batches,
    buildings,
    courses,
    demo,
    departments,
    exam_days,
    exams,
    faculties,
    health,
    papers,
    reminders,
    rooms,
    sections,
    students,
    users,
)
from app.routers.common import get_current_user

app = FastAPI(
    title="Exam Seat Plan Generator",
    # Visitors of the demo can reach this server directly. They don't need /docs.
    openapi_url=None if settings.demo_mode else "/openapi.json",
)

for module in (health, auth, demo):
    app.include_router(module.router, prefix="/api")

# Everything here needs a login, even if an endpoint forgets to ask for one.
for module in (
    users,
    faculties,
    departments,
    courses,
    batches,
    sections,
    students,
    buildings,
    rooms,
    exams,
    exam_days,
    papers,
    reminders,
):
    app.include_router(
        module.router, prefix="/api", dependencies=[Depends(get_current_user)]
    )

STATUS_CODES = {
    BadRequestError: 400,
    NotLoggedInError: 401,
    ForbiddenError: 403,
    NotFoundError: 404,
    ConflictError: 409,
}


@app.exception_handler(AppError)
def handle_app_error(request: Request, error: AppError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, STATUS_CODES[type(error)])
