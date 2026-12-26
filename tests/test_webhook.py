import json
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import WebhookEvent
from app.security import TALLY_SIGNING_SECRET, sign

client = TestClient(app)


@pytest.fixture
def event():
    """A new event for each test, removed from the database afterwards."""
    Base.metadata.create_all(engine)
    event_id = f"test-{uuid.uuid4()}"
    yield {"eventId": event_id, "eventType": "FORM_RESPONSE", "data": {"fields": []}}
    with SessionLocal() as session:
        session.execute(delete(WebhookEvent).where(WebhookEvent.event_id == event_id))
        session.commit()


def send(event, signature=None):
    body = json.dumps(event).encode()
    if signature is None:
        signature = sign(body, TALLY_SIGNING_SECRET)
    return client.post(
        "/webhooks/tally", content=body, headers={"Tally-Signature": signature}
    )


def saved(event_id):
    with SessionLocal() as session:
        query = select(WebhookEvent).where(WebhookEvent.event_id == event_id)
        return session.scalars(query).all()


def test_valid_event_is_saved(event):
    response = send(event)

    assert response.status_code == 200
    assert response.json() == {"result": "accepted"}
    rows = saved(event["eventId"])
    assert len(rows) == 1
    assert rows[0].status == "received"
    assert rows[0].payload["data"] == event["data"]


def test_same_event_twice_is_saved_once(event):
    send(event)
    response = send(event)

    assert response.status_code == 200
    assert response.json() == {"result": "duplicate"}
    assert len(saved(event["eventId"])) == 1


def test_wrong_signature_is_rejected(event):
    assert send(event, signature="wrong").status_code == 401
    assert saved(event["eventId"]) == []


def test_missing_signature_is_rejected(event):
    response = client.post("/webhooks/tally", json=event)

    assert response.status_code == 401


def test_changed_body_is_rejected(event):
    signature = sign(json.dumps(event).encode(), TALLY_SIGNING_SECRET)
    changed = event | {"eventType": "SOMETHING_ELSE"}

    assert send(changed, signature=signature).status_code == 401


@pytest.mark.parametrize("body", [{}, {"eventId": "x"}, ["not", "an", "event"]])
def test_unexpected_format_is_rejected(body):
    assert send(body).status_code == 422
