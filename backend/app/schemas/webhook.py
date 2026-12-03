import uuid

from pydantic import BaseModel


class WebhookAcceptedResponse(BaseModel):
    webhook_event_id: uuid.UUID
    duplicate: bool
    status: str
