
from sqlalchemy import String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Workspace(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "workspaces"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    # Lightweight settings bag: telegram_chat_id, policy toggles, etc.
    # Avoids a dedicated settings table for a handful of fields (MVP scope).
    settings: Mapped[dict] = mapped_column(JSONB, default=dict)

    users: Mapped[list["User"]] = relationship(back_populates="workspace")  # noqa: F821
    repositories: Mapped[list["Repository"]] = relationship(back_populates="workspace")  # noqa: F821
