from pydantic import BaseModel


class WorkspaceSettingsOut(BaseModel):
    telegram_chat_id: str | None = None


class WorkspaceSettingsUpdate(BaseModel):
    telegram_chat_id: str | None = None
