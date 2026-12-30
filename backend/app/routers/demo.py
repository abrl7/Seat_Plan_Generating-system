"""The "Try the demo" button. Both endpoints work without a login."""

from fastapi import APIRouter, Response
from pydantic import BaseModel

from app.config import settings
from app.routers.auth import set_login_cookie
from app.routers.common import DbSession
from app.schemas.accounts import UserRead
from app.services import demo

router = APIRouter(prefix="/demo", tags=["demo"])


class DemoInfo(BaseModel):
    is_demo: bool


@router.get("")
def get_demo_info() -> DemoInfo:
    return DemoInfo(is_demo=settings.demo_mode)


@router.post("/login")
def log_in_to_demo(response: Response, db: DbSession) -> UserRead:
    user, token = demo.login(db)
    set_login_cookie(response, token)
    return user
