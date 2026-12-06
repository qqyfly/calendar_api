# Cal.com API v2 Gemini Chatbot

A conversational scheduling chatbot built with **Google Gemini (`google-genai`)** and **Cal.com API v2** in Python. Version 1 focuses on enabling natural-language chat to reliably invoke core Cal.com API v2 endpoints.

## Features & Supported Cal.com API v2 Endpoints

Using Gemini Function Calling, the chatbot invokes the following core Cal.com API v2 endpoints and automatically sends the required `cal-api-version` header per resource group:

- **Profile**: `GET /v2/me`
- **Schedules**: `GET/POST /v2/schedules`, `GET /v2/schedules/default`, `GET/PATCH/DELETE /v2/schedules/{scheduleId}`
- **Event Types**: `GET/POST /v2/event-types`, `GET/PATCH/DELETE /v2/event-types/{eventTypeId}`
- **Slots & Reservations**: `GET /v2/slots`, `POST /v2/slots/reservations`, `GET/DELETE /v2/slots/reservations/{uid}`
- **Bookings**: `GET/POST /v2/bookings`, `GET /v2/bookings/{bookingUid}`, `POST .../reschedule|cancel|confirm|decline`
- **Calendars & OOO**: `GET /v2/calendars`, `GET /v2/calendars/busy-times`, `GET/POST /v2/me/ooo`, `DELETE /v2/me/ooo/{oooId}`

Default timezone: `Europe/Helsinki`.

## Project Structure

```text
calendar_api/
├── .gitignore
├── .python-version            # Local pyenv virtualenv (calendar_api)
├── LICENSE
├── README.md
├── config.example.yaml        # Configuration template
├── config.yaml                # Local configuration with real API keys (gitignored)
├── pyproject.toml             # Project metadata, dependencies, pytest/ruff settings
├── main.py                    # Convenience entry point (`python main.py`)
├── src/
│   └── calendar_api/
│       ├── __init__.py
│       ├── config.py          # YAML config loader & Pydantic validation
│       ├── calcom_client.py   # Cal.com API v2 HTTP client
│       ├── tools.py           # Tool functions exposed to Gemini
│       ├── agent.py           # Multi-turn Gemini chat & tool orchestration
│       └── cli.py             # Interactive CLI & API debug tracing
└── tests/
    ├── test_config.py
    ├── test_calcom_client.py
    ├── test_tools.py
    └── test_agent.py
```

## Setup (Local `pyenv` Virtual Environment)

This project uses a project-local `pyenv` virtual environment (`calendar_api`, configured in `.python-version`):

```bash
# On a fresh clone, create and bind the local pyenv virtualenv
pyenv virtualenv 3.13.16 calendar_api
pyenv local calendar_api

# Install the package and dev dependencies
pip install -e ".[dev]"
```

> Note: If your shell exports a global `PYENV_VERSION` environment variable, run `unset PYENV_VERSION` so `.python-version` takes effect.

## API Key Configuration

1. Copy the template if `config.yaml` does not exist yet:
   ```bash
   cp config.example.yaml config.yaml
   ```
2. Edit `config.yaml` and fill in your API keys:
   - `gemini.api_key`: Your Gemini API key created in [Google AI Studio](https://aistudio.google.com/) (Google AI Pro subscribers can claim monthly Gemini API credits in AI Studio).
   - `calcom.api_key`: Your Cal.com API v2 key generated from the Cal.com Dashboard (`Settings -> Developer -> API keys`, typically prefixed with `cal_live_`).

```yaml
gemini:
  api_key: "YOUR_GEMINI_API_KEY"
  model: "gemini-4-hydrogen"
  temperature: 0.2
  max_tool_calls_per_turn: 10

calcom:
  api_key: "cal_live_YOUR_CALCOM_API_KEY"
  base_url: "https://api.cal.com/v2"
  timeout_seconds: 20.0

app:
  default_timezone: "Europe/Helsinki"
  debug: true
```

## Running the Chatbot

```bash
# Option 1: Run via main.py
python main.py

# Option 2: Run via the installed CLI entry point
cal-chat

# Optional flags: custom config path, model override, or disable debug logs
cal-chat --config config.yaml --model gemini-4-hydrogen --no-debug
```

Built-in interactive commands:
- `/tools` — List all Cal.com API v2 tools exposed to Gemini
- `/debug` — Toggle live Cal.com API request/response trace output
- `/reset` — Clear chat history and refresh the current-time prompt
- `/help` — Show available commands
- `/exit` — Exit the chatbot

## Running Tests & Linter

```bash
pytest
ruff check src tests main.py
```
