from datetime import date, datetime

from sqlalchemy import DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class WebhookEvent(Base):
    """Every webhook exactly as it arrived, so any event can be replayed later."""

    __tablename__ = "webhook_events"
    __table_args__ = (UniqueConstraint("source", "event_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str]
    event_id: Mapped[str]
    event_type: Mapped[str]
    payload: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(default="received")
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    next_attempt_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_error: Mapped[str | None]


class Lead(Base):
    """A clean, checked tour request, ready to send to other systems."""

    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(primary_key=True)
    webhook_event_id: Mapped[int] = mapped_column(
        ForeignKey("webhook_events.id"), unique=True
    )
    first_name: Mapped[str]
    last_name: Mapped[str]
    email: Mapped[str] = mapped_column(index=True)
    phone: Mapped[str | None]
    community_code: Mapped[str]
    bedrooms: Mapped[int]
    max_rent: Mapped[float | None]
    move_in_date: Mapped[date]
    tour_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    metro_rent: Mapped[float | None]
    metro_rent_yoy_pct: Mapped[float | None]
    metro_forecast_label: Mapped[str | None]
    metro_data_month: Mapped[date | None]

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
