"""Convenience entry point to run the Cal.com v2 Gemini Chatbot via `python main.py`."""

from __future__ import annotations

import sys

from calendar_api.cli import main

if __name__ == "__main__":
    sys.exit(main())
