"""Interactive CLI entry point for the Cal.com v2 Gemini Chatbot."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from calendar_api.agent import CalendarChatbot
from calendar_api.calcom_client import APICallEvent
from calendar_api.config import load_settings

console = Console()


def _format_preview(data: object, max_len: int = 300) -> str:
    text = json.dumps(data, ensure_ascii=False)
    if len(text) > max_len:
        return text[:max_len] + "...(truncated)"
    return text


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cal-chat",
        description="Gemini Chatbot for calling Cal.com API v2 endpoints.",
    )
    parser.add_argument(
        "-c",
        "--config",
        type=Path,
        default=Path("config.yaml"),
        help="Path to YAML configuration file (default: config.yaml).",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Override the Gemini model ID from config.yaml.",
    )
    debug_group = parser.add_mutually_exclusive_group()
    debug_group.add_argument(
        "--debug",
        dest="debug",
        action="store_true",
        default=None,
        help="Show Cal.com API v2 request/response trace logs.",
    )
    debug_group.add_argument(
        "--no-debug",
        dest="debug",
        action="store_false",
        default=None,
        help="Hide Cal.com API v2 debug trace logs.",
    )
    return parser


def _print_help() -> None:
    console.print(
        Panel(
            "[bold]/tools[/bold]  - List all exposed Cal.com API v2 tool functions\n"
            "[bold]/debug[/bold]  - Toggle API request/response trace printing\n"
            "[bold]/reset[/bold]  - Clear chat history and start a new session\n"
            "[bold]/help[/bold]   - Show this help message\n"
            "[bold]/exit[/bold]   - Exit the chatbot (or Ctrl+D / Ctrl+C)",
            title="Commands",
            border_style="cyan",
        )
    )


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        settings = load_settings(args.config)
        if args.model:
            settings.gemini.model = args.model
        if args.debug is not None:
            settings.app.debug = args.debug
        settings.validate_real_api_keys()
    except (FileNotFoundError, ValueError) as exc:
        console.print(f"[bold red]Configuration error:[/bold red] {exc}")
        return 1

    debug_state = {"enabled": settings.app.debug}

    def on_api_event(event: APICallEvent) -> None:
        if not debug_state["enabled"]:
            return
        version_tag = f" | cal-api-version: {event.api_version}" if event.api_version else ""
        status_color = "green" if 200 <= event.status_code < 300 else "red"
        lines = [
            f"[bold cyan]{event.method} {event.path}[/bold cyan]{version_tag}",
            f"Status: [{status_color}]{event.status_code}[/{status_color}]",
        ]
        if event.params:
            lines.append(f"Params: {_format_preview(event.params)}")
        if event.json_body:
            lines.append(f"Body:   {_format_preview(event.json_body)}")
        lines.append(f"Resp:   {_format_preview(event.response_body)}")
        console.print(Panel("\n".join(lines), title="Cal.com API v2", border_style="dim"))

    with CalendarChatbot(settings, api_event_hook=on_api_event) as bot:
        console.print(
            Panel(
                f"Model: [bold]{settings.gemini.model}[/bold]\n"
                f"Cal.com Base URL: [bold]{settings.calcom.base_url}[/bold]\n"
                f"Default Timezone: [bold]{settings.app.default_timezone}[/bold]\n"
                f"Exposed Tools: [bold]{len(bot.tool_names)}[/bold]  |  "
                f"Debug: [bold]{'ON' if debug_state['enabled'] else 'OFF'}[/bold]\n"
                "Type [bold]/help[/bold] for commands or start chatting directly.",
                title="Cal.com v2 Gemini Chatbot",
                border_style="green",
            )
        )

        while True:
            try:
                user_input = console.input("\n[bold blue]You>[/bold blue] ").strip()
            except (KeyboardInterrupt, EOFError):
                console.print("\n[dim]Bye![/dim]")
                return 0

            if not user_input:
                continue

            lower = user_input.lower()
            if lower in {"/exit", "/quit", "exit", "quit"}:
                console.print("[dim]Bye![/dim]")
                return 0
            if lower == "/help":
                _print_help()
                continue
            if lower == "/tools":
                console.print(
                    Panel(
                        "\n".join(f"- {name}" for name in bot.tool_names),
                        title=f"Exposed Cal.com API v2 Tools ({len(bot.tool_names)})",
                        border_style="cyan",
                    )
                )
                continue
            if lower == "/debug":
                debug_state["enabled"] = not debug_state["enabled"]
                console.print(
                    f"[yellow]Debug tracing is now "
                    f"{'ON' if debug_state['enabled'] else 'OFF'}.[/yellow]"
                )
                continue
            if lower == "/reset":
                bot.reset()
                console.print("[yellow]Chat history cleared.[/yellow]")
                continue

            try:
                reply = bot.send_message(user_input)
                console.print("\n[bold green]Assistant>[/bold green]")
                console.print(Markdown(reply))
            except Exception as exc:
                console.print(f"[bold red]Error:[/bold red] {exc}")


if __name__ == "__main__":
    sys.exit(main())
