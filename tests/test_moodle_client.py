"""Unit tests for MoodleClient retry behavior and transient error handling."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import pytest
import requests

from src.config import Config
from src.main import cmd_poll
from src.moodle_client import MoodleAPIError, MoodleClient, MoodleConnectionError


def _fake_config() -> Config:
    return Config(
        italeem_base_url="https://italeemc.iium.edu.my",
        italeem_token="tok",
        gmail_user="user@gmail.com",
        gmail_app_password="app-password",
        notify_email="user@gmail.com",
        gist_id="",
        gist_token="",
        state_file="state.json",
        course_filters=(),
        include_past_courses=False,
        attach_files=True,
        max_attachment_bytes=5_000_000,
        max_total_attachments_bytes=15_000_000,
    )


def test_call_retries_on_connection_error_and_succeeds() -> None:
    client = MoodleClient("https://italeemc.iium.edu.my", "tok", max_retries=2, retry_backoff=0.0)
    ok_resp = SimpleNamespace(status_code=200, raise_for_status=lambda: None, json=lambda: {"userid": 42})

    calls = 0

    def fake_post(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls < 3:
            raise requests.exceptions.ConnectionError("Temporary failure in name resolution")
        return ok_resp

    with patch.object(client.session, "post", side_effect=fake_post), patch("src.moodle_client.time.sleep"):
        result = client.call("core_webservice_get_site_info")

    assert result == {"userid": 42}
    assert calls == 3


def test_call_raises_connection_error_after_exhausting_retries() -> None:
    client = MoodleClient("https://italeemc.iium.edu.my", "tok", max_retries=2, retry_backoff=0.0)

    with (
        patch.object(
            client.session,
            "post",
            side_effect=requests.exceptions.ConnectionError("Temporary failure in name resolution"),
        ) as mock_post,
        patch("src.moodle_client.time.sleep"),
    ):
        with pytest.raises(MoodleConnectionError):
            client.call("core_webservice_get_site_info")

    assert mock_post.call_count == 3


def test_call_does_not_retry_on_moodle_api_error() -> None:
    client = MoodleClient("https://italeemc.iium.edu.my", "tok", max_retries=2, retry_backoff=0.0)
    err_resp = SimpleNamespace(
        status_code=200,
        raise_for_status=lambda: None,
        json=lambda: {"exception": "moodle_exception", "errorcode": "invalidtoken", "message": "Invalid token"},
    )

    with patch.object(client.session, "post", return_value=err_resp) as mock_post:
        with pytest.raises(MoodleAPIError) as exc_info:
            client.call("core_webservice_get_site_info")

    assert not isinstance(exc_info.value, MoodleConnectionError)
    assert mock_post.call_count == 1


def test_cmd_poll_exits_zero_on_transient_connection_error(capsys) -> None:
    with patch("src.main.MoodleClient.get_site_info", side_effect=MoodleConnectionError("DNS failed")):
        code = cmd_poll(_fake_config())

    assert code == 0
    captured = capsys.readouterr()
    assert "Temporary network error contacting iTa'leEM" in captured.err
