import json

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Request
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.errors import UnauthorizedError
from app.schemas.webhook import WebhookAcceptedResponse
from app.services.webhook_service import accept_webhook, process_webhook_event_by_id

router = APIRouter(prefix="/api/v1/webhooks", tags=["webhooks"])


@router.post("/github", response_model=WebhookAcceptedResponse, status_code=202)
async def github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    x_hub_signature_256: str | None = Header(default=None),
    x_github_delivery: str | None = Header(default=None),
    x_github_event: str | None = Header(default="unknown"),
) -> WebhookAcceptedResponse:
    body = await request.body()
    try:
        payload = json.loads(body or b"{}")
    except json.JSONDecodeError:
        payload = {}

    event, duplicate, signature_valid = accept_webhook(
        db,
        body=body,
        signature_header=x_hub_signature_256,
        delivery_id=x_github_delivery,
        event_type=x_github_event or "unknown",
        payload=payload,
    )

    if not signature_valid:
        raise UnauthorizedError("Invalid webhook signature", code="invalid_signature")

    if not duplicate:
        background_tasks.add_task(process_webhook_event_by_id, event.id)

    return WebhookAcceptedResponse(
        webhook_event_id=event.id,
        duplicate=duplicate,
        status="duplicate" if duplicate else "accepted",
    )
