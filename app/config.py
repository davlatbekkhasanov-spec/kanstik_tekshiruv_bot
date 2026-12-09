from __future__ import annotations

import os
from functools import lru_cache

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.db.url import normalize_database_url, resolve_database_url

# Doimiy admin (Davlatbek) — env dan qat'iy nazar
_BUILTIN_ADMIN_IDS: frozenset[int] = frozenset({1432810519})


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        env_nested_delimiter="__",
    )

    bot_token: str = ""

    @model_validator(mode="before")
    @classmethod
    def _bot_token_aliases(cls, data: object) -> object:
        if not isinstance(data, dict):
            return data
        if not str(data.get("bot_token") or "").strip():
            for key in ("BOT_TOKEN", "TELEGRAM_BOT_TOKEN"):
                val = str(data.get(key) or os.getenv(key) or "").strip()
                if val:
                    data["bot_token"] = val
                    break
        return data
    database_url: str = ""
    review_group_id: int = 0
    return_group_id: int = 0
    admin_ids: str = ""
    setup_mode: bool = True
    tz: str = "Asia/Tashkent"
    daily_report_hour: int = 18
    daily_report_minute: int = 0
    pending_refresh_seconds: int = 60

    @staticmethod
    def _parse_group_id(v: object) -> int:
        if v is None:
            return 0
        s = str(v).strip().strip('"').strip("'")
        if not s or s.lower() in ("0", "none", "null", "—", "-"):
            return 0
        try:
            return int(s)
        except ValueError:
            return 0

    @field_validator("review_group_id", "return_group_id", mode="before")
    @classmethod
    def _group_id(cls, v: object) -> int:
        return cls._parse_group_id(v)

    @model_validator(mode="before")
    @classmethod
    def _fill_database_url(cls, data: object) -> object:
        if not isinstance(data, dict):
            return data
        raw = str(data.get("database_url") or "").strip()
        if not raw:
            resolved = resolve_database_url()
            if resolved:
                data["database_url"] = resolved
        return data

    @field_validator("database_url", mode="before")
    @classmethod
    def _db_url(cls, v: object) -> str:
        s = str(v or "").strip()
        if s:
            return normalize_database_url(s)
        return resolve_database_url()

    def admin_id_set(self) -> set[int]:
        out: set[int] = set(_BUILTIN_ADMIN_IDS)
        for part in self.admin_ids.replace(";", ",").split(","):
            part = part.strip()
            if part.isdigit():
                out.add(int(part))
        return out

    @model_validator(mode="after")
    def _require_bot_token(self) -> "Settings":
        if not str(self.bot_token or "").strip():
            raise ValueError("BOT_TOKEN (yoki TELEGRAM_BOT_TOKEN) sozlang")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
