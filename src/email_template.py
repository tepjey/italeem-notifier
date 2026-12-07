"""Responsive HTML & plain-text email renderer for iTa'leEM activities."""

from __future__ import annotations

import html
import re
from typing import Iterable

from src.detector import ActivityItem, format_filesize, format_myt

KIND_STYLES: dict[str, dict[str, str]] = {
    "announcement": {"label": "Announcement", "accent": "#4F46E5", "pill_bg": "#EEF2FF", "pill_fg": "#3730A3"},
    "forum": {"label": "Forum Post", "accent": "#6366F1", "pill_bg": "#EEF2FF", "pill_fg": "#3730A3"},
    "assignment": {"label": "Assignment", "accent": "#E11D48", "pill_bg": "#FFF1F2", "pill_fg": "#9F1239"},
    "quiz": {"label": "Quiz", "accent": "#D97706", "pill_bg": "#FFFBEB", "pill_fg": "#92400E"},
    "resource": {"label": "Resource", "accent": "#0D9488", "pill_bg": "#F0FDFA", "pill_fg": "#115E59"},
    "groupselect": {"label": "Group Selection", "accent": "#7C3AED", "pill_bg": "#F5F3FF", "pill_fg": "#5B21B6"},
}


def strip_html(raw_html: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", raw_html, flags=re.I)
    text = re.sub(r"</p>", "\n\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def build_subject(item: ActivityItem) -> str:
    style = KIND_STYLES.get(item.kind, KIND_STYLES["resource"])
    label = style["label"]
    due = next((v for k, v in item.metadata if k in {"Due Date", "Closes"}), None)
    if due and item.kind in {"assignment", "quiz"}:
        return f"[{item.course_code}] {label}: {item.title} ({due})"
    return f"[{item.course_code}] {label}: {item.title}"


def render_activity_email(item: ActivityItem) -> tuple[str, str, str]:
    """Return (subject, html_body, plain_text_body) for an ActivityItem."""
    subject = build_subject(item)
    style = KIND_STYLES.get(item.kind, KIND_STYLES["resource"])

    # Meeting CTA banner
    meeting_html = ""
    meeting_text = ""
    if item.meeting_links:
        buttons = "".join(
            f'<a href="{html.escape(url)}" style="display:inline-block;margin:4px 8px 4px 0;'
            f'padding:10px 16px;background:#059669;color:#ffffff;text-decoration:none;'
            f'border-radius:8px;font-weight:600;font-size:14px;">Join {html.escape(label)} &rarr;</a>'
            for label, url in item.meeting_links
        )
        meeting_html = (
            '<div style="margin:16px 0;padding:14px 16px;background:#ECFDF5;border:1px solid #A7F3D0;'
            'border-radius:10px;">'
            '<div style="font-size:12px;font-weight:700;color:#065F46;text-transform:uppercase;'
            'letter-spacing:0.04em;margin-bottom:8px;">Quick Join Link Detected</div>'
            f"{buttons}</div>"
        )
        meeting_text = "\nQuick Join Links:\n" + "\n".join(
            f"  - {label}: {url}" for label, url in item.meeting_links
        )

    # Metadata rows
    meta_rows_html = ""
    if item.author:
        meta_rows_html += _meta_row("Posted by", html.escape(item.author))
    for k, v in item.metadata:
        meta_rows_html += _meta_row(html.escape(k), html.escape(v))

    meta_block_html = ""
    if meta_rows_html:
        meta_block_html = (
            '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
            'style="margin:16px 0;background:#F8FAFC;border:1px solid #E2E8F0;border-radius:10px;">'
            f"{meta_rows_html}</table>"
        )

    # Content body
    body_content = item.body_html.strip() if item.body_html else ""
    if not body_content:
        body_content = '<p style="color:#64748B;margin:0;"><em>No additional description provided.</em></p>'

    # Attachments block
    attachments_html = ""
    attachments_text = ""
    if item.attachments:
        att_rows = ""
        for att in item.attachments:
            size_str = format_filesize(att.filesize)
            size_badge = f' <span style="color:#64748B;font-size:12px;">({html.escape(size_str)})</span>' if size_str else ""
            att_rows += (
                '<li style="margin:6px 0;">'
                f'<a href="{html.escape(att.url)}" style="color:#2563EB;text-decoration:none;font-weight:500;">'
                f'{html.escape(att.filename)}</a>{size_badge}</li>'
            )
        attachments_html = (
            '<div style="margin:18px 0 4px;padding:12px 16px;background:#F8FAFC;border:1px solid #E2E8F0;'
            'border-radius:10px;">'
            '<div style="font-size:12px;font-weight:700;color:#475569;text-transform:uppercase;'
            'letter-spacing:0.04em;margin-bottom:6px;">Attachments</div>'
            f'<ul style="margin:0;padding-left:18px;font-size:14px;">{att_rows}</ul></div>'
        )
        attachments_text = "\nAttachments:\n" + "\n".join(
            f"  - {att.filename} ({format_filesize(att.filesize)}): {att.url}" for att in item.attachments
        )

    timestamp_line = format_myt(item.timestamp) if item.timestamp else ""

    html_body = f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1.0"></head>
<body style="margin:0;padding:0;background:#F1F5F9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#0F172A;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="padding:24px 12px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:620px;background:#FFFFFF;border-radius:14px;overflow:hidden;border:1px solid #E2E8F0;box-shadow:0 4px 14px rgba(15,23,42,0.06);">
          <tr>
            <td style="height:6px;background:{style['accent']};"></td>
          </tr>
          <tr>
            <td style="padding:24px 24px 20px;">
              <div style="margin-bottom:10px;">
                <span style="display:inline-block;padding:4px 10px;border-radius:999px;background:{style['pill_bg']};color:{style['pill_fg']};font-size:12px;font-weight:700;letter-spacing:0.02em;">{html.escape(style['label'])}</span>
                <span style="display:inline-block;margin-left:6px;font-size:12px;font-weight:600;color:#475569;">{html.escape(item.course_code)}</span>
              </div>
              <h1 style="margin:0 0 6px;font-size:20px;line-height:1.35;color:#0F172A;">{html.escape(item.title)}</h1>
              <div style="font-size:13px;color:#64748B;">{html.escape(item.course_name)}</div>
              {f'<div style="font-size:12px;color:#94A3B8;margin-top:4px;">{html.escape(timestamp_line)}</div>' if timestamp_line else ''}
              {meeting_html}
              {meta_block_html}
              <div style="margin:18px 0;font-size:15px;line-height:1.6;color:#1E293B;word-break:break-word;">
                {body_content}
              </div>
              {attachments_html}
              <div style="margin-top:24px;padding-top:18px;border-top:1px solid #E2E8F0;">
                <a href="{html.escape(item.url)}" style="display:inline-block;padding:10px 18px;background:{style['accent']};color:#FFFFFF;text-decoration:none;border-radius:8px;font-weight:600;font-size:14px;">Open in iTa&#39;leEM &rarr;</a>
              </div>
            </td>
          </tr>
          <tr>
            <td style="padding:12px 24px;background:#F8FAFC;border-top:1px solid #E2E8F0;font-size:11px;color:#94A3B8;">
              Sent immediately by your personal iTa&#39;leEM Real-Time Notifier (bypassing Moodle&#39;s 30-min forum queue).
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""

    meta_text = "\n".join(
        ([f"Posted by: {item.author}"] if item.author else [])
        + [f"{k}: {v}" for k, v in item.metadata]
    )
    plain_text = (
        f"[{style['label']}] {item.title}\n"
        f"Course: {item.course_name} ({item.course_code})\n"
        f"{meta_text}\n"
        f"{meeting_text}\n\n"
        f"{strip_html(body_content)}\n"
        f"{attachments_text}\n\n"
        f"Open in iTa'leEM: {item.url}\n"
    ).strip()

    return subject, html_body, plain_text


def render_seed_confirmation_email(user_name: str, courses: Iterable[dict]) -> tuple[str, str, str]:
    """Render the one-time confirmation email sent after initial state seeding."""
    course_list = list(courses)
    subject = f"[iTa'leEM Notifier] Connected — Monitoring {len(course_list)} course(s)"
    rows = "".join(
        f'<li style="margin:6px 0;"><strong>{html.escape(str(c.get("shortname", "")))}</strong> — '
        f'{html.escape(str(c.get("fullname", "")))}</li>'
        for c in course_list
    )
    html_body = f"""<!DOCTYPE html>
<html><body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#F1F5F9;padding:24px;">
  <div style="max-width:600px;margin:0 auto;background:#FFFFFF;border-radius:12px;padding:24px;border:1px solid #E2E8F0;">
    <h2 style="margin:0 0 10px;color:#0F172A;">iTa&#39;leEM Real-Time Notifier Connected</h2>
    <p style="color:#334155;font-size:15px;line-height:1.5;">
      Hi {html.escape(user_name)}, your notifier is now active! Existing activities have been marked as seen so your inbox won&#39;t be flooded.
      From now on, any new announcements, assignments, quizzes, resources, or group selections will be emailed to you immediately.
    </p>
    <h3 style="margin:18px 0 8px;font-size:14px;color:#475569;text-transform:uppercase;">Monitored Courses ({len(course_list)})</h3>
    <ul style="color:#1E293B;font-size:14px;padding-left:20px;">{rows}</ul>
  </div>
</body></html>"""
    plain_text = (
        f"Hi {user_name},\n\n"
        f"Your iTa'leEM Real-Time Notifier is now connected and monitoring {len(course_list)} course(s):\n"
        + "\n".join(f"- {c.get('shortname', '')}: {c.get('fullname', '')}" for c in course_list)
    )
    return subject, html_body, plain_text


def _meta_row(label: str, value: str) -> str:
    return (
        '<tr>'
        f'<td style="padding:8px 14px;font-size:13px;font-weight:600;color:#475569;width:130px;border-bottom:1px solid #E2E8F0;">{label}</td>'
        f'<td style="padding:8px 14px;font-size:13px;color:#0F172A;border-bottom:1px solid #E2E8F0;">{value}</td>'
        '</tr>'
    )
