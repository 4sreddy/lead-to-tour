from datetime import date

import httpx
import pytest

from app import rent_api
from app.errors import PermanentError, TemporaryError


def fake_api(monkeypatch, handler):
    monkeypatch.setattr(
        rent_api,
        "make_client",
        lambda: httpx.Client(
            base_url="https://rent.test", transport=httpx.MockTransport(handler)
        ),
    )


def test_combines_rent_and_forecast(monkeypatch):
    def handler(request):
        if request.url.path == "/v1/metros/19100/forecast":
            body = {"as_of": "2026-11-01", "naive_label": "underweight"}
        else:
            assert request.url.params["start"] == "2026-11-01"
            body = {"items": [{"rent": 1627.73, "rent_yoy_pct": 1.3}]}
        return httpx.Response(200, json=body)

    fake_api(monkeypatch, handler)

    assert rent_api.get_rent_context("19100") == {
        "metro_rent": 1627.73,
        "metro_rent_yoy_pct": 1.3,
        "metro_forecast_label": "underweight",
        "metro_data_month": date(2026, 11, 1),
    }


@pytest.mark.parametrize(
    ("status", "expected"),
    [(429, TemporaryError), (503, TemporaryError), (401, PermanentError)],
)
def test_error_type_depends_on_status(monkeypatch, status, expected):
    fake_api(monkeypatch, lambda request: httpx.Response(status))

    with pytest.raises(expected, match=str(status)):
        rent_api.get_rent_context("19100")


def test_timeout_is_temporary(monkeypatch):
    def handler(request):
        raise httpx.ReadTimeout("too slow")

    fake_api(monkeypatch, handler)

    with pytest.raises(TemporaryError, match="ReadTimeout"):
        rent_api.get_rent_context("19100")
