"""Immutable school exchange. Private notes and generated quizzes stay on the device."""

import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field


class Entry(BaseModel):
    id: uuid.UUID
    kind: Literal["lesson", "faq", "reply", "result", "activity", "doubt"]
    subject: Literal["science", "maths"]
    level: int = Field(ge=8, le=10)
    section: str = Field(min_length=1, max_length=12)
    title: str = Field(min_length=1, max_length=180)
    body: str = Field(min_length=1, max_length=100000)
    created: datetime
    parent: uuid.UUID | None = None


@contextmanager
def database(path):
    db = sqlite3.connect(Path(path), timeout=15)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def init(path):
    with database(path) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS devices(id TEXT PRIMARY KEY, user_id TEXT NOT NULL, digest TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS entries(seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL,
            device TEXT NOT NULL, author TEXT NOT NULL, recipient TEXT, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS attempts(id TEXT PRIMARY KEY, quiz TEXT NOT NULL, answers TEXT NOT NULL, result TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS library(id TEXT PRIMARY KEY, kind TEXT, title TEXT, body TEXT,
            created TEXT, status TEXT, payload TEXT);
        """)


def now():
    return datetime.now(timezone.utc).isoformat()


def identity(store, path, token):
    digest = hashlib.sha256(token.encode()).hexdigest()
    with database(path) as db:
        device = db.execute("SELECT * FROM devices WHERE digest=?", (digest,)).fetchone()
    user = device and store.get_user_by_id(device["user_id"])
    if not user or not user["is_active"] or user["role"] not in ("teacher", "student"):
        raise HTTPException(401, "Device enrollment is inactive")
    return device["id"], user, assigned_scopes(store, user)


def assigned_scopes(store, user):
    if user["role"] == "student":
        enrollment = store.get_student_enrollment(user["id"])
        scopes = {
            (enrollment["class_level"], enrollment["section"], s) for s in ("maths", "science")
        }
    else:
        with store._connection() as db:
            scopes = {
                tuple(r)
                for r in db.execute(
                    "SELECT class_level,section,subject FROM teacher_class_assignments WHERE teacher_id=?",
                    (user["id"],),
                )
            }
    return scopes


def accept(db, device, user, scopes, entry):
    if (entry.level, entry.section, entry.subject) not in scopes:
        raise HTTPException(403, "Outside assigned class or subject")
    teacher = user["role"] == "teacher"
    if teacher != (entry.kind in ("lesson", "faq", "reply")):
        raise HTTPException(403, "Role cannot submit this record")
    recipient = None
    if entry.kind == "reply":
        original = db.execute(
            "SELECT author,payload FROM entries WHERE id=?", (str(entry.parent),)
        ).fetchone()
        doubt = original and Entry.model_validate_json(original["payload"])
        if (
            not doubt
            or doubt.kind != "doubt"
            or (doubt.level, doubt.section, doubt.subject)
            != (entry.level, entry.section, entry.subject)
        ):
            raise HTTPException(422, "A reply needs a doubt in the same class")
        recipient = original["author"]
    payload = entry.model_dump_json()
    previous = db.execute(
        "SELECT device,payload FROM entries WHERE id=?", (str(entry.id),)
    ).fetchone()
    if previous:
        if tuple(previous) != (device, payload):
            raise HTTPException(409, "Record ID already has different content")
        return
    db.execute(
        "INSERT INTO entries(id,device,author,recipient,payload) VALUES(?,?,?,?,?)",
        (str(entry.id), device, user["id"], recipient, payload),
    )


def feed(db, user, scopes):
    items = []
    for row in db.execute("SELECT * FROM entries ORDER BY seq"):
        item = json.loads(row["payload"])
        if (item["level"], item["section"], item["subject"]) not in scopes:
            continue
        if (
            user["role"] == "student"
            and item["kind"] not in ("faq", "lesson")
            and user["id"] not in (row["author"], row["recipient"])
        ):
            continue
        items.append(dict(item, author=row["author"], device=row["device"]))
    return items


def school_materials(store, scopes):
    """Expose published text through the same assigned classes as the school portal."""
    materials = []
    with store._connection() as db:
        for level, section, subject in scopes:
            rows = db.execute(
                """
                SELECT l.id,l.title,l.notes_markdown,l.transcript,l.teacher_id,l.published_at,l.updated_at
                FROM lessons l JOIN users u ON u.id=l.teacher_id
                WHERE l.status='published' AND u.role='teacher' AND l.class_level=? AND l.section=? AND l.subject=?
            """,
                (level, section, subject),
            )
            for row in rows:
                materials.append(
                    dict(
                        id=str(uuid.uuid5(uuid.NAMESPACE_URL, "ila.school.lesson/" + row["id"])),
                        kind="lesson",
                        title=row["title"],
                        body=row["notes_markdown"] or row["transcript"],
                        created=row["updated_at"] or row["published_at"],
                        author=row["teacher_id"],
                        device="school",
                        level=level,
                        section=section,
                        subject=subject,
                    )
                )
            faqs = db.execute(
                """
                SELECT f.doubt_id,f.question,f.answer,f.published_at,d.teacher_id FROM doubt_faqs f
                JOIN student_doubts d ON d.id=f.doubt_id WHERE f.published=1
                AND d.class_level=? AND d.section=? AND d.subject=?
            """,
                (level, section, subject),
            )
            for row in faqs:
                materials.append(
                    dict(
                        id=str(uuid.uuid5(uuid.NAMESPACE_URL, "ila.school.faq/" + row["doubt_id"])),
                        kind="faq",
                        title=row["question"],
                        body=row["answer"],
                        created=row["published_at"],
                        author=row["teacher_id"],
                        device="school",
                        level=level,
                        section=section,
                        subject=subject,
                    )
                )
    return materials


def label_authors(store, records):
    names = {}
    for record in records:
        author = record["author"]
        if author not in names:
            profile = store.get_user_by_id(author)
            names[author] = profile["full_name"] if profile else author
        record["author_name"] = names[author]
    return records
