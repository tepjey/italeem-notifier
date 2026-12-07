"""Unit tests for activity collection, normalization, seeding, and diffing."""

from __future__ import annotations

from src.detector import (
    ActivityItem,
    collect_activities,
    extract_meeting_links,
    find_new_activities,
    seed_state,
)
from src.config import _normalize_moodle_token
from src.main import decode_mobile_token
from src.moodle_client import MoodleClient
from src.state_store import LocalJsonStateStore, NotifierState


class FakeMoodleClient:
    base_url = "https://italeem.iium.edu.my"

    def get_forums_by_courses(self, course_ids):
        return [{"id": 10, "course": 101, "type": "news", "name": "Announcements"}]

    def get_forum_discussions(self, forum_id, per_page=20):
        return [
            {
                "discussion": 555,
                "name": "Online Class 7th December 2026",
                "message": '<p>Link to Online class: <a href="https://meet.google.com/jdy-jqfh-gzd">meet</a></p>',
                "userfullname": "MAZNAH BT AHMAD PT010654",
                "created": 1796607960,
                "attachments": [
                    {
                        "filename": "notes.pdf",
                        "fileurl": "https://italeem.iium.edu.my/webservice/pluginfile.php/1/mod_forum/attachment/notes.pdf?token=SECRET",
                        "filesize": 12345,
                    }
                ],
            }
        ]

    def get_assignments(self, course_ids):
        return [
            {
                "id": 101,
                "assignments": [
                    {
                        "id": 22,
                        "cmid": 333,
                        "name": "Lab 3: Trees",
                        "intro": "<p>Submit PDF</p>",
                        "duedate": 1797263940,
                        "cutoffdate": 0,
                        "allowsubmissionsfromdate": 0,
                        "timemodified": 1796608000,
                        "introattachments": [],
                    }
                ],
            }
        ]

    def get_quizzes_by_courses(self, course_ids):
        return [
            {
                "id": 77,
                "course": 101,
                "coursemodule": 444,
                "name": "Quiz 2",
                "intro": "<p>Chapters 3-4</p>",
                "timeopen": 1796800000,
                "timeclose": 1796803600,
                "timelimit": 1800,
                "attempts": 1,
                "timemodified": 1796608100,
            }
        ]

    def get_course_contents(self, course_id):
        return [
            {
                "name": "Week 5",
                "modules": [
                    {
                        "id": 888,
                        "modname": "resource",
                        "name": "Lecture 5 Slides",
                        "uservisible": True,
                        "url": "https://italeem.iium.edu.my/mod/resource/view.php?id=888",
                        "contents": [
                            {
                                "type": "file",
                                "filename": "lecture5.pdf",
                                "fileurl": "https://italeem.iium.edu.my/webservice/pluginfile.php/2/mod_resource/lecture5.pdf?token=SECRET",
                                "filesize": 204800,
                                "timemodified": 1796608200,
                            }
                        ],
                    },
                    {
                        "id": 999,
                        "modname": "groupselect",
                        "name": "Project Group Selection",
                        "uservisible": True,
                        "description": "<p>Pick your group of 3.</p>",
                        "url": "https://italeem.iium.edu.my/mod/groupselect/view.php?id=999",
                        "contents": [],
                    },
                ],
            }
        ]


def test_extract_meeting_links():
    html_body = '<p>Join here: https://meet.google.com/jdy-jqfh-gzd and backup https://zoom.us/j/123456789.</p>'
    links = extract_meeting_links(html_body)
    assert links == [
        ("Google Meet", "https://meet.google.com/jdy-jqfh-gzd"),
        ("Zoom Meeting", "https://zoom.us/j/123456789"),
    ]


def test_collect_all_five_activity_types_and_strip_token():
    courses = [{"id": 101, "shortname": "BICS 2302", "fullname": "Data Structures and Algorithms"}]
    items = collect_activities(FakeMoodleClient(), courses)  # type: ignore[arg-type]

    kinds = {item.kind for item in items}
    assert kinds == {"announcement", "assignment", "quiz", "resource", "groupselect"}

    ann = next(i for i in items if i.kind == "announcement")
    assert ann.meeting_links == [("Google Meet", "https://meet.google.com/jdy-jqfh-gzd")]
    assert len(ann.attachments) == 1
    assert "token=" not in ann.attachments[0].url
    assert "token=SECRET" in ann.attachments[0].download_url


def test_seed_and_find_new_activities():
    state = NotifierState()
    item1 = ActivityItem(key="forum_disc:1", signature="100", kind="announcement", course_id=1, course_code="CS", course_name="CS", title="First", url="https://x", timestamp=100)
    item2 = ActivityItem(key="assign:2", signature="200", kind="assignment", course_id=1, course_code="CS", course_name="CS", title="Second", url="https://x", timestamp=200)

    seed_state([item1], state)
    assert state.initialized is True
    assert find_new_activities([item1], state) == []

    new_items = find_new_activities([item1, item2], state)
    assert [i.key for i in new_items] == ["assign:2"]
    assert find_new_activities([item1, item2], state) == []


def test_local_json_state_store_roundtrip(tmp_path):
    store = LocalJsonStateStore(tmp_path / "state.json")
    state = store.load()
    assert state.initialized is False

    state.initialized = True
    state.seen["quiz:77"] = "123"
    store.save(state)

    loaded = store.load()
    assert loaded.initialized is True
    assert loaded.seen == {"quiz:77": "123"}


def test_strip_token_preserves_other_query_params():
    cleaned = MoodleClient.strip_token_from_url(
        "https://italeem.iium.edu.my/webservice/pluginfile.php/1/file.pdf?forcedownload=1&token=abc123"
    )
    assert "token=" not in cleaned
    assert "forcedownload=1" in cleaned


def test_decode_mobile_token():
    # base64("sig123:::deadbeef1234567890abcdef12345678")
    import base64

    b64 = base64.b64encode(b"sig123:::deadbeef1234567890abcdef12345678").decode("ascii")
    assert decode_mobile_token(f"moodlemobile://token={b64}") == "deadbeef1234567890abcdef12345678"
    assert decode_mobile_token(b64) == "deadbeef1234567890abcdef12345678"
    assert _normalize_moodle_token(f"moodlemobile://token={b64}") == "deadbeef1234567890abcdef12345678"
    assert _normalize_moodle_token("deadbeef1234567890abcdef12345678") == "deadbeef1234567890abcdef12345678"

