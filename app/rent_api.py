"""Get rent data for a metro from my Rent Comps API."""

import os
from datetime import date

import httpx
from dotenv import load_dotenv

from app.errors import PermanentError, TemporaryError

load_dotenv()

RENT_API_URL = os.environ.get("RENT_API_URL", "https://rent-comps-api.onrender.com")
RENT_API_KEY = os.environ.get("RENT_API_KEY", "")
TIMEOUT_SECONDS = 20


def make_client():
    return httpx.Client(
        base_url=RENT_API_URL,
        headers={"X-API-Key": RENT_API_KEY},
        timeout=TIMEOUT_SECONDS,
    )


def get_json(client, path, params=None):
    try:
        response = client.get(path, params=params)
    except httpx.TransportError as error:
        raise TemporaryError(f"Rent API: {type(error).__name__}") from error

    if response.status_code == 429 or response.status_code >= 500:
        raise TemporaryError(f"Rent API: status {response.status_code}")
    if response.status_code != 200:
        raise PermanentError(f"Rent API: status {response.status_code}")
    return response.json()


def get_rent_context(cbsa_code):
    with make_client() as client:
        forecast = get_json(client, f"/v1/metros/{cbsa_code}/forecast")
        month = forecast["as_of"]
        trend = get_json(
            client,
            f"/v1/metros/{cbsa_code}/rent-trend",
            params={"start": month, "end": month},
        )

    latest = trend["items"][0]
    return {
        "metro_rent": latest["rent"],
        "metro_rent_yoy_pct": latest["rent_yoy_pct"],
        "metro_forecast_label": forecast["naive_label"],
        "metro_data_month": date.fromisoformat(month),
    }
