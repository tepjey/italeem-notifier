"""CLI entrypoint for the iTa'leEM Real-Time Activity Notifier."""

from __future__ import annotations

import argparse
import base64
import sys
import time

from src.config import Config
from src.detector import ActivityItem, collect_activities, find_new_activities, seed_state
from src.email_template import render_activity_email, render_seed_confirmation_email
from src.mailer import EmailAttachment, GmailMailer
from src.moodle_client import MoodleAPIError, MoodleClient, MoodleConnectionError
from src.state_store import create_state_store


def _download_small_attachments(
    client: MoodleClient,
    item: ActivityItem,
    config: Config,
) -> list[EmailAttachment]:
    if not config.attach_files or not item.attachments:
        return []

    downloaded: list[EmailAttachment] = []
    total_bytes = 0
    for att in item.attachments:
        if att.filesize is not None and att.filesize > config.max_attachment_bytes:
            continue
        if total_bytes >= config.max_total_attachments_bytes:
            break
        remaining = min(config.max_attachment_bytes, config.max_total_attachments_bytes - total_bytes)
        try:
            data = client.download_file(att.download_url, max_bytes=remaining)
        except Exception as exc:
            print(f"[warn] Could not download attachment '{att.filename}': {exc}", file=sys.stderr)
            continue
        if data is not None:
            downloaded.append(EmailAttachment(filename=att.filename, content=data))
            total_bytes += len(data)
    return downloaded


def cmd_check_token(config: Config) -> int:
    client = MoodleClient(config.italeem_base_url, config.italeem_token)
    info = client.get_site_info()
    user_id = int(info["userid"])
    print(f"Connected to: {info.get('sitename')} ({config.italeem_base_url})")
    print(f"Logged in as: {info.get('fullname')} (userid={user_id})")

    courses = client.get_user_courses(
        user_id=user_id,
        course_filters=config.course_filters,
        include_past=config.include_past_courses,
    )
    print(f"\nMonitored courses ({len(courses)}):")
    for c in courses:
        print(f"  - [{c.get('id')}] {c.get('shortname')} | {c.get('fullname')}")
    return 0


def cmd_test_email(config: Config) -> int:
    sample = ActivityItem(
        key="sample:1",
        signature="1",
        kind="announcement",
        course_id=1,
        course_code="BICS 2302_03 SEM1",
        course_name="SEM1 BICS 2302 Section 03 Data Structures and Algorithms",
        title="Online Class 7th December 2026",
        url=f"{config.italeem_base_url}",
        body_html='<p>Link to Online class: <a href="https://meet.google.com/jdy-jqfh-gzd">https://meet.google.com/jdy-jqfh-gzd</a></p>',
        author="MAZNAH BT AHMAD PT010654",
        timestamp=int(time.time()),
        metadata=[("Forum", "Announcements"), ("Posted", "Mon, 07 Dec 2026, 09:46 AM MYT")],
        meeting_links=[("Google Meet", "https://meet.google.com/jdy-jqfh-gzd")],
    )
    subject, html_body, plain_text = render_activity_email(sample)
    mailer = GmailMailer(config.gmail_user, config.gmail_app_password)
    mailer.send(config.notify_email, f"[TEST] {subject}", html_body, plain_text)
    print(f"Test email sent to {config.notify_email}.")
    return 0


def cmd_test_match(config: Config, query: str) -> int:
    client = MoodleClient(config.italeem_base_url, config.italeem_token)
    info = client.get_site_info()
    courses = client.get_user_courses(
        user_id=int(info["userid"]),
        course_filters=config.course_filters,
        include_past=config.include_past_courses,
    )
    activities = collect_activities(client, courses)
    needle = query.strip().lower()
    match = next(
        (a for a in activities if needle in a.key.lower() or needle in a.title.lower()),
        None,
    )
    if not match:
        print(f"No activity matching {query!r} found across {len(courses)} course(s).", file=sys.stderr)
        return 1

    subj, html_body, plain_text = render_activity_email(match)
    attachments = _download_small_attachments(client, match, config)
    mailer = GmailMailer(config.gmail_user, config.gmail_app_password)
    mailer.send(config.notify_email, f"[TEST] {subj}", html_body, plain_text, attachments=attachments)
    print(f"Sent live test email: [TEST] {subj} (attachments={len(attachments)})")
    return 0


