from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app import worker
from app.database import SessionLocal
from app.errors import PermanentError, TemporaryError
from app.events import replay
from app.models import Lead, WebhookEvent

RENT_DATA = {
    "metro_rent": 1627.73,
    "metro_rent_yoy_pct": 1.3,
    "metro_forecast_label": "underweight",
    "metro_data_month": date(2026, 11, 1),
}


@pytest.fixture
def session():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def event(session, payload):
    event = WebhookEvent(
        source="tally",
        event_id="event-1",
        event_type="FORM_RESPONSE",
        payload=payload,
        received_at=datetime(2026, 12, 26, 18, 0, tzinfo=timezone.utc),
    )
    session.add(event)
    session.commit()
    return event


def rent_api(monkeypatch, *results):
    """Pretend the rent API gives these results, in order."""
    remaining = list(results)

    def fake(cbsa_code):
        result = remaining.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(worker, "get_rent_context", fake)


def make_due(session, event):
    event.next_attempt_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    session.commit()


def test_event_becomes_a_lead_with_rent_data(session, event, monkeypatch):
    rent_api(monkeypatch, RENT_DATA)

    assert worker.run_once() is True

    session.refresh(event)
    lead = session.scalars(select(Lead)).one()
    assert event.status == "completed"
    assert lead.community_code == "TRINITY"
    assert lead.metro_rent == 1627.73
    assert worker.run_once() is False


def test_temporary_failure_is_retried_later(session, event, monkeypatch):
    rent_api(monkeypatch, TemporaryError("Rent API: ReadTimeout"), RENT_DATA)

    worker.run_once()

    session.refresh(event)
    assert event.status == "retrying"
    assert "ReadTimeout" in event.last_error
    assert worker.run_once() is False  # not due yet

    make_due(session, event)
    worker.run_once()

    session.refresh(event)
    assert event.status == "completed"
    assert event.attempts == 2
    assert len(session.scalars(select(Lead)).all()) == 1


def test_tour_goes_ahead_without_rent_data(session, event, monkeypatch):
    rent_api(monkeypatch, *[TemporaryError("Rent API: status 503")] * 3)

    for _ in range(3):
        make_due(session, event)
        worker.run_once()

    session.refresh(event)
    assert event.status == "completed"
    assert session.scalars(select(Lead)).one().metro_rent is None


def test_refused_rent_request_does_not_block_the_tour(session, event, monkeypatch):
    rent_api(monkeypatch, PermanentError("Rent API: status 401"))

    worker.run_once()

    session.refresh(event)
    assert event.status == "completed"


def test_bad_data_waits_for_a_person(session, event, payload):
    payload["data"]["fields"][8]["value"] = "2026-12-01"
    event.payload = payload
    session.commit()

    worker.run_once()

    session.refresh(event)
    assert event.status == "needs_review"
    assert event.last_error == "Tour is in the past"
    assert session.scalars(select(Lead)).all() == []


def test_event_fails_after_the_last_attempt(session, event, monkeypatch):
    rent_api(monkeypatch, *[RuntimeError("bug")] * worker.MAX_ATTEMPTS)

    for _ in range(worker.MAX_ATTEMPTS):
        make_due(session, event)
        worker.run_once()

    session.refresh(event)
    assert event.status == "failed"
    assert event.attempts == worker.MAX_ATTEMPTS


def test_event_from_a_crashed_worker_is_picked_up_again(session, event, monkeypatch):
    rent_api(monkeypatch, RENT_DATA)
    event.status = "processing"
    make_due(session, event)

    assert worker.run_once() is True

    session.refresh(event)
    assert event.status == "completed"


def test_failed_event_can_be_replayed(session, event, monkeypatch):
    rent_api(monkeypatch, RENT_DATA)
    event.status = "failed"
    event.attempts = worker.MAX_ATTEMPTS
    session.commit()

    assert replay(session, event.id) is True
    worker.run_once()

    session.refresh(event)
    assert event.status == "completed"
    assert event.attempts == 1


def test_event_still_in_progress_cannot_be_replayed(session, event):
    assert replay(session, event.id) is False
