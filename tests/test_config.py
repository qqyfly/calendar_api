"""Tests for configuration loading and validation."""

from __future__ import annotations

from pathlib import Path

import pytest

from calendar_api.config import load_settings


def test_load_settings_defaults_to_helsinki(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("CALCOM_API_KEY", raising=False)

    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        """
gemini:
  api_key: "real-gemini-key"
calcom:
  api_key: "cal_live_real_key"
  base_url: "https://api.cal.com/v2/"
""".strip(),
        encoding="utf-8",
    )

    settings = load_settings(cfg)
    assert settings.app.default_timezone == "Europe/Helsinki"
    assert settings.calcom.base_url == "https://api.cal.com/v2"
    assert settings.gemini.model == "gemini-4-hydrogen"
    settings.validate_real_api_keys()


def test_load_settings_rejects_invalid_timezone(tmp_path: Path) -> None:
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        """
gemini:
  api_key: "real-gemini-key"
calcom:
  api_key: "cal_live_real_key"
app:
  default_timezone: "Invalid/Zone"
""".strip(),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Invalid IANA timezone"):
        load_settings(cfg)


def test_validate_real_api_keys_catches_placeholder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("CALCOM_API_KEY", raising=False)

    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        """
gemini:
  api_key: "YOUR_GEMINI_API_KEY"
calcom:
  api_key: "cal_live_real_key"
""".strip(),
        encoding="utf-8",
    )

    settings = load_settings(cfg)
    with pytest.raises(ValueError, match="Gemini API key is still a placeholder"):
        settings.validate_real_api_keys()


def test_load_example_config_file() -> None:
    settings = load_settings(Path("config.example.yaml"))
    assert settings.app.default_timezone == "Europe/Helsinki"
    assert settings.calcom.base_url == "https://api.cal.com/v2"
