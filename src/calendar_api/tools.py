"""Gemini Function Calling tools backed by Cal.com API v2."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx

from calendar_api.calcom_client import CalComAPIError, CalComClient


def _safe_call(fn: Callable[[], Any]) -> dict[str, Any]:
    """Execute a Cal.com API call and always return a JSON-serializable dict."""
    try:
        result = fn()
        if isinstance(result, dict):
            return result
        return {"status": "success", "data": result}
    except CalComAPIError as exc:
        return {
            "status": "error",
            "http_status": exc.status_code,
            "endpoint": f"{exc.method} {exc.path}",
            "message": exc.message,
            "details": exc.response_body,
        }
    except httpx.HTTPError as exc:
        return {
            "status": "error",
            "message": f"Network error while calling Cal.com API: {exc}",
        }
    except ValueError as exc:
        return {
            "status": "error",
            "message": f"Invalid parameter value: {exc}",
        }


def _parse_optional_json_list(raw: str | None, field_name: str) -> list[dict[str, Any]] | None:
    if raw is None or not raw.strip():
        return None
    parsed = json.loads(raw)
    if not isinstance(parsed, list):
        raise ValueError(f"'{field_name}' must be a JSON array.")
    return parsed


def build_calcom_tools(
    client: CalComClient,
    default_timezone: str = "Europe/Helsinki",
) -> list[Callable[..., dict[str, Any]]]:
    """Build the list of Cal.com API v2 tool callables exposed to Gemini."""

    # ------------------------------------------------------------------
    # Profile
    # ------------------------------------------------------------------
    def get_my_profile() -> dict[str, Any]:
        """Get the authenticated Cal.com user's profile (username, email, timezone, etc.)."""
        return _safe_call(client.get_my_profile)

    # ------------------------------------------------------------------
    # Schedules
    # ------------------------------------------------------------------
    def list_schedules() -> dict[str, Any]:
        """List all availability schedules for the authenticated Cal.com user."""
        return _safe_call(client.list_schedules)

    def get_default_schedule() -> dict[str, Any]:
        """Get the authenticated user's default availability schedule."""
        return _safe_call(client.get_default_schedule)

    def get_schedule(schedule_id: int) -> dict[str, Any]:
        """Get details of a specific availability schedule by its numeric ID.

        Args:
            schedule_id: Numeric ID of the schedule.
        """
        return _safe_call(lambda: client.get_schedule(schedule_id))

    def create_schedule(
        name: str,
        time_zone: str = default_timezone,
        is_default: bool = False,
        availability_json: str | None = None,
        overrides_json: str | None = None,
    ) -> dict[str, Any]:
        """Create a new availability schedule in Cal.com.

        Args:
            name: Name of the schedule (e.g. 'Work Hours').
            time_zone: IANA timezone (default: 'Europe/Helsinki').
            is_default: Set True to make this the default schedule.
            availability_json: Optional JSON array of weekly windows, e.g.
                '[{"days": ["Monday", "Tuesday"], "startTime": "09:00", "endTime": "17:00"}]'.
            overrides_json: Optional JSON array of date overrides, e.g.
                '[{"date": "2026-12-24", "startTime": "09:00", "endTime": "12:00"}]'.
        """
        return _safe_call(
            lambda: client.create_schedule(
                name=name,
                time_zone=time_zone,
                is_default=is_default,
                availability=_parse_optional_json_list(availability_json, "availability_json"),
                overrides=_parse_optional_json_list(overrides_json, "overrides_json"),
            )
        )

    def update_schedule(
        schedule_id: int,
        name: str | None = None,
        time_zone: str | None = None,
        is_default: bool | None = None,
        availability_json: str | None = None,
        overrides_json: str | None = None,
    ) -> dict[str, Any]:
        """Update an existing availability schedule in Cal.com.

        Args:
            schedule_id: Numeric ID of the schedule to update.
            name: Optional new schedule name.
            time_zone: Optional new IANA timezone (e.g. 'Europe/Helsinki').
            is_default: Optional boolean to toggle default status.
            availability_json: Optional JSON array of weekly availability windows.
            overrides_json: Optional JSON array of date-specific overrides.
        """
        return _safe_call(
            lambda: client.update_schedule(
                schedule_id,
                name=name,
                time_zone=time_zone,
                is_default=is_default,
                availability=_parse_optional_json_list(availability_json, "availability_json"),
                overrides=_parse_optional_json_list(overrides_json, "overrides_json"),
            )
        )

    def delete_schedule(schedule_id: int) -> dict[str, Any]:
        """Delete an availability schedule by its numeric ID.

        Args:
            schedule_id: Numeric ID of the schedule to delete.
        """
        return _safe_call(lambda: client.delete_schedule(schedule_id))

    # ------------------------------------------------------------------
    # Event Types
    # ------------------------------------------------------------------
    def list_event_types(
        username: str | None = None,
        event_slug: str | None = None,
    ) -> dict[str, Any]:
        """List Cal.com event types, optionally filtered by username or event slug.

        Args:
            username: Optional Cal.com username to filter event types.
            event_slug: Optional event type slug to filter by.
        """
        return _safe_call(
            lambda: client.list_event_types(username=username, event_slug=event_slug)
        )

    def get_event_type(event_type_id: int) -> dict[str, Any]:
        """Get details of a specific event type by its numeric ID.

        Args:
            event_type_id: Numeric ID of the event type.
        """
        return _safe_call(lambda: client.get_event_type(event_type_id))

    def create_event_type(
        title: str,
        slug: str,
        length_in_minutes: int,
        description: str | None = None,
        schedule_id: int | None = None,
        slot_interval: int | None = None,
        minimum_booking_notice: int | None = None,
        before_event_buffer: int | None = None,
        after_event_buffer: int | None = None,
    ) -> dict[str, Any]:
        """Create a new Cal.com event type.

        Args:
            title: Display title of the event type (e.g. '30 Min Meeting').
            slug: URL slug for the event type (e.g. '30min').
            length_in_minutes: Duration in minutes (must be >= 1).
            description: Optional description.
            schedule_id: Optional numeric schedule ID to link to this event type.
            slot_interval: Optional slot interval in minutes.
            minimum_booking_notice: Optional minimum notice in minutes before booking.
            before_event_buffer: Optional buffer time in minutes before the event.
            after_event_buffer: Optional buffer time in minutes after the event.
        """
        return _safe_call(
            lambda: client.create_event_type(
                title=title,
                slug=slug,
                length_in_minutes=length_in_minutes,
                description=description,
                schedule_id=schedule_id,
                slot_interval=slot_interval,
                minimum_booking_notice=minimum_booking_notice,
                before_event_buffer=before_event_buffer,
                after_event_buffer=after_event_buffer,
            )
        )

    def update_event_type(
        event_type_id: int,
        title: str | None = None,
        slug: str | None = None,
        length_in_minutes: int | None = None,
        description: str | None = None,
        schedule_id: int | None = None,
        slot_interval: int | None = None,
        minimum_booking_notice: int | None = None,
        before_event_buffer: int | None = None,
        after_event_buffer: int | None = None,
    ) -> dict[str, Any]:
        """Update an existing Cal.com event type.

        Args:
            event_type_id: Numeric ID of the event type to update.
            title: Optional new title.
            slug: Optional new URL slug.
            length_in_minutes: Optional new duration in minutes.
            description: Optional new description.
            schedule_id: Optional numeric schedule ID.
            slot_interval: Optional slot interval in minutes.
            minimum_booking_notice: Optional minimum notice in minutes.
            before_event_buffer: Optional buffer before event in minutes.
            after_event_buffer: Optional buffer after event in minutes.
        """
        return _safe_call(
            lambda: client.update_event_type(
                event_type_id,
                title=title,
                slug=slug,
                length_in_minutes=length_in_minutes,
                description=description,
                schedule_id=schedule_id,
                slot_interval=slot_interval,
                minimum_booking_notice=minimum_booking_notice,
                before_event_buffer=before_event_buffer,
                after_event_buffer=after_event_buffer,
            )
        )

    def delete_event_type(event_type_id: int) -> dict[str, Any]:
        """Delete a Cal.com event type by its numeric ID.

        Args:
            event_type_id: Numeric ID of the event type to delete.
        """
        return _safe_call(lambda: client.delete_event_type(event_type_id))

    # ------------------------------------------------------------------
    # Slots & Reservations
    # ------------------------------------------------------------------
    def get_available_slots(
        start: str,
        end: str,
        event_type_id: int | None = None,
        event_type_slug: str | None = None,
        username: str | None = None,
        team_slug: str | None = None,
        organization_slug: str | None = None,
        time_zone: str = default_timezone,
        duration: int | None = None,
        slot_format: str = "range",
        booking_uid_to_reschedule: str | None = None,
    ) -> dict[str, Any]:
        """Get available bookable time slots within a start and end date/time range.

        Provide either `event_type_id` OR (`event_type_slug` + `username` or `team_slug`).

        Args:
            start: Range start in UTC ISO 8601 format (e.g. '2026-12-07' or '2026-12-07T00:00:00Z').
            end: Range end in UTC ISO 8601 format (e.g. '2026-12-10' or '2026-12-10T23:59:59Z').
            event_type_id: Numeric event type ID.
            event_type_slug: Event type slug (used with username or team_slug).
            username: Host username (used with event_type_slug).
            team_slug: Team slug (used with event_type_slug).
            organization_slug: Optional organization slug.
            time_zone: Timezone for returned slot times (default: 'Europe/Helsinki').
            duration: Optional slot duration in minutes for multi-duration event types.
            slot_format: Output format: 'range' (start + end) or 'time' (start only).
            booking_uid_to_reschedule: Optional booking UID when checking slots for rescheduling.
        """
        return _safe_call(
            lambda: client.get_available_slots(
                start=start,
                end=end,
                event_type_id=event_type_id,
                event_type_slug=event_type_slug,
                username=username,
                team_slug=team_slug,
                organization_slug=organization_slug,
                time_zone=time_zone,
                duration=duration,
                slot_format=slot_format,
                booking_uid_to_reschedule=booking_uid_to_reschedule,
            )
        )

    def reserve_slot(
        event_type_id: int,
        slot_start: str,
        slot_duration: int | None = None,
        reservation_duration: int | None = None,
    ) -> dict[str, Any]:
        """Temporarily reserve an available time slot so others cannot book it.

        Args:
            event_type_id: Numeric ID of the event type.
            slot_start: Slot start timestamp in ISO 8601 UTC (e.g. '2026-12-08T08:00:00Z').
            slot_duration: Optional meeting duration in minutes.
            reservation_duration: Optional hold duration in minutes (default 5).
        """
        return _safe_call(
            lambda: client.reserve_slot(
                event_type_id=event_type_id,
                slot_start=slot_start,
                slot_duration=slot_duration,
                reservation_duration=reservation_duration,
            )
        )

    def get_slot_reservation(reservation_uid: str) -> dict[str, Any]:
        """Get details of an existing slot reservation by its UID.

        Args:
            reservation_uid: Reservation UID returned by reserve_slot.
        """
        return _safe_call(lambda: client.get_slot_reservation(reservation_uid))

    def release_slot_reservation(reservation_uid: str) -> dict[str, Any]:
        """Release (delete) a temporary slot reservation by its UID.

        Args:
            reservation_uid: Reservation UID to release.
        """
        return _safe_call(lambda: client.release_slot_reservation(reservation_uid))

    # ------------------------------------------------------------------
    # Bookings
    # ------------------------------------------------------------------
    def list_bookings(
        status: str | None = None,
        attendee_email: str | None = None,
        attendee_name: str | None = None,
        event_type_id: int | None = None,
        after_start: str | None = None,
        before_end: str | None = None,
        limit: int = 20,
        cursor: str | None = None,
    ) -> dict[str, Any]:
        """List Cal.com bookings with optional status, attendee, and date filters.

        Args:
            status: Optional status filter: 'upcoming', 'recurring', 'unconfirmed',
                'past', or 'cancelled'.
            attendee_email: Optional attendee email filter.
            attendee_name: Optional attendee name filter.
            event_type_id: Optional numeric event type ID filter.
            after_start: Optional ISO 8601 UTC timestamp; return bookings starting after this time.
            before_end: Optional ISO 8601 UTC timestamp; return bookings ending before this time.
            limit: Maximum number of bookings to return per page (default 20).
            cursor: Optional pagination cursor from a previous list_bookings response.
        """
        return _safe_call(
            lambda: client.list_bookings(
                status=status,
                attendee_email=attendee_email,
                attendee_name=attendee_name,
                event_type_id=event_type_id,
                after_start=after_start,
                before_end=before_end,
                limit=limit,
                cursor=cursor,
            )
        )

    def get_booking(booking_uid: str) -> dict[str, Any]:
        """Retrieve details of a specific booking by its UID.

        Args:
            booking_uid: The unique identifier (UID) of the booking.
        """
        return _safe_call(lambda: client.get_booking(booking_uid))

    def create_booking(
        start: str,
        attendee_name: str,
        attendee_email: str,
        attendee_time_zone: str = default_timezone,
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
    ) -> dict[str, Any]:
        """Create a new Cal.com booking.

        Provide either `event_type_id` OR (`event_type_slug` + `username` or `team_slug`).

        Args:
            start: Start time in ISO 8601 UTC format (e.g. '2026-12-08T08:00:00Z').
            attendee_name: Full name of the attendee.
            attendee_email: Email address of the attendee.
            attendee_time_zone: Attendee IANA timezone (default: 'Europe/Helsinki').
            event_type_id: Numeric ID of the event type.
            event_type_slug: Slug of the event type (used with username or team_slug).
            username: Host username (used with event_type_slug).
            team_slug: Team slug (used with event_type_slug).
            organization_slug: Optional organization slug.
            attendee_language: Optional ISO 639-1 language code (e.g. 'en', 'zh', 'fi').
            attendee_phone_number: Optional phone number in international format (e.g. '+358...').
            length_in_minutes: Optional duration in minutes for multi-duration event types.
            guests: Optional list of additional guest email addresses.
            meeting_url: Optional custom meeting URL.
            notes: Optional booking notes.
        """
        return _safe_call(
            lambda: client.create_booking(
                start=start,
                attendee_name=attendee_name,
                attendee_email=attendee_email,
                attendee_time_zone=attendee_time_zone,
                event_type_id=event_type_id,
                event_type_slug=event_type_slug,
                username=username,
                team_slug=team_slug,
                organization_slug=organization_slug,
                attendee_language=attendee_language,
                attendee_phone_number=attendee_phone_number,
                length_in_minutes=length_in_minutes,
                guests=guests,
                meeting_url=meeting_url,
                notes=notes,
            )
        )

    def reschedule_booking(
        booking_uid: str,
        start: str,
        rescheduling_reason: str | None = None,
        length_in_minutes: int | None = None,
    ) -> dict[str, Any]:
        """Reschedule an existing accepted or pending booking to a new start time.

        Args:
            booking_uid: UID of the booking to reschedule.
            start: New start time in ISO 8601 UTC format (e.g. '2026-12-09T10:00:00Z').
            rescheduling_reason: Optional reason for rescheduling.
            length_in_minutes: Optional new duration in minutes.
        """
        return _safe_call(
            lambda: client.reschedule_booking(
                booking_uid,
                start=start,
                rescheduling_reason=rescheduling_reason,
                length_in_minutes=length_in_minutes,
            )
        )

    def cancel_booking(
        booking_uid: str,
        cancellation_reason: str | None = None,
        cancel_subsequent_bookings: bool | None = None,
        seat_uid: str | None = None,
    ) -> dict[str, Any]:
        """Cancel an existing booking by its UID.

        Args:
            booking_uid: UID of the booking to cancel.
            cancellation_reason: Optional reason for cancellation.
            cancel_subsequent_bookings: For recurring series, cancel subsequent occurrences too.
            seat_uid: Optional seat UID when cancelling a single seat in a seated booking.
        """
        return _safe_call(
            lambda: client.cancel_booking(
                booking_uid,
                cancellation_reason=cancellation_reason,
                cancel_subsequent_bookings=cancel_subsequent_bookings,
                seat_uid=seat_uid,
            )
        )

    def confirm_booking(booking_uid: str) -> dict[str, Any]:
        """Confirm a pending booking that requires host confirmation.

        Args:
            booking_uid: UID of the pending booking.
        """
        return _safe_call(lambda: client.confirm_booking(booking_uid))

    def decline_booking(
        booking_uid: str,
        reason: str | None = None,
    ) -> dict[str, Any]:
        """Decline a pending booking.

        Args:
            booking_uid: UID of the pending booking.
            reason: Optional reason for declining.
        """
        return _safe_call(lambda: client.decline_booking(booking_uid, reason=reason))

    # ------------------------------------------------------------------
    # Calendars & Out of Office
    # ------------------------------------------------------------------
    def list_calendars() -> dict[str, Any]:
        """List connected calendars (returns credentialId and externalId needed for busy times)."""
        return _safe_call(client.list_calendars)

    def get_busy_times(
        date_from: str,
        date_to: str,
        calendars: list[str],
        time_zone: str = default_timezone,
    ) -> dict[str, Any]:
        """Get busy intervals from connected calendars.

        Args:
            date_from: Start date (e.g. '2026-12-07' or ISO timestamp).
            date_to: End date (e.g. '2026-12-10' or ISO timestamp).
            calendars: List of calendar identifiers formatted as '<credentialId>,<externalId>'
                (obtain these via list_calendars first).
            time_zone: IANA timezone (default: 'Europe/Helsinki').
        """
        return _safe_call(
            lambda: client.get_busy_times(
                date_from=date_from,
                date_to=date_to,
                calendars=calendars,
                time_zone=time_zone,
            )
        )

    def list_ooo(
        take: int | None = None,
        skip: int | None = None,
    ) -> dict[str, Any]:
        """List out-of-office (OOO) entries for the authenticated user.

        Args:
            take: Optional max number of entries to return.
            skip: Optional number of entries to skip.
        """
        return _safe_call(lambda: client.list_ooo(take=take, skip=skip))

    def create_ooo(
        start: str,
        end: str,
        reason: str | None = None,
        notes: str | None = None,
        to_user_id: int | None = None,
    ) -> dict[str, Any]:
        """Create an out-of-office (OOO) entry.

        Args:
            start: OOO start timestamp in ISO 8601 UTC (e.g. '2026-12-20T00:00:00.000Z').
            end: OOO end timestamp in ISO 8601 UTC (e.g. '2026-12-27T23:59:59.999Z').
            reason: Optional reason ('unspecified', 'vacation', 'travel', 'sick', etc.).
            notes: Optional notes.
            to_user_id: Optional numeric user ID to redirect bookings to.
        """
        return _safe_call(
            lambda: client.create_ooo(
                start=start,
                end=end,
                reason=reason,
                notes=notes,
                to_user_id=to_user_id,
            )
        )

    def delete_ooo(ooo_id: int) -> dict[str, Any]:
        """Delete an out-of-office (OOO) entry by its numeric ID.

        Args:
            ooo_id: Numeric ID of the OOO entry.
        """
        return _safe_call(lambda: client.delete_ooo(ooo_id))

    return [
        # Profile
        get_my_profile,
        # Schedules
        list_schedules,
        get_default_schedule,
        get_schedule,
        create_schedule,
        update_schedule,
        delete_schedule,
        # Event Types
        list_event_types,
        get_event_type,
        create_event_type,
        update_event_type,
        delete_event_type,
        # Slots
        get_available_slots,
        reserve_slot,
        get_slot_reservation,
        release_slot_reservation,
        # Bookings
        list_bookings,
        get_booking,
        create_booking,
        reschedule_booking,
        cancel_booking,
        confirm_booking,
        decline_booking,
        # Calendars & OOO
        list_calendars,
        get_busy_times,
        list_ooo,
        create_ooo,
        delete_ooo,
    ]
