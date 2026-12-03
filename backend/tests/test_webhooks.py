import hashlib
import hmac
import json

from app.config import get_settings
from app.models.webhook_event import WebhookProcessingStatus
from app.services.webhook_service import accept_webhook, verify_signature

settings = get_settings()


def _sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_verify_signature_accepts_correct_hmac():
    body = b'{"hello": "world"}'
    assert verify_signature("my-secret", body, _sign("my-secret", body))


def test_verify_signature_rejects_wrong_secret():
    body = b'{"hello": "world"}'
    assert not verify_signature("my-secret", body, _sign("wrong-secret", body))


def test_verify_signature_rejects_missing_header():
    assert not verify_signature("my-secret", b"{}", None)


def test_invalid_signature_is_rejected_and_not_persisted(db):
    payload = {
        "repository": {"full_name": "demo-org/demo-service"},
        "workflow_run": {"id": 1, "conclusion": "failure"},
    }
    body = json.dumps(payload).encode()
    event, duplicate, signature_valid = accept_webhook(
        db,
        body=body,
        signature_header="sha256=deadbeef",
        delivery_id="d-1",
        event_type="workflow_run",
        payload=payload,
    )
    assert signature_valid is False
    assert event is None
    assert duplicate is False


def test_duplicate_delivery_id_is_idempotent(db):
    payload = {
        "repository": {"full_name": "demo-org/demo-service"},
        "workflow_run": {"id": 2, "conclusion": "failure"},
    }
    body = json.dumps(payload).encode()
    sig = _sign(settings.github_webhook_secret, body)

    first, first_dup, first_valid = accept_webhook(
        db, body=body, signature_header=sig, delivery_id="d-2", event_type="workflow_run", payload=payload
    )
    second, second_dup, second_valid = accept_webhook(
        db, body=body, signature_header=sig, delivery_id="d-2", event_type="workflow_run", payload=payload
    )

    assert first_valid and second_valid
    assert first_dup is False
    assert second_dup is True
    assert first.id == second.id
    assert first.processing_status == WebhookProcessingStatus.RECEIVED
