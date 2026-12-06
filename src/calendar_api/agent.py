"""Gemini-powered Chatbot orchestrating Cal.com API v2 tool calls."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from google import genai
from google.genai import types

from calendar_api.calcom_client import APICallEvent, CalComClient
from calendar_api.config import Settings
from calendar_api.tools import build_calcom_tools


def build_system_instruction(default_timezone: str) -> str:
    """Build the system instruction with live local time context."""
    now = datetime.now(ZoneInfo(default_timezone))
    return (
        "You are a helpful Cal.com scheduling assistant powered by Gemini and Cal.com API v2.\n"
        f"Current local date and time: {now.isoformat()} (Timezone: {default_timezone}).\n\n"
        "Guidelines:\n"
        "1. Always use the provided Cal.com API v2 tools to inspect or modify calendar data; "
        "never fabricate booking UIDs, event type IDs, schedule IDs, or available time slots.\n"
        "2. When you need context such as the user's username, eventTypeId, scheduleId, or "
        "connected calendar identifiers, call `get_my_profile`, `list_event_types`, "
        "`list_schedules`, or `list_calendars` first.\n"
        "3. Interpret relative dates/times (like 'today', 'tomorrow 10:00') using "
        f"{default_timezone} unless the user explicitly specifies another timezone. Convert "
        "timestamps to ISO 8601 UTC (ending with 'Z') when calling endpoints that require UTC "
        "(`start`, `end`, `slot_start`).\n"
        "4. Present times back to the user clearly in their timezone "
        f"({default_timezone} by default).\n"
        "5. If a Cal.com API call returns an error object, explain the cause clearly and ask for "
        "missing or corrected parameters.\n"
        "6. Reply in the same language the user uses."
    )


class CalendarChatbot:
    """Multi-turn Gemini chatbot wired to Cal.com API v2 tools."""

    def __init__(
        self,
        settings: Settings,
        *,
        calcom_client: CalComClient | None = None,
        genai_client: Any | None = None,
        api_event_hook: Callable[[APICallEvent], None] | None = None,
    ) -> None:
        self.settings = settings
        self._owns_calcom_client = calcom_client is None
        self.calcom_client = calcom_client or CalComClient(
            api_key=settings.calcom.api_key,
            base_url=settings.calcom.base_url,
            timeout_seconds=settings.calcom.timeout_seconds,
            event_hook=api_event_hook,
        )
        self.genai_client = genai_client or genai.Client(api_key=settings.gemini.api_key)
        self.tools = build_calcom_tools(
            self.calcom_client,
            default_timezone=settings.app.default_timezone,
        )
        self._chat = self._create_chat()

    def _create_chat(self) -> Any:
        config = types.GenerateContentConfig(
            system_instruction=build_system_instruction(self.settings.app.default_timezone),
            temperature=self.settings.gemini.temperature,
            tools=self.tools,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                maximum_remote_calls=self.settings.gemini.max_tool_calls_per_turn,
            ),
        )
        return self.genai_client.chats.create(
            model=self.settings.gemini.model,
            config=config,
        )

    @property
    def tool_names(self) -> list[str]:
        return [tool.__name__ for tool in self.tools]

    def send_message(self, user_message: str) -> str:
        """Send a user message and return Gemini's final response text."""
        response = self._chat.send_message(user_message)
        return response.text or "(No text response returned by model)"

    def reset(self) -> None:
        """Start a fresh chat session with refreshed current-time system prompt."""
        self._chat = self._create_chat()

    def close(self) -> None:
        if self._owns_calcom_client:
            self.calcom_client.close()

    def __enter__(self) -> CalendarChatbot:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
