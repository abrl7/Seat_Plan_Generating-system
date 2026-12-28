"""Creates the FastAPI app and connects the routers."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.errors import ConflictError, NotFoundError
from app.routers import batches, courses, departments, faculties, health, sections

app = FastAPI(title="Exam Seat Plan Generator")

for module in (health, faculties, departments, courses, batches, sections):
    app.include_router(module.router, prefix="/api")


@app.exception_handler(NotFoundError)
def handle_not_found(request: Request, error: NotFoundError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status.HTTP_404_NOT_FOUND)


@app.exception_handler(ConflictError)
def handle_conflict(request: Request, error: ConflictError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status.HTTP_409_CONFLICT)
