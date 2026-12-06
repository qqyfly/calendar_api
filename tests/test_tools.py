"""Tests for Gemini tool wrappers and google-genai FunctionDeclaration compatibility."""

from __future__ import annotations

import json

import httpx
from google import genai
from google.genai import types

from calendar_api.calcom_client import CalComClient
from calendar_api.tools import build_calcom_tools


def _mock_client(status_code: int = 200, payload: dict | None = None) -> CalComClient:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code,
            json=payload or {"status": "success", "echo_path": request.url.path},
        )

    return CalComClient(
        api_key="cal_live_test",
        transport=httpx.MockTransport(handler),
    )


def test_all_tools_generate_valid_gemini_function_declarations() -> None:
    """Verify google-genai can introspect every exposed tool into a valid schema."""
    genai_client = genai.Client(api_key="dummy-key-for-schema-check")
    with _mock_client() as cal_client:
        tools = build_calcom_tools(cal_client, default_timezone="Europe/Helsinki")
        assert len(tools) >= 20
        for fn in tools:
            decl = types.FunctionDeclaration.from_callable(client=genai_client, callable=fn)
            assert decl.name == fn.__name__
            assert decl.description


def test_tool_returns_structured_error_instead_of_raising() -> None:
    with _mock_client(
        status_code=400,
        payload={"status": "error", "error": {"message": "Invalid slot time"}},
    ) as cal_client:
        tools = {fn.__name__: fn for fn in build_calcom_tools(cal_client)}
        result = tools["get_available_slots"](start="bad", end="bad", event_type_id=1)

    assert result["status"] == "error"
    assert result["http_status"] == 400
    assert result["message"] == "Invalid slot time"


def test_create_schedule_parses_availability_json() -> None:
    captured_body: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_body.update(json.loads(request.content.decode("utf-8")))
        return httpx.Response(201, json={"status": "success", "data": {"id": 99}})

    client = CalComClient(api_key="cal_live_test", transport=httpx.MockTransport(handler))
    with client:
        tools = {fn.__name__: fn for fn in build_calcom_tools(client, "Europe/Helsinki")}
        res = tools["create_schedule"](
            name="Helsinki Work Hours",
            is_default=True,
            availability_json=(
                '[{"days": ["Monday", "Tuesday"], "startTime": "09:00", "endTime": "17:00"}]'
            ),
        )

    assert res["status"] == "success"
    assert captured_body["timeZone"] == "Europe/Helsinki"
    assert captured_body["availability"] == [
        {"days": ["Monday", "Tuesday"], "startTime": "09:00", "endTime": "17:00"}
    ]
