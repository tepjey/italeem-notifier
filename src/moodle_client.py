"""Moodle Web Services REST API client for IIUM iTa'leEM."""

from __future__ import annotations

import time
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import requests


class MoodleAPIError(RuntimeError):
    """Raised when Moodle returns an API error or unexpected response."""


class MoodleConnectionError(MoodleAPIError):
    """Raised when Moodle cannot be reached after transient-error retries."""


_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class MoodleClient:
    """Thin wrapper around Moodle's REST webservice endpoint."""

    def __init__(
        self,
        base_url: str,
        token: str,
        timeout: int = 25,
        max_retries: int = 3,
        retry_backoff: float = 2.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_backoff = retry_backoff
        self.endpoint = f"{self.base_url}/webservice/rest/server.php"
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "iTaleemNotifier/1.0"})

    def call(self, wsfunction: str, params: dict[str, Any] | None = None) -> Any:
        """Invoke a Moodle Web Service function and return decoded JSON."""
        payload: dict[str, Any] = {
            "wstoken": self.token,
            "wsfunction": wsfunction,
            "moodlewsrestformat": "json",
        }
        if params:
            payload.update(self._flatten_params(params))

        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self.session.post(self.endpoint, data=payload, timeout=self.timeout)
                if response.status_code in _RETRYABLE_STATUS_CODES:
                    response.raise_for_status()
                response.raise_for_status()
                data = response.json()
                break
            except requests.exceptions.HTTPError as exc:
                status = exc.response.status_code if exc.response is not None else None
                if status not in _RETRYABLE_STATUS_CODES:
                    raise MoodleAPIError(f"{wsfunction} HTTP {status}: {exc}") from exc
                last_exc = exc
            except requests.exceptions.RequestException as exc:
                last_exc = exc

            if attempt < self.max_retries:
                time.sleep(self.retry_backoff * (2**attempt))
        else:
            raise MoodleConnectionError(f"{wsfunction} failed after {self.max_retries + 1} attempts: {last_exc}") from last_exc

        if isinstance(data, dict) and ("exception" in data or "errorcode" in data):
            code = data.get("errorcode", "unknown_error")
            msg = data.get("message", data.get("exception", "Moodle API error"))
            raise MoodleAPIError(f"{wsfunction} failed ({code}): {msg}")

        return data

    @staticmethod
    def _flatten_params(params: dict[str, Any], prefix: str = "") -> dict[str, Any]:
        """Flatten nested lists/dicts into Moodle's bracketed form-data notation."""
        flat: dict[str, Any] = {}
        for key, value in params.items():
            full_key = f"{prefix}[{key}]" if prefix else str(key)
            if isinstance(value, list):
                for idx, item in enumerate(value):
                    if isinstance(item, dict):
                        flat.update(MoodleClient._flatten_params(item, f"{full_key}[{idx}]"))
                    else:
                        flat[f"{full_key}[{idx}]"] = item
            elif isinstance(value, dict):
                flat.update(MoodleClient._flatten_params(value, full_key))
            else:
                flat[full_key] = value
        return flat

    def get_site_info(self) -> dict[str, Any]:
        return self.call("core_webservice_get_site_info")

    def get_user_courses(
        self,
        user_id: int,
        course_filters: tuple[str, ...] = (),
        include_past: bool = False,
    ) -> list[dict[str, Any]]:
        courses = self.call("core_enrol_get_users_courses", {"userid": user_id})
        if not isinstance(courses, list):
            return []

        now = int(time.time())
        result: list[dict[str, Any]] = []
        for course in courses:
            if not course.get("visible", 1):
                continue
            enddate = int(course.get("enddate") or 0)
            if not include_past and enddate > 0 and enddate < now:
                continue
            if course_filters:
                haystack = f"{course.get('shortname', '')} {course.get('fullname', '')}".lower()
                if not any(f in haystack for f in course_filters):
                    continue
            result.append(course)
        return result

    def get_forums_by_courses(self, course_ids: list[int]) -> list[dict[str, Any]]:
        if not course_ids:
            return []
        data = self.call("mod_forum_get_forums_by_courses", {"courseids": course_ids})
        return data if isinstance(data, list) else []

    def get_forum_discussions(self, forum_id: int, per_page: int = 20) -> list[dict[str, Any]]:
        data = self.call(
            "mod_forum_get_forum_discussions",
            {"forumid": forum_id, "page": 0, "perpage": per_page},
        )
        if isinstance(data, dict):
            return data.get("discussions", []) or []
        return []

    def get_assignments(self, course_ids: list[int]) -> list[dict[str, Any]]:
        if not course_ids:
            return []
        data = self.call("mod_assign_get_assignments", {"courseids": course_ids})
        if isinstance(data, dict):
            return data.get("courses", []) or []
        return []

    def get_quizzes_by_courses(self, course_ids: list[int]) -> list[dict[str, Any]]:
        if not course_ids:
            return []
        data = self.call("mod_quiz_get_quizzes_by_courses", {"courseids": course_ids})
        if isinstance(data, dict):
            return data.get("quizzes", []) or []
        return []

    def get_course_contents(self, course_id: int) -> list[dict[str, Any]]:
        data = self.call("core_course_get_contents", {"courseid": course_id})
        return data if isinstance(data, list) else []

    def build_authenticated_file_url(self, file_url: str) -> str:
        """Append wstoken to Moodle pluginfile URLs for authenticated download."""
        if not file_url or self.base_url not in file_url:
            return file_url
        parsed = urlparse(file_url)
        query = dict(parse_qsl(parsed.query))
        if "token" not in query:
            query["token"] = self.token
        return urlunparse(parsed._replace(query=urlencode(query)))

    @staticmethod
    def strip_token_from_url(file_url: str) -> str:
        """Remove token query parameter so links shown in emails never leak wstoken."""
        if not file_url:
            return file_url
        parsed = urlparse(file_url)
        query = [(k, v) for k, v in parse_qsl(parsed.query) if k != "token"]
        return urlunparse(parsed._replace(query=urlencode(query)))

    def download_file(self, file_url: str, max_bytes: int) -> bytes | None:
        """Download a Moodle file if it is within max_bytes; returns None otherwise."""
        auth_url = self.build_authenticated_file_url(file_url)
        with self.session.get(auth_url, stream=True, timeout=self.timeout) as resp:
            resp.raise_for_status()
            content_length = resp.headers.get("Content-Length")
            if content_length and content_length.isdigit() and int(content_length) > max_bytes:
                return None
            chunks: list[bytes] = []
            total = 0
            for chunk in resp.iter_content(chunk_size=65536):
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    return None
                chunks.append(chunk)
            return b"".join(chunks)
