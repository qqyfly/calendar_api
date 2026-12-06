"""Tests for CalComClient HTTP routing, auth headers, and cal-api-version headers."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from calendar_api.calcom_client import APICallEvent, CalComAPIError, CalComClient


def _make_client(
    handler: Any,
    events: list[APICallEvent] | None = None,
) -> CalComClient:
    transport = httpx.MockTransport(handler)
    return CalComClient(
        api_key="cal_live_test_token",
        base_url="https://api.cal.com/v2",
        transport=transport,
        event_hook=events.append if events is not None else None,
    )


def test_list_bookings_sends_bearer_and_2026_05_01_header() -> None:
    captured: dict[str, Any] = {}
    events: list[APICallEvent] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("authorization")
        captured["version"] = request.headers.get("cal-api-version")
        return httpx.Response(200, json={"status": "success", "data": []})

    with _make_client(handler, events=events) as client:
        result = client.list_bookings(status="upcoming", limit=10)

    assert result == {"status": "success", "data": []}
    assert captured["method"] == "GET"
    assert captured["url"] == "https://api.cal.com/v2/bookings?status=upcoming&limit=10"
    assert captured["auth"] == "Bearer cal_live_test_token"
    assert captured["version"] == "2026-05-01"
    assert len(events) == 1
    assert events[0].api_version == "2026-05-01"


def test_create_booking_payload_and_2026_02_25_header() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["version"] = request.headers.get("cal-api-version")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(201, json={"status": "success", "data": {"uid": "bk_123"}})

    with _make_client(handler) as client:
        res = client.create_booking(
            start="2026-12-08T08:00:00Z",
            attendee_name="Alice",
            attendee_email="alice@example.com",
            attendee_time_zone="Europe/Helsinki",
            event_type_id=42,
            notes="Sync call",
        )

    assert res["data"]["uid"] == "bk_123"
    assert captured["version"] == "2026-02-25"
    assert captured["body"] == {
        "start": "2026-12-08T08:00:00Z",
        "attendee": {
            "name": "Alice",
            "email": "alice@example.com",
            "timeZone": "Europe/Helsinki",
        },
        "eventTypeId": 42,
        "bookingFieldsResponses": {"notes": "Sync call"},
    }


def test_get_available_slots_sends_2024_09_04_header() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["version"] = request.headers.get("cal-api-version")
        captured["params"] = dict(request.url.params)
        return httpx.Response(200, json={"status": "success", "data": {}})

    with _make_client(handler) as client:
        client.get_available_slots(
            start="2026-12-07",
            end="2026-12-10",
            event_type_id=12,
            time_zone="Europe/Helsinki",
        )

    assert captured["version"] == "2024-09-04"
    assert captured["params"] == {
        "start": "2026-12-07",
        "end": "2026-12-10",
        "eventTypeId": "12",
        "timeZone": "Europe/Helsinki",
    }


def test_get_busy_times_repeats_calendar_query_param() -> None:
    captured_url = ""

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal captured_url
        captured_url = str(request.url)
        assert "cal-api-version" not in request.headers
        return httpx.Response(200, json={"status": "success", "data": []})

    with _make_client(handler) as client:
        client.get_busy_times(
            date_from="2026-12-07",
            date_to="2026-12-08",
            calendars=["10,a@example.com", "20,b@example.com"],
            time_zone="Europe/Helsinki",
        )

    assert "calendar=10%2Ca%40example.com" in captured_url
    assert "calendar=20%2Cb%40example.com" in captured_url
    assert "timeZone=Europe%2FHelsinki" in captured_url


def test_api_error_raises_structured_exception() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            404,
            json={"status": "error", "error": {"message": "Booking not found"}},
        )

    with _make_client(handler) as client:
        with pytest.raises(CalComAPIError) as exc_info:
            client.get_booking("missing_uid")

    assert exc_info.value.status_code == 404
    assert "Booking not found" in exc_info.value.message
