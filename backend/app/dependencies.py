from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import ForbiddenError, UnauthorizedError
from app.models.user import User, UserStatus
from app.security import decode_access_token

__all__ = ["get_current_user", "get_db", "pagination_params", "require_role"]


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise UnauthorizedError("Missing or malformed Authorization header")
    token = authorization.split(" ", 1)[1]
    payload = decode_access_token(token)
    if payload is None:
        raise UnauthorizedError("Invalid or expired token")
    user = db.get(User, payload.user_id)
    if user is None or user.status != UserStatus.ACTIVE:
        raise UnauthorizedError("User not found or disabled")
    return user


def require_role(*roles: str):
    def _dependency(user: User = Depends(get_current_user)) -> User:
        if roles and user.role.value not in roles:
            raise ForbiddenError(f"Requires one of roles: {', '.join(roles)}")
        return user

    return _dependency


def pagination_params(page: int = 1, page_size: int = 20) -> dict:
    page = max(page, 1)
    page_size = min(max(page_size, 1), 100)
    return {"offset": (page - 1) * page_size, "limit": page_size}
