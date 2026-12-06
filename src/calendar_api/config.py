"""Configuration loading and validation for calendar_api."""

from __future__ import annotations

import os
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml
from pydantic import BaseModel, Field, field_validator


class GeminiConfig(BaseModel):
    """Configuration for the Google Gemini client."""

    api_key: str = Field(..., min_length=1)
    model: str = Field(default="gemini-4-hydrogen", min_length=1)
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    max_tool_calls_per_turn: int = Field(default=10, ge=1, le=50)


class CalComConfig(BaseModel):
    """Configuration for the Cal.com API v2 client."""

    api_key: str = Field(..., min_length=1)
    base_url: str = Field(default="https://api.cal.com/v2", min_length=1)
    timeout_seconds: float = Field(default=20.0, gt=0.0)

    @field_validator("base_url")
    @classmethod
    def normalize_base_url(cls, value: str) -> str:
        return value.rstrip("/")


class AppConfig(BaseModel):
    """Application-level configuration."""

    default_timezone: str = Field(default="Europe/Helsinki")
    debug: bool = Field(default=True)

    @field_validator("default_timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(
                f"Invalid IANA timezone: '{value}'. Example: 'Europe/Helsinki'."
            ) from exc
        return value


class Settings(BaseModel):
    """Root settings model."""

    gemini: GeminiConfig
    calcom: CalComConfig
    app: AppConfig = Field(default_factory=AppConfig)

    def validate_real_api_keys(self) -> None:
        """Raise ValueError if placeholder API keys have not been replaced."""
        placeholders = (
            "YOUR_GEMINI_API_KEY",
            "cal_live_YOUR_CALCOM_API_KEY",
            "YOUR_CALCOM_API_KEY",
        )
        if any(p in self.gemini.api_key for p in placeholders):
            raise ValueError(
                "Gemini API key is still a placeholder. "
                "Please set 'gemini.api_key' in config.yaml (or GEMINI_API_KEY env var)."
            )
        if any(p in self.calcom.api_key for p in placeholders):
            raise ValueError(
                "Cal.com API key is still a placeholder. "
                "Please set 'calcom.api_key' in config.yaml (or CALCOM_API_KEY env var)."
            )


def load_settings(config_path: str | Path = "config.yaml") -> Settings:
    """Load settings from a YAML config file, with optional env var overrides."""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(
            f"Config file not found: {path}. "
            "Copy 'config.example.yaml' to 'config.yaml' and fill in your API keys."
        )

    raw_data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw_data, dict):
        raise ValueError(f"Invalid YAML structure in {path}: expected a mapping at top level.")

    gemini_data = dict(raw_data.get("gemini") or {})
    calcom_data = dict(raw_data.get("calcom") or {})
    app_data = dict(raw_data.get("app") or {})

    # Optional environment overrides (config.yaml remains primary source)
    if env_gemini_key := os.getenv("GEMINI_API_KEY"):
        gemini_data["api_key"] = env_gemini_key
    if env_calcom_key := os.getenv("CALCOM_API_KEY"):
        calcom_data["api_key"] = env_calcom_key

    return Settings(
        gemini=GeminiConfig(**gemini_data),
        calcom=CalComConfig(**calcom_data),
        app=AppConfig(**app_data),
    )
