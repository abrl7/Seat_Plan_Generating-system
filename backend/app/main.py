"""Creates the FastAPI app and connects the routers."""

from fastapi import FastAPI

from app.routers import health

app = FastAPI(title="Exam Seat Plan Generator")

app.include_router(health.router, prefix="/api")
