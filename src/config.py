"""Configuration loading and validation from environment variables."""

from __future__ import annotations

import base64
import os
from dataclasses import dataclass
from dotenv import load_dotenv


def _normalize_moodle_token(raw: str) -> str:
    value = raw.strip()
    if value.startswith("moodlemobile://") or "token=" in value:
        if "token=" in value:
            value = value.split("token=", 1)[1].split("&", 1)[0]
        padding = "=" * (-len(value) % 4)
        decoded = base64.b64decode(value + padding).decode("utf-8", errors="strict")
        parts = decoded.split(":::")
        if len(parts) >= 2 and parts[1].strip():
            return parts[1].strip()
    return value


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_float(value: str | None, default: float) -> float:
    if value is None or value.strip() == "":
        return default
    return float(value.strip())


@dataclass(frozen=True)
class Config:
    italeem_base_url: str
    italeem_token: str
    gmail_user: str
    gmail_app_password: str
    notify_email: str
    course_filters: tuple[str, ...]
    include_past_courses: bool
    attach_files: bool
    max_attachment_bytes: int
    max_total_attachments_bytes: int
    state_file: str
    gist_id: str | None
    gist_token: str | None

    @classmethod
    def from_env(cls, require_moodle: bool = True, require_email: bool = True) -> "Config":
        load_dotenv()

        base_url = os.getenv("ITALEEM_BASE_URL", "https://italeemc.iium.edu.my").strip().rstrip("/")
        token = _normalize_moodle_token(os.getenv("ITALEEM_TOKEN", ""))
        gmail_user = os.getenv("GMAIL_USER", "").strip()
        gmail_app_password = os.getenv("GMAIL_APP_PASSWORD", "").strip()
        notify_email = os.getenv("NOTIFY_EMAIL", "").strip() or gmail_user

        raw_filter = os.getenv("COURSE_FILTER", "")
        course_filters = tuple(part.strip().lower() for part in raw_filter.split(",") if part.strip())

        include_past = _parse_bool(os.getenv("INCLUDE_PAST_COURSES"), default=False)
        attach_files = _parse_bool(os.getenv("ATTACH_FILES"), default=True)
        max_att_mb = _parse_float(os.getenv("MAX_ATTACHMENT_MB"), default=5.0)
        max_total_mb = _parse_float(os.getenv("MAX_TOTAL_ATTACHMENTS_MB"), default=12.0)

        state_file = os.getenv("STATE_FILE", "state.json").strip() or "state.json"
        gist_id = os.getenv("GIST_ID", "").strip() or None
        gist_token = os.getenv("GIST_TOKEN", "").strip() or None

        missing: list[str] = []
        if require_moodle and not token:
            missing.append("ITALEEM_TOKEN")
        if require_email:
            if not gmail_user:
                missing.append("GMAIL_USER")
            if not gmail_app_password:
                missing.append("GMAIL_APP_PASSWORD")
            if not notify_email:
                missing.append("NOTIFY_EMAIL (or GMAIL_USER)")

        if missing:
            raise ValueError(f"Missing required environment variable(s): {', '.join(missing)}")

        return cls(
            italeem_base_url=base_url,
            italeem_token=token,
            gmail_user=gmail_user,
            gmail_app_password=gmail_app_password,
            notify_email=notify_email,
            course_filters=course_filters,
            include_past_courses=include_past,
            attach_files=attach_files,
            max_attachment_bytes=int(max_att_mb * 1024 * 1024),
            max_total_attachments_bytes=int(max_total_mb * 1024 * 1024),
            state_file=state_file,
            gist_id=gist_id,
            gist_token=gist_token,
        )
