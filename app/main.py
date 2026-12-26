import logging
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.database import get_session
from app.models import WebhookEvent
from app.security import verified_tally_body

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("lead_to_tour")

app = FastAPI(title="Lead-to-Tour", version="0.1.0")


class TallyEvent(BaseModel):
    """The parts of a Tally webhook that every event must have."""

    event_id: str = Field(alias="eventId", min_length=1)
    event_type: str = Field(alias="eventType")
    data: dict


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/webhooks/tally")
def receive_tally(
    body: Annotated[bytes, Depends(verified_tally_body)],
    session: Annotated[Session, Depends(get_session)],
):
    """Save the event and answer quickly. The slow work happens later."""
    try:
        event = TallyEvent.model_validate_json(body)
    except ValidationError:
        logger.warning("webhook rejected reason=unexpected_format")
        raise HTTPException(status_code=422, detail="Unexpected webhook format")

    new_id = session.scalar(
        insert(WebhookEvent)
        .values(
            source="tally",
            event_id=event.event_id,
            event_type=event.event_type,
            payload=event.model_dump(by_alias=True),
        )
        .on_conflict_do_nothing(index_elements=["source", "event_id"])
        .returning(WebhookEvent.id)
    )
    session.commit()

    result = "accepted" if new_id else "duplicate"
    logger.info("webhook source=tally event_id=%s result=%s", event.event_id, result)
    return {"result": result}
