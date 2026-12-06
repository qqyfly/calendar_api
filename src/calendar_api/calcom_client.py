"""Cal.com API v2 HTTP client."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx

# Cal.com API v2 versions endpoints per resource group via `cal-api-version` header.
API_VERSIONS: dict[str, str | None] = {
    "bookings_list": "2026-05-01",
    "bookings": "2026-02-25",
    "slots": "2024-09-04",
    "schedules": "2024-06-11",
    "event_types": "2026-06-12",
    "me": None,
    "calendars": None,
    "ooo": None,
}


@dataclass(slots=True)
class APICallEvent:
    """Structured event emitted after each Cal.com API v2 request."""

    method: str
    path: str
    api_version: str | None
    params: dict[str, Any] | list[tuple[str, Any]] | None
    json_body: dict[str, Any] | None
    status_code: int
    response_body: Any


class CalComAPIError(Exception):
    """Raised when Cal.com API v2 returns a non-2xx HTTP response."""

    def __init__(
        self,
        *,
        status_code: int,
        method: str,
        path: str,
        message: str,
        response_body: Any = None,
    ) -> None:
        super().__init__(f"Cal.com API {method} {path} failed ({status_code}): {message}")
        self.status_code = status_code
        self.method = method
        self.path = path
        self.message = message
        self.response_body = response_body


def _drop_none(data: dict[str, Any]) -> dict[str, Any]:
    """Return a shallow copy excluding keys with None values."""
    return {k: v for k, v in data.items() if v is not None}


class CalComClient:
    """Thin, typed HTTP client for Cal.com API v2 core endpoints."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.cal.com/v2",
        timeout_seconds: float = 20.0,
        event_hook: Callable[[APICallEvent], None] | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._event_hook = event_hook
        self._client = httpx.Client(
            base_url=self._base_url,
            timeout=timeout_seconds,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Accept": "application/json",
            },
            transport=transport,
        )

    def __enter__(self) -> CalComClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def _request(
        self,
        method: str,
        path: str,
        *,
        version_key: str | None = None,
        params: dict[str, Any] | list[tuple[str, Any]] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> Any:
        headers: dict[str, str] = {}
        api_version = API_VERSIONS.get(version_key) if version_key else None
        if api_version:
            headers["cal-api-version"] = api_version
        if json_body is not None:
            headers["Content-Type"] = "application/json"

        clean_params: dict[str, Any] | list[tuple[str, Any]] | None
        if isinstance(params, dict):
            clean_params = _drop_none(params) or None
        else:
            clean_params = params

        clean_body = _drop_none(json_body) if json_body is not None else None

        response = self._client.request(
            method=method,
            url=path,
            headers=headers,
            params=clean_params,
            json=clean_body,
        )

        try:
            payload: Any = response.json() if response.content else {"status": "success"}
        except ValueError:
            payload = {"raw_text": response.text}

        if self._event_hook is not None:
            self._event_hook(
                APICallEvent(
                    method=method,
                    path=path,
                    api_version=api_version,
                    params=clean_params,
                    json_body=clean_body,
                    status_code=response.status_code,
                    response_body=payload,
                )
            )

        if response.is_error:
            message = response.reason_phrase or "HTTP error"
            if isinstance(payload, dict):
                err = payload.get("error")
                if isinstance(err, dict) and err.get("message"):
                    message = str(err["message"])
                elif payload.get("message"):
                    message = str(payload["message"])
            raise CalComAPIError(
                status_code=response.status_code,
                method=method,
                path=path,
                message=message,
                response_body=payload,
            )

        return payload

    # ------------------------------------------------------------------
    # Profile (/v2/me)
    # ------------------------------------------------------------------
    def get_my_profile(self) -> Any:
        """GET /v2/me — Retrieve the authenticated user's profile."""
        return self._request("GET", "/me", version_key="me")

    # ------------------------------------------------------------------
    # Schedules (/v2/schedules)
    # ------------------------------------------------------------------
    def list_schedules(self) -> Any:
        """GET /v2/schedules — List all schedules for the authenticated user."""
        return self._request("GET", "/schedules", version_key="schedules")

    def get_default_schedule(self) -> Any:
        """GET /v2/schedules/default — Retrieve the default schedule."""
        return self._request("GET", "/schedules/default", version_key="schedules")

    def get_schedule(self, schedule_id: int) -> Any:
        """GET /v2/schedules/{scheduleId} — Retrieve a specific schedule."""
        return self._request("GET", f"/schedules/{schedule_id}", version_key="schedules")

    def create_schedule(
        self,
        *,
        name: str,
        time_zone: str,
        is_default: bool = False,
        availability: list[dict[str, Any]] | None = None,
        overrides: list[dict[str, Any]] | None = None,
    ) -> Any:
        """POST /v2/schedules — Create a new availability schedule."""
        body = {
            "name": name,
            "timeZone": time_zone,
            "isDefault": is_default,
            "availability": availability,
            "overrides": overrides,
        }
        return self._request("POST", "/schedules", version_key="schedules", json_body=body)

    def update_schedule(
        self,
        schedule_id: int,
        *,
        name: str | None = None,
        time_zone: str | None = None,
        is_default: bool | None = None,
        availability: list[dict[str, Any]] | None = None,
        overrides: list[dict[str, Any]] | None = None,
    ) -> Any:
        """PATCH /v2/schedules/{scheduleId} — Update an existing schedule."""
        body = {
            "name": name,
            "timeZone": time_zone,
            "isDefault": is_default,
            "availability": availability,
            "overrides": overrides,
        }
        return self._request(
            "PATCH", f"/schedules/{schedule_id}", version_key="schedules", json_body=body
        )

    def delete_schedule(self, schedule_id: int) -> Any:
        """DELETE /v2/schedules/{scheduleId} — Delete a schedule."""
        return self._request("DELETE", f"/schedules/{schedule_id}", version_key="schedules")

    # ------------------------------------------------------------------
    # Event Types (/v2/event-types)
    # ------------------------------------------------------------------
    def list_event_types(
        self,
        *,
        username: str | None = None,
        event_slug: str | None = None,
    ) -> Any:
        """GET /v2/event-types — List event types."""
        params = {
            "username": username,
            "eventSlug": event_slug,
        }
        return self._request("GET", "/event-types", version_key="event_types", params=params)

    def get_event_type(self, event_type_id: int) -> Any:
        """GET /v2/event-types/{eventTypeId} — Get details of a specific event type."""
        return self._request("GET", f"/event-types/{event_type_id}", version_key="event_types")

    def create_event_type(
        self,
        *,
        title: str,
        slug: str,
        length_in_minutes: int,
        description: str | None = None,
        schedule_id: int | None = None,
        slot_interval: int | None = None,
        minimum_booking_notice: int | None = None,
        before_event_buffer: int | None = None,
        after_event_buffer: int | None = None,
    ) -> Any:
        """POST /v2/event-types — Create a new event type."""
        body = {
            "title": title,
            "slug": slug,
            "lengthInMinutes": length_in_minutes,
            "description": description,
            "scheduleId": schedule_id,
            "slotInterval": slot_interval,
            "minimumBookingNotice": minimum_booking_notice,
            "beforeEventBuffer": before_event_buffer,
            "afterEventBuffer": after_event_buffer,
        }
        return self._request("POST", "/event-types", version_key="event_types", json_body=body)

    def update_event_type(
        self,
        event_type_id: int,
        *,
        title: str | None = None,
        slug: str | None = None,
        length_in_minutes: int | None = None,
        description: str | None = None,
        schedule_id: int | None = None,
        slot_interval: int | None = None,
        minimum_booking_notice: int | None = None,
        before_event_buffer: int | None = None,
        after_event_buffer: int | None = None,
    ) -> Any:
        """PATCH /v2/event-types/{eventTypeId} — Update an existing event type."""
        body = {
            "title": title,
            "slug": slug,
            "lengthInMinutes": length_in_minutes,
            "description": description,
            "scheduleId": schedule_id,
            "slotInterval": slot_interval,
            "minimumBookingNotice": minimum_booking_notice,
            "beforeEventBuffer": before_event_buffer,
            "afterEventBuffer": after_event_buffer,
        }
        return self._request(
            "PATCH", f"/event-types/{event_type_id}", version_key="event_types", json_body=body
        )

    def delete_event_type(self, event_type_id: int) -> Any:
        """DELETE /v2/event-types/{eventTypeId} — Delete an event type."""
        return self._request("DELETE", f"/event-types/{event_type_id}", version_key="event_types")

    # ------------------------------------------------------------------
    # Slots (/v2/slots)
    # ------------------------------------------------------------------
    def get_available_slots(
        self,
        *,
        start: str,
        end: str,
        event_type_id: int | None = None,
        event_type_slug: str | None = None,
        username: str | None = None,
        team_slug: str | None = None,
        organization_slug: str | None = None,
        time_zone: str | None = None,
        duration: int | None = None,
        slot_format: str | None = None,
        booking_uid_to_reschedule: str | None = None,
    ) -> Any:
        """GET /v2/slots — Fetch available time slots within [start, end]."""
        params = {
            "start": start,
            "end": end,
            "eventTypeId": event_type_id,
            "eventTypeSlug": event_type_slug,
            "username": username,
            "teamSlug": team_slug,
            "organizationSlug": organization_slug,
            "timeZone": time_zone,
            "duration": duration,
            "format": slot_format,
            "bookingUidToReschedule": booking_uid_to_reschedule,
        }
        return self._request("GET", "/slots", version_key="slots", params=params)

    def reserve_slot(
        self,
        *,
        event_type_id: int,
        slot_start: str,
        slot_duration: int | None = None,
        reservation_duration: int | None = None,
    ) -> Any:
        """POST /v2/slots/reservations — Temporarily reserve an available slot."""
        body = {
            "eventTypeId": event_type_id,
            "slotStart": slot_start,
            "slotDuration": slot_duration,
            "reservationDuration": reservation_duration,
        }
        return self._request("POST", "/slots/reservations", version_key="slots", json_body=body)

    def get_slot_reservation(self, reservation_uid: str) -> Any:
        """GET /v2/slots/reservations/{uid} — Get a slot reservation by UID."""
        return self._request("GET", f"/slots/reservations/{reservation_uid}", version_key="slots")

    def release_slot_reservation(self, reservation_uid: str) -> Any:
        """DELETE /v2/slots/reservations/{uid} — Release a reserved slot."""
        return self._request(
            "DELETE", f"/slots/reservations/{reservation_uid}", version_key="slots"
        )

    # ------------------------------------------------------------------
    # Bookings (/v2/bookings)
    # ------------------------------------------------------------------
    def list_bookings(
        self,
        *,
        status: str | None = None,
        attendee_email: str | None = None,
        attendee_name: str | None = None,
        event_type_id: int | None = None,
        after_start: str | None = None,
        before_end: str | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """GET /v2/bookings — List bookings with optional filters and cursor pagination."""
        params = {
            "status": status,
            "attendeeEmail": attendee_email,
            "attendeeName": attendee_name,
            "eventTypeId": event_type_id,
            "afterStart": after_start,
            "beforeEnd": before_end,
            "limit": limit,
            "cursor": cursor,
        }
        return self._request("GET", "/bookings", version_key="bookings_list", params=params)

    def get_booking(self, booking_uid: str) -> Any:
        """GET /v2/bookings/{bookingUid} — Retrieve a single booking by UID."""
        return self._request("GET", f"/bookings/{booking_uid}", version_key="bookings")

    def create_booking(
        self,
        *,
        start: str,
        attendee_name: str,
        attendee_email: str,
        attendee_time_zone: str,
        event_type_id: int | None = None,
        event_type_slug: str | None = None,
        username: str | None = None,
        team_slug: str | None = None,
        organization_slug: str | None = None,
        attendee_language: str | None = None,
        attendee_phone_number: str | None = None,
        length_in_minutes: int | None = None,
        guests: list[str] | None = None,
        meeting_url: str | None = None,
        notes: str | None = None,
    ) -> Any:
        """POST /v2/bookings — Create a new booking."""
        attendee = _drop_none(
            {
                "name": attendee_name,
                "email": attendee_email,
                "timeZone": attendee_time_zone,
                "language": attendee_language,
                "phoneNumber": attendee_phone_number,
            }
        )
        booking_fields_responses = {"notes": notes} if notes else None
        body = {
            "start": start,
            "attendee": attendee,
            "eventTypeId": event_type_id,
            "eventTypeSlug": event_type_slug,
            "username": username,
            "teamSlug": team_slug,
            "organizationSlug": organization_slug,
            "lengthInMinutes": length_in_minutes,
            "guests": guests,
            "meetingUrl": meeting_url,
            "bookingFieldsResponses": booking_fields_responses,
        }
        return self._request("POST", "/bookings", version_key="bookings", json_body=body)

    def reschedule_booking(
        self,
        booking_uid: str,
        *,
        start: str,
        rescheduling_reason: str | None = None,
        length_in_minutes: int | None = None,
    ) -> Any:
        """POST /v2/bookings/{bookingUid}/reschedule — Reschedule a booking."""
        body = {
            "start": start,
            "reschedulingReason": rescheduling_reason,
            "lengthInMinutes": length_in_minutes,
        }
        return self._request(
            "POST", f"/bookings/{booking_uid}/reschedule", version_key="bookings", json_body=body
        )

    def cancel_booking(
        self,
        booking_uid: str,
        *,
        cancellation_reason: str | None = None,
        cancel_subsequent_bookings: bool | None = None,
        seat_uid: str | None = None,
    ) -> Any:
        """POST /v2/bookings/{bookingUid}/cancel — Cancel a booking."""
        body = {
            "cancellationReason": cancellation_reason,
            "cancelSubsequentBookings": cancel_subsequent_bookings,
            "seatUid": seat_uid,
        }
        return self._request(
            "POST", f"/bookings/{booking_uid}/cancel", version_key="bookings", json_body=body
        )

    def confirm_booking(self, booking_uid: str) -> Any:
        """POST /v2/bookings/{bookingUid}/confirm — Confirm a pending booking."""
        return self._request("POST", f"/bookings/{booking_uid}/confirm", version_key="bookings")

    def decline_booking(self, booking_uid: str, *, reason: str | None = None) -> Any:
        """POST /v2/bookings/{bookingUid}/decline — Decline a pending booking."""
        body = {"reason": reason} if reason is not None else {}
        return self._request(
            "POST", f"/bookings/{booking_uid}/decline", version_key="bookings", json_body=body
        )

    # ------------------------------------------------------------------
    # Calendars & Out of Office (/v2/calendars, /v2/me/ooo)
    # ------------------------------------------------------------------
    def list_calendars(self) -> Any:
        """GET /v2/calendars — List connected calendars for the authenticated user."""
        return self._request("GET", "/calendars", version_key="calendars")

    def get_busy_times(
        self,
        *,
        date_from: str,
        date_to: str,
        calendars: list[str],
        time_zone: str | None = None,
    ) -> Any:
        """GET /v2/calendars/busy-times — Retrieve busy intervals from connected calendars.

        Each item in `calendars` must be formatted as `<credentialId>,<externalId>`.
        """
        params: list[tuple[str, Any]] = [
            ("dateFrom", date_from),
            ("dateTo", date_to),
        ]
        if time_zone:
            params.append(("timeZone", time_zone))
        for cal_ref in calendars:
            params.append(("calendar", cal_ref))
        return self._request(
            "GET", "/calendars/busy-times", version_key="calendars", params=params
        )

    def list_ooo(
        self,
        *,
        take: int | None = None,
        skip: int | None = None,
        sort_start: str | None = None,
        sort_end: str | None = None,
    ) -> Any:
        """GET /v2/me/ooo — List out-of-office entries."""
        params = {
            "take": take,
            "skip": skip,
            "sortStart": sort_start,
            "sortEnd": sort_end,
        }
        return self._request("GET", "/me/ooo", version_key="ooo", params=params)

    def create_ooo(
        self,
        *,
        start: str,
        end: str,
        reason: str | None = None,
        notes: str | None = None,
        to_user_id: int | None = None,
    ) -> Any:
        """POST /v2/me/ooo — Create an out-of-office entry."""
        body = {
            "start": start,
            "end": end,
            "reason": reason,
            "notes": notes,
            "toUserId": to_user_id,
        }
        return self._request("POST", "/me/ooo", version_key="ooo", json_body=body)

    def delete_ooo(self, ooo_id: int) -> Any:
        """DELETE /v2/me/ooo/{oooId} — Delete an out-of-office entry."""
        return self._request("DELETE", f"/me/ooo/{ooo_id}", version_key="ooo")
