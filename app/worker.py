"""Process saved events one at a time, and retry the ones that fail."""

import logging
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.communities import COMMUNITIES
from app.database import SessionLocal
from app.errors import BadData, PermanentError, TemporaryError
from app.mapping import map_lead
from app.models import Lead, WebhookEvent
from app.rent_api import get_rent_context

logger = logging.getLogger("lead_to_tour.worker")

# Wait longer after each failure: 30 seconds, 2 minutes, 10 minutes, 1 hour.
RETRY_DELAYS = [30, 120, 600, 3600]
MAX_ATTEMPTS = len(RETRY_DELAYS) + 1
RENT_DATA_ATTEMPTS = 3
CLAIM_SECONDS = 300


def now():
    return datetime.now(timezone.utc)


def claim_next(session):
    """Take the oldest event that is due, so no other worker picks it up.

    The claim runs out after five minutes. If a worker crashes halfway,
    the event becomes due again instead of being stuck forever.
    """
    event = session.scalar(
        select(WebhookEvent)
        .where(
            WebhookEvent.status.in_(["received", "retrying", "processing"]),
            WebhookEvent.next_attempt_at <= now(),
        )
        .order_by(WebhookEvent.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if event:
        event.status = "processing"
        event.attempts += 1
        event.next_attempt_at = now() + timedelta(seconds=CLAIM_SECONDS)
        session.commit()
    return event


def save_lead(session, event):
    """Create the lead once. A retry finds the one that already exists."""
    lead = session.scalar(select(Lead).where(Lead.webhook_event_id == event.id))
    if lead is None:
        fields = map_lead(event.payload, event.received_at)
        lead = Lead(webhook_event_id=event.id, **fields)
        session.add(lead)
        session.commit()
    return lead


def add_rent_data(session, event, lead):
    """Rent data is helpful but not essential, so it never blocks a tour."""
    if lead.metro_data_month:
        return

    try:
        context = get_rent_context(COMMUNITIES[lead.community_code].cbsa_code)
    except TemporaryError:
        if event.attempts < RENT_DATA_ATTEMPTS:
            raise
        logger.warning("event=%s step=rent_data result=skipped", event.id)
        return
    except PermanentError as error:
        logger.error("event=%s step=rent_data result=skipped error=%s", event.id, error)
        return

    for name, value in context.items():
        setattr(lead, name, value)
    session.commit()


def process(session, event):
    try:
        lead = save_lead(session, event)
        add_rent_data(session, event, lead)
    except BadData as error:
        finish(session, event, "needs_review", str(error))
    except Exception as error:
        session.rollback()
        if isinstance(error, (TemporaryError, PermanentError)):
            reason = str(error)
        else:
            logger.exception("event=%s unexpected error", event.id)
            reason = f"Unexpected {type(error).__name__}"

        if isinstance(error, PermanentError) or event.attempts >= MAX_ATTEMPTS:
            finish(session, event, "failed", reason)
        else:
            delay = RETRY_DELAYS[event.attempts - 1]
            event.next_attempt_at = now() + timedelta(seconds=delay)
            finish(session, event, "retrying", f"{reason} (next try in {delay}s)")
    else:
        finish(session, event, "completed", None)


def finish(session, event, status, error):
    event.status = status
    event.last_error = error
    session.commit()
    logger.info(
        "event=%s attempt=%s status=%s error=%s",
        event.id,
        event.attempts,
        status,
        error or "-",
    )


def run_once():
    """Process one event. Return False when nothing is due."""
    with SessionLocal() as session:
        event = claim_next(session)
        if event is None:
            return False
        process(session, event)
        return True


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logger.info("worker started, press Ctrl+C to stop")
    try:
        while True:
            if not run_once():
                time.sleep(2)
    except KeyboardInterrupt:
        logger.info("worker stopped")