def cmd_poll(config: Config, force_seed: bool = False) -> int:
    client = MoodleClient(config.italeem_base_url, config.italeem_token)
    try:
        info = client.get_site_info()
        user_id = int(info["userid"])
        user_name = str(info.get("fullname") or "Student")

        courses = client.get_user_courses(
            user_id=user_id,
            course_filters=config.course_filters,
            include_past=config.include_past_courses,
        )
        print(f"Polling {len(courses)} course(s) for {user_name}...")

        activities = collect_activities(client, courses)
    except MoodleConnectionError as exc:
        print(
            f"[warn] Temporary network error contacting iTa'leEM: {exc}. Skipping this poll; will retry on next run.",
            file=sys.stderr,
        )
        return 0
    store = create_state_store(config.state_file, config.gist_id, config.gist_token)
    state = store.load()

    if force_seed or not state.initialized:
        seed_state(activities, state)
        store.save(state)
        print(f"Seeded {len(activities)} existing activities as seen.")
        if not force_seed:
            mailer = GmailMailer(config.gmail_user, config.gmail_app_password)
            subj, html_body, plain_text = render_seed_confirmation_email(user_name, courses)
            mailer.send(config.notify_email, subj, html_body, plain_text)
            print(f"Sent initial connection confirmation email to {config.notify_email}.")
        return 0

    new_items = find_new_activities(activities, state)
    if not new_items:
        print("No new activities found.")
        store.save(state)
        return 0

    print(f"Found {len(new_items)} new activity(ies). Sending emails...")
    mailer = GmailMailer(config.gmail_user, config.gmail_app_password)
    for item in new_items:
        subj, html_body, plain_text = render_activity_email(item)
        attachments = _download_small_attachments(client, item, config)
        mailer.send(config.notify_email, subj, html_body, plain_text, attachments=attachments)
        print(f"  -> Sent: {subj} (attachments={len(attachments)})")

    store.save(state)
    return 0


def decode_mobile_token(raw: str) -> str:
    """Extract Moodle wstoken from a moodlemobile://token=... URL or base64 payload."""
    value = raw.strip()
    if "token=" in value:
        value = value.split("token=", 1)[1].split("&", 1)[0]
    padding = "=" * (-len(value) % 4)
    decoded = base64.b64decode(value + padding).decode("utf-8", errors="strict")
    parts = decoded.split(":::")
    if len(parts) < 2 or not parts[1].strip():
        raise ValueError("Decoded payload does not contain a valid 'signature:::token' pair.")
    return parts[1].strip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="iTa'leEM Real-Time Activity Notifier")
    parser.add_argument("--check-token", action="store_true", help="Verify Moodle token and list monitored courses")
    parser.add_argument("--test-email", action="store_true", help="Send a sample notification email to verify Gmail UI")
    parser.add_argument("--test-match", metavar="QUERY", help="Fetch a live activity matching QUERY/key and send a test email")
    parser.add_argument("--seed", action="store_true", help="Mark all current activities as seen without emailing")
    parser.add_argument("--decode-token", metavar="URL_OR_B64", help="Decode a moodlemobile://token=... URL into ITALEEM_TOKEN")
    args = parser.parse_args(argv)

    try:
        if args.decode_token:
            print(decode_mobile_token(args.decode_token))
            return 0
        if args.check_token:
            config = Config.from_env(require_moodle=True, require_email=False)
            return cmd_check_token(config)
        if args.test_email:
            config = Config.from_env(require_moodle=False, require_email=True)
            return cmd_test_email(config)
        if args.test_match:
            config = Config.from_env(require_moodle=True, require_email=True)
            return cmd_test_match(config, args.test_match)

        config = Config.from_env(require_moodle=True, require_email=True)
        return cmd_poll(config, force_seed=args.seed)
    except (ValueError, MoodleAPIError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
