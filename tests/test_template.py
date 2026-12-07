"""Unit tests for HTML and plain-text email rendering."""

from __future__ import annotations

from src.detector import ActivityItem, AttachmentItem
from src.email_template import render_activity_email, render_seed_confirmation_email


def test_render_announcement_with_meeting_and_attachment():
    item = ActivityItem(
        key="forum_disc:555",
        signature="1",
        kind="announcement",
        course_id=101,
        course_code="BICS 2302_03 SEM1",
        course_name="SEM1 BICS 2302 Section 03 Data Structures and Algorithms",
        title="Online Class 7th December 2026",
        url="https://italeem.iium.edu.my/mod/forum/discuss.php?d=555",
        body_html='<p>Link to Online class: https://meet.google.com/jdy-jqfh-gzd</p>',
        author="MAZNAH BT AHMAD PT010654",
        timestamp=1796607960,
        metadata=[("Forum", "Announcements")],
        attachments=[
            AttachmentItem(
                filename="slides.pdf",
                url="https://italeem.iium.edu.my/pluginfile.php/1/slides.pdf",
                download_url="https://italeem.iium.edu.my/pluginfile.php/1/slides.pdf?token=xyz",
                filesize=512000,
            )
        ],
        meeting_links=[("Google Meet", "https://meet.google.com/jdy-jqfh-gzd")],
    )

    subject, html_body, plain_text = render_activity_email(item)
    assert subject == "[BICS 2302_03 SEM1] Announcement: Online Class 7th December 2026"
    assert "Join Google Meet" in html_body
    assert "https://meet.google.com/jdy-jqfh-gzd" in html_body
    assert "MAZNAH BT AHMAD PT010654" in html_body
    assert "slides.pdf" in html_body
    assert "500.0 KB" in html_body
    assert "token=xyz" not in html_body
    assert "Open in iTa&#39;leEM" in html_body
    assert "Join Google Meet" not in plain_text  # plain text uses "Google Meet: <url>"
    assert "Google Meet: https://meet.google.com/jdy-jqfh-gzd" in plain_text


def test_render_assignment_subject_includes_due_date():
    item = ActivityItem(
        key="assign:22",
        signature="1",
        kind="assignment",
        course_id=101,
        course_code="BICS 2302",
        course_name="Data Structures",
        title="Lab 3",
        url="https://italeem.iium.edu.my/mod/assign/view.php?id=333",
        metadata=[("Due Date", "Mon, 14 Dec 2026, 11:59 PM MYT")],
    )
    subject, _, _ = render_activity_email(item)
    assert subject == "[BICS 2302] Assignment: Lab 3 (Mon, 14 Dec 2026, 11:59 PM MYT)"


def test_render_seed_confirmation_email():
    subject, html_body, plain_text = render_seed_confirmation_email(
        "Athif",
        [{"shortname": "BICS 2302", "fullname": "Data Structures"}],
    )
    assert "Monitoring 1 course(s)" in subject
    assert "BICS 2302" in html_body
    assert "Athif" in plain_text
