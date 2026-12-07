"""Fetches, normalizes, and diffs iTa'leEM activities across all 5 activity types."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from src.moodle_client import MoodleClient
from src.state_store import NotifierState

MYT = timezone(timedelta(hours=8))

MEETING_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Google Meet", re.compile(r"https?://meet\.google\.com/[a-zA-Z0-9\-?=&_]+", re.I)),
    ("Zoom Meeting", re.compile(r"https?://(?:[a-z0-9\-]+\.)?zoom\.us/j/[a-zA-Z0-9?=&_\-]+", re.I)),
    ("Microsoft Teams", re.compile(r"https?://teams\.microsoft\.com/l/meetup-join/[^\s\"'<>]+", re.I)),
    ("Webex", re.compile(r"https?://[a-z0-9\-]+\.webex\.com/[^\s\"'<>]+", re.I)),
]


@dataclass(frozen=True)
class AttachmentItem:
    filename: str
    url: str
    download_url: str
    filesize: int | None = None


@dataclass
class ActivityItem:
    key: str
    signature: str
    kind: str  # announcement | forum | assignment | quiz | resource | groupselect
    course_id: int
    course_code: str
    course_name: str
    title: str
    url: str
    body_html: str = ""
    author: str | None = None
    timestamp: int | None = None
    metadata: list[tuple[str, str]] = field(default_factory=list)
    attachments: list[AttachmentItem] = field(default_factory=list)
    meeting_links: list[tuple[str, str]] = field(default_factory=list)


def format_myt(epoch: int | None) -> str:
    if not epoch or epoch <= 0:
        return "Not specified"
    dt = datetime.fromtimestamp(epoch, tz=MYT)
    return dt.strftime("%a, %d %b %Y, %I:%M %p MYT")


def format_duration(seconds: int | None) -> str:
    if not seconds or seconds <= 0:
        return "No limit"
    mins, secs = divmod(seconds, 60)
    hours, mins = divmod(mins, 60)
    parts: list[str] = []
    if hours:
        parts.append(f"{hours} hr{'s' if hours != 1 else ''}")
    if mins:
        parts.append(f"{mins} min{'s' if mins != 1 else ''}")
    if secs and not hours:
        parts.append(f"{secs} sec")
    return " ".join(parts) if parts else "No limit"


def format_filesize(num_bytes: int | None) -> str:
    if num_bytes is None or num_bytes < 0:
        return ""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.1f} MB"


def extract_meeting_links(text: str) -> list[tuple[str, str]]:
    if not text:
        return []
    unescaped = html.unescape(text)
    found: list[tuple[str, str]] = []
    seen_urls: set[str] = set()
    for label, pattern in MEETING_PATTERNS:
        for match in pattern.findall(unescaped):
            clean = match.rstrip(".,);]")
            if clean not in seen_urls:
                seen_urls.add(clean)
                found.append((label, clean))
    return found


def short_course_code(course: dict[str, Any]) -> str:
    short = html.unescape(str(course.get("shortname") or "").strip())
    if short:
        return short
    full = html.unescape(str(course.get("fullname") or "Course").strip())
    return full[:24]


def _course_fullname(course: dict[str, Any]) -> str:
    return html.unescape(str(course.get("fullname") or "").strip())


def _extract_attachments(raw_files: list[dict[str, Any]] | None) -> list[AttachmentItem]:
    items: list[AttachmentItem] = []
    for f in raw_files or []:
        raw_url = str(f.get("fileurl") or "").strip()
        if not raw_url:
            continue
        filename = str(f.get("filename") or "attachment").strip()
        size = f.get("filesize")
        items.append(
            AttachmentItem(
                filename=filename,
                url=MoodleClient.strip_token_from_url(raw_url),
                download_url=raw_url,
                filesize=int(size) if isinstance(size, (int, float)) else None,
            )
        )
    return items


def collect_activities(
    client: MoodleClient,
    courses: list[dict[str, Any]],
) -> list[ActivityItem]:
    """Fetch all supported activity types for the given courses."""
    if not courses:
        return []

    course_map = {int(c["id"]): c for c in courses}
    course_ids = list(course_map.keys())
    items: list[ActivityItem] = []

    # 1. Forums & Announcements
    forums = client.get_forums_by_courses(course_ids)
    for forum in forums:
        cid = int(forum.get("course", 0))
        course = course_map.get(cid)
        if not course:
            continue
        forum_id = int(forum["id"])
        forum_type = str(forum.get("type") or "").lower()
        forum_name = str(forum.get("name") or "Forum")
        kind = "announcement" if forum_type == "news" or "announcement" in forum_name.lower() else "forum"

        discussions = client.get_forum_discussions(forum_id, per_page=20)
        for disc in discussions:
            disc_id = int(disc.get("discussion") or disc.get("id") or 0)
            if not disc_id:
                continue
            body = str(disc.get("message") or "")
            subject = str(disc.get("name") or disc.get("subject") or forum_name)
            author = str(disc.get("userfullname") or "").strip() or None
            created = int(disc.get("created") or disc.get("timemodified") or 0) or None
            disc_url = f"{client.base_url}/mod/forum/discuss.php?d={disc_id}"
            attachments = _extract_attachments(disc.get("attachments"))

            meta = [("Forum", forum_name)]
            if created:
                meta.append(("Posted", format_myt(created)))

            items.append(
                ActivityItem(
                    key=f"forum_disc:{disc_id}",
                    signature=str(disc.get("created") or disc.get("timemodified") or disc_id),
                    kind=kind,
                    course_id=cid,
                    course_code=short_course_code(course),
                    course_name=_course_fullname(course),
                    title=subject,
                    url=disc_url,
                    body_html=body,
                    author=author,
                    timestamp=created,
                    metadata=meta,
                    attachments=attachments,
                    meeting_links=extract_meeting_links(body),
                )
            )

    # 2. Assignments
    assign_courses = client.get_assignments(course_ids)
    for ac in assign_courses:
        cid = int(ac.get("id", 0))
        course = course_map.get(cid)
        if not course:
            continue
        for assign in ac.get("assignments", []) or []:
            aid = int(assign.get("id") or 0)
            cmid = int(assign.get("cmid") or 0)
            if not aid:
                continue
            intro = str(assign.get("intro") or "")
            duedate = int(assign.get("duedate") or 0)
            cutoff = int(assign.get("cutoffdate") or 0)
            allow_from = int(assign.get("allowsubmissionsfromdate") or 0)
            timemod = int(assign.get("timemodified") or 0)

            meta: list[tuple[str, str]] = []
            if allow_from:
                meta.append(("Opens", format_myt(allow_from)))
            if duedate:
                meta.append(("Due Date", format_myt(duedate)))
            if cutoff:
                meta.append(("Cut-off Date", format_myt(cutoff)))

            attachments = _extract_attachments(assign.get("introattachments"))
            url = f"{client.base_url}/mod/assign/view.php?id={cmid}" if cmid else f"{client.base_url}/course/view.php?id={cid}"

            items.append(
                ActivityItem(
                    key=f"assign:{aid}",
                    signature=str(timemod or aid),
                    kind="assignment",
                    course_id=cid,
                    course_code=short_course_code(course),
                    course_name=_course_fullname(course),
                    title=str(assign.get("name") or "Assignment"),
                    url=url,
                    body_html=intro,
                    timestamp=timemod or None,
                    metadata=meta,
                    attachments=attachments,
                    meeting_links=extract_meeting_links(intro),
                )
            )

    # 3. Quizzes
    quizzes = client.get_quizzes_by_courses(course_ids)
    for quiz in quizzes:
        cid = int(quiz.get("course", 0))
        course = course_map.get(cid)
        if not course:
            continue
        qid = int(quiz.get("id") or 0)
        cmid = int(quiz.get("coursemodule") or 0)
        if not qid:
            continue
        intro = str(quiz.get("intro") or "")
        timeopen = int(quiz.get("timeopen") or 0)
        timeclose = int(quiz.get("timeclose") or 0)
        timelimit = int(quiz.get("timelimit") or 0)
        attempts = int(quiz.get("attempts") or 0)
        timemod = int(quiz.get("timemodified") or 0)

        meta = []
        if timeopen:
            meta.append(("Opens", format_myt(timeopen)))
        if timeclose:
            meta.append(("Closes", format_myt(timeclose)))
        if timelimit:
            meta.append(("Time Limit", format_duration(timelimit)))
        meta.append(("Attempts", str(attempts) if attempts > 0 else "Unlimited"))

        url = f"{client.base_url}/mod/quiz/view.php?id={cmid}" if cmid else f"{client.base_url}/course/view.php?id={cid}"

        items.append(
            ActivityItem(
                key=f"quiz:{qid}",
                signature=str(timemod or qid),
                kind="quiz",
                course_id=cid,
                course_code=short_course_code(course),
                course_name=str(course.get("fullname") or ""),
                title=str(quiz.get("name") or "Quiz"),
                url=url,
                body_html=intro,
                timestamp=timemod or None,
                metadata=meta,
                meeting_links=extract_meeting_links(intro),
            )
        )

    # 4. Resources (resource, folder, url, page) & 5. Group Self-Selections (groupselect)
    for cid, course in course_map.items():
        sections = client.get_course_contents(cid)
        for section in sections:
            section_name = str(section.get("name") or "General").strip()
            for mod in section.get("modules", []) or []:
                modname = str(mod.get("modname") or "").lower()
                if modname not in {"resource", "folder", "url", "page", "groupselect"}:
                    continue
                if not mod.get("uservisible", True):
                    continue

                cmid = int(mod.get("id") or 0)
                if not cmid:
                    continue

                kind = "groupselect" if modname == "groupselect" else "resource"
                title = str(mod.get("name") or modname.title())
                description = str(mod.get("description") or "")
                mod_url = str(mod.get("url") or f"{client.base_url}/course/view.php?id={cid}")

                contents = mod.get("contents") or []
                attachments: list[AttachmentItem] = []
                external_urls: list[str] = []
                latest_mod_time = 0

                for content in contents:
                    ctype = str(content.get("type") or "").lower()
                    tmod = int(content.get("timemodified") or 0)
                    if tmod > latest_mod_time:
                        latest_mod_time = tmod
                    if ctype == "file":
                        raw_furl = str(content.get("fileurl") or "").strip()
                        if raw_furl:
                            attachments.append(
                                AttachmentItem(
                                    filename=str(content.get("filename") or "file"),
                                    url=MoodleClient.strip_token_from_url(raw_furl),
                                    download_url=raw_furl,
                                    filesize=int(content["filesize"]) if content.get("filesize") is not None else None,
                                )
                            )
                    elif ctype == "url":
                        ext = str(content.get("fileurl") or "").strip()
                        if ext:
                            external_urls.append(ext)

                meta = [("Section", section_name), ("Type", modname.replace("groupselect", "Group Self-Selection").title())]
                if latest_mod_time:
                    meta.append(("Updated", format_myt(latest_mod_time)))
                if external_urls:
                    links_html = "".join(
                        f'<p style="margin:6px 0;"><a href="{html.escape(u)}">{html.escape(u)}</a></p>'
                        for u in external_urls
                    )
                    description = f"{description}{links_html}"

                items.append(
                    ActivityItem(
                        key=f"mod:{cmid}",
                        signature=str(latest_mod_time or cmid),
                        kind=kind,
                        course_id=cid,
                        course_code=short_course_code(course),
                        course_name=_course_fullname(course),
                        title=title,
                        url=mod_url,
                        body_html=description,
                        timestamp=latest_mod_time or None,
                        metadata=meta,
                        attachments=attachments,
                        meeting_links=extract_meeting_links(description + " " + " ".join(external_urls)),
                    )
                )

    return items


def find_new_activities(
    activities: list[ActivityItem],
    state: NotifierState,
) -> list[ActivityItem]:
    """Return activities whose key has not been seen yet, and mark all current items in state."""
    new_items: list[ActivityItem] = []
    for item in activities:
        if item.key not in state.seen:
            new_items.append(item)
            state.seen[item.key] = item.signature
    # Sort oldest-first so emails arrive in chronological order
    new_items.sort(key=lambda x: x.timestamp or 0)
    return new_items


def seed_state(activities: list[ActivityItem], state: NotifierState) -> None:
    """Mark all existing activities as seen without sending alerts."""
    for item in activities:
        state.seen[item.key] = item.signature
    state.initialized = True
