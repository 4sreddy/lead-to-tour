"""See recent events, or replay one.

uv run python -m app.events list
uv run python -m app.events replay 12
"""

import argparse
from datetime import datetime, timezone

from sqlalchemy import select

from app.database import SessionLocal
from app.models import WebhookEvent

REPLAYABLE = ["completed", "needs_review", "failed"]


def recent_events(session, limit=20):
    query = select(WebhookEvent).order_by(WebhookEvent.id.desc()).limit(limit)
    return session.scalars(query).all()


def replay(session, event_id):
    """Put an event back in the queue. Return False if it can't be replayed."""
    event = session.get(WebhookEvent, event_id, with_for_update=True)
    if event is None or event.status not in REPLAYABLE:
        return False

    event.status = "received"
    event.attempts = 0
    event.last_error = None
    event.next_attempt_at = datetime.now(timezone.utc)
    session.commit()
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    commands.add_parser("replay").add_argument("id", type=int)
    args = parser.parse_args()

    with SessionLocal() as session:
        if args.command == "list":
            print(f"{'ID':>4}  {'STATUS':<13} {'TRIES':<6} PROBLEM")
            for event in recent_events(session):
                problem = event.last_error or ""
                print(f"{event.id:>4}  {event.status:<13} {event.attempts:<6} {problem}")
        elif replay(session, args.id):
            print(f"Event {args.id} will be processed again")
        else:
            print(f"Event {args.id} doesn't exist or is still being processed")
