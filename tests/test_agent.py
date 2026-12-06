"""Tests for CalendarChatbot orchestration with mocked Gemini client."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from calendar_api.agent import CalendarChatbot, build_system_instruction
from calendar_api.calcom_client import CalComClient
from calendar_api.config import AppConfig, CalComConfig, GeminiConfig, Settings


@dataclass
class _FakeResponse:
    text: str


class _FakeChat:
    def __init__(self, model: str, config: Any) -> None:
        self.model = model
        self.config = config
        self.messages: list[str] = []

    def send_message(self, message: str) -> _FakeResponse:
        self.messages.append(message)
        return _FakeResponse(text=f"Echo: {message}")


class _FakeChats:
    def __init__(self) -> None:
        self.created: list[_FakeChat] = []

    def create(self, *, model: str, config: Any) -> _FakeChat:
        chat = _FakeChat(model=model, config=config)
        self.created.append(chat)
        return chat


class _FakeGenAIClient:
    def __init__(self) -> None:
        self.chats = _FakeChats()


def test_system_instruction_includes_helsinki_timezone() -> None:
    prompt = build_system_instruction("Europe/Helsinki")
    assert "Europe/Helsinki" in prompt
    assert "Cal.com API v2" in prompt


def test_chatbot_wires_tools_and_supports_reset() -> None:
    settings = Settings(
        gemini=GeminiConfig(api_key="test-gemini", model="gemini-4-hydrogen"),
        calcom=CalComConfig(api_key="cal_live_test"),
        app=AppConfig(default_timezone="Europe/Helsinki", debug=False),
    )
    fake_genai = _FakeGenAIClient()
    cal_client = CalComClient(
        api_key="cal_live_test",
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"status": "success"})),
    )

    with CalendarChatbot(settings, calcom_client=cal_client, genai_client=fake_genai) as bot:
        assert "list_bookings" in bot.tool_names
        assert "get_available_slots" in bot.tool_names
        assert "create_booking" in bot.tool_names
        assert len(fake_genai.chats.created) == 1
        assert fake_genai.chats.created[0].model == "gemini-4-hydrogen"
        assert len(fake_genai.chats.created[0].config.tools) == len(bot.tool_names)

        assert bot.send_message("查看我的预约") == "Echo: 查看我的预约"
        bot.reset()
        assert len(fake_genai.chats.created) == 2

    cal_client.close()
