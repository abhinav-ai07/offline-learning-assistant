"""Authenticated distributed workspace routes, alongside the original portals."""

import asyncio
import json
import os
import tempfile
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from fastapi import Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ila import classroom
from ila.curriculum import get_course
from ila.exchange import (
    Entry,
    accept,
    assigned_scopes,
    database,
    feed,
    identity,
    label_authors,
    now,
    school_materials,
)


class Material(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    body: str = Field(min_length=1, max_length=100000)
    subject: Literal["science", "maths"] = "science"
    chapter: int = Field(default=1, ge=1)
    format: Literal["mcq", "short"] = "mcq"
    parent: UUID | None = None
    previous: str | None = None
    level: int | None = Field(default=None, ge=8, le=10)
    section: str | None = Field(default=None, max_length=12)


class Question(BaseModel):
    question: str = Field(min_length=1)
    choices: list[str] = Field(min_length=4, max_length=4)
    answer: int = Field(ge=0, le=3)


class Practice(BaseModel):
    questions: list[Question] = Field(min_length=1, max_length=10)


class ShortQuestion(BaseModel):
    question: str = Field(min_length=1)
    answer: str = Field(min_length=1)


class ShortPractice(BaseModel):
    questions: list[ShortQuestion] = Field(min_length=1, max_length=10)


def register(app, store, settings, current_user, image_uploads, transcribe, stream_upload):
    home = os.environ.get("ILA_DEVICE_HOME")
    path = settings.data_dir / "exchange.sqlite3"
    if not home:

        def school_identity(req: Request):
            prefix, _, token = req.headers.get("authorization", "").partition(" ")
            if prefix.lower() != "bearer" or not path.is_file() or req.url.scheme != "https":
                raise HTTPException(401, "HTTPS device authentication required")
            return identity(store(), path, token)

        @app.post("/api/school/exchange")
        def submit(entry: Entry, who=Depends(school_identity)):
            with database(path) as db:
                db.execute("BEGIN IMMEDIATE")
                accept(db, *who, entry)
            return {"accepted": str(entry.id)}

        @app.get("/api/school/exchange")
        def fetch(lessons: bool = True, who=Depends(school_identity)):
            with database(path) as db:
                items = feed(db, who[1], who[2])
            school = store()
            items.extend(school_materials(school, who[2]))
            visible = [item for item in items if lessons or item["kind"] != "lesson"]
            return label_authors(school, visible) if who[1]["role"] == "teacher" else visible

        @app.get("/api/teacher/device-records")
        def reports(user=Depends(current_user)):
            if user["role"] != "teacher":
                raise HTTPException(403, "Teacher access required")
            if not path.is_file():
                return []
            school = store()
            with database(path) as db:
                records = feed(db, user, assigned_scopes(school, user))
            return label_authors(school, records)

        return

    config = json.loads((Path(home) / "device.json").read_text(encoding="utf8"))

    def owner(user=Depends(current_user)):
        if user["id"] != config["local_user"]:
            raise HTTPException(403, "Use this device's enrolled account")
        return user

    def save(db, kind, material, user, private=False):
        key, timestamp = str(uuid4()), now()
        payload = None
        if not private:
            payload = Entry(
                id=key,
                created=timestamp,
                kind=kind,
                title=material.title,
                body=material.body,
                subject=material.subject,
                level=material.level or user["class_level"],
                section=material.section or user["section"],
                parent=material.parent,
            ).model_dump_json()
        db.execute(
            "INSERT INTO library VALUES(?,?,?,?,?,?,?)",
            (
                key,
                kind,
                material.title,
                material.body,
                timestamp,
                "private" if private else "pending",
                payload,
            ),
        )
        return key

    def activity(db, user, description, subject):
        if user["role"] == "student":
            save(
                db,
                "activity",
                Material(title="Learning activity", body=description, subject=subject),
                user,
            )

    @app.get("/device")
    def workspace():
        return FileResponse(Path(__file__).with_name("device.html"))

    @app.get("/api/device/library")
    def library(user=Depends(owner)):
        with database(path) as db:
            rows = [dict(r) for r in db.execute("SELECT * FROM library ORDER BY created DESC")]
        for row in rows:
            if row["kind"] == "quiz":
                questions = json.loads(row["body"])["questions"]
                row["body"] = json.dumps(
                    [
                        {"question": q["question"], "choices": q.get("choices", [])}
                        for q in questions
                    ]
                )
            row["meta"] = json.loads(row.pop("payload") or "{}")
        return {
            "role": user["role"],
            "level": user["class_level"],
            "section": user["section"],
            "items": rows,
        }

    @app.post("/api/device/save/{kind}")
    def write(
        kind: Literal["note", "lesson", "faq", "doubt", "reply"],
        material: Material,
        user=Depends(owner),
    ):
        if (
            kind in ("lesson", "faq", "reply")
            and user["role"] != "teacher"
            or kind == "doubt"
            and user["role"] != "student"
        ):
            raise HTTPException(403, "Role cannot submit this material")
        with database(path) as db:
            if kind == "note" and material.parent:
                changed = db.execute(
                    "UPDATE library SET title=?,body=?,created=? WHERE id=? AND kind='note' AND created=?",
                    (material.title, material.body, now(), str(material.parent), material.previous),
                ).rowcount
                if not changed:
                    raise HTTPException(409, "Note changed. Reload and compare your draft.")
                return {"id": material.parent}
            return {"id": save(db, kind, material, user, kind == "note")}

    @app.post("/api/device/notes")
    async def notes(
        audio: UploadFile | None = File(None),
        images: list[UploadFile] | None = File(None),
        title: str = Form("Study notes", min_length=1, max_length=180),
        subject: Literal["science", "maths"] = Form("science"),
        user=Depends(owner),
    ):
        pictures = await image_uploads(images)
        if not audio and not pictures:
            raise HTTPException(422, "Select audio or photographs")
        lines = []
        if audio:
            with tempfile.TemporaryDirectory(dir=settings.data_dir) as folder:
                target = Path(folder) / "recording"
                await stream_upload(audio, target)
                lines, _, _ = await asyncio.to_thread(transcribe, settings, target)
        result = await asyncio.to_thread(
            classroom.classroom_notes,
            settings.llm,
            lines,
            title,
            pictures,
            retain_observations=True,
        )
        material = Material(title=title, body=result.to_markdown(), subject=subject)
        with database(path) as db:
            key = save(db, "note", material, user, True)
            activity(db, user, "Generated study notes", material.subject)
        return {"id": key, "body": material.body}

    @app.post("/api/device/ai/{mode}")
    def generate(mode: Literal["ask", "quiz"], material: Material, user=Depends(owner)):
        course = get_course(user["class_level"], material.subject)
        chapter = course and course.chapter(material.chapter)
        if not chapter:
            raise HTTPException(422, "Choose a chapter in this course")
        with database(path) as db:
            sources = [
                r[0][:1800]
                for r in db.execute(
                    "SELECT body FROM library WHERE kind IN ('note','lesson','faq') ORDER BY created DESC LIMIT 3"
                )
            ]
        context = (
            f"Class {course.class_level}, {material.subject}, chapter {material.chapter}: {chapter.title}. "
            + material.body[:5000]
            + "\n"
            + "\n".join(sources)
        )
        with classroom.local_model(settings.llm.model_dir, False) as complete:
            if mode == "ask":
                answer = complete(
                    "Answer the student's question using relevant local materials. Question: "
                    + material.title
                    + "\n"
                    + context,
                    550,
                )
                with database(path) as db:
                    activity(db, user, "Asked a study question", material.subject)
                return {"body": answer}
            schema = ShortPractice if material.format == "short" else Practice
            instruction = (
                "Create three distinct short-answer practice questions for this chapter. Each expected answer must be a single word or number."
                if material.format == "short"
                else "Create three distinct multiple-choice practice questions for this chapter. Use four choices and a zero-based answer index."
            )
            raw = complete(
                instruction + "\n" + context,
                1600,
                schema.model_json_schema(),
            )
        quiz = schema.model_validate_json(raw)
        material.body = quiz.model_dump_json()
        with database(path) as db:
            key = save(db, "quiz", material, user, True)
            db.execute(
                "UPDATE library SET payload=? WHERE id=?",
                (
                    json.dumps(
                        {
                            "subject": material.subject,
                            "chapter": material.chapter,
                            "format": material.format,
                        }
                    ),
                    key,
                ),
            )
        return {"id": key}

    @app.post("/api/device/quiz/{key}/attempt")
    def attempt(
        key: UUID, answers: list[int | str], attempt_id: UUID | None = None, user=Depends(owner)
    ):
        with database(path) as db:
            db.execute("BEGIN IMMEDIATE")
            receipt = str(attempt_id or uuid4())
            encoded = json.dumps(answers)
            previous = db.execute("SELECT * FROM attempts WHERE id=?", (receipt,)).fetchone()
            if previous:
                if previous["quiz"] != str(key) or previous["answers"] != encoded:
                    raise HTTPException(409, "Attempt already submitted with different answers")
                return {"body": previous["result"]}
            row = db.execute(
                "SELECT * FROM library WHERE kind='quiz' AND id=?", (str(key),)
            ).fetchone()
            if not row:
                raise HTTPException(404, "Quiz missing")
            meta = json.loads(row["payload"])
            short = meta.get("format") == "short"
            schema = ShortPractice if short else Practice
            questions = schema.model_validate_json(row["body"]).questions
            if len(answers) != len(questions) or any(
                (not isinstance(a, str) or not a.strip())
                if short
                else (not isinstance(a, int) or a not in range(4))
                for a in answers
            ):
                raise HTTPException(422, "Answer each question")

            def normalize(value):
                return " ".join(str(value).casefold().split()).strip(".,!?")

            score = sum(normalize(a) == normalize(q.answer) for a, q in zip(answers, questions))
            material = Material(
                title=f"Chapter {meta['chapter']} quiz",
                body=f"{score}/{len(questions)} correct",
                subject=meta["subject"],
            )
            db.execute(
                "INSERT INTO attempts VALUES(?,?,?,?)", (receipt, str(key), encoded, material.body)
            )
            save(db, "result", material, user, user["role"] != "student")
            if user["role"] == "student":
                save(
                    db,
                    "activity",
                    Material(
                        title=material.title, body="Completed practice", subject=material.subject
                    ),
                    user,
                )
            return {"body": material.body}
