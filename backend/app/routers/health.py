"""Reports whether the API and the database are working."""

import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


class HealthStatus(BaseModel):
    api: Literal["ok"]
    database: Literal["ok", "unavailable"]


@router.get("/health")
def check_health(
    response: Response, db: Annotated[Session, Depends(get_db)]
) -> HealthStatus:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        # Details go to the server log, not to the visitor.
        logger.exception("Database health check failed")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return HealthStatus(api="ok", database="unavailable")
    return HealthStatus(api="ok", database="ok")
