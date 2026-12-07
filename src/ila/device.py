"""Windows device enrollment, launcher and durable synchronization worker."""

import argparse
import getpass
import hashlib
import json
import logging
import os
import secrets
import ssl
import sys
import threading
import uuid
from pathlib import Path
from urllib import request
from urllib.parse import urlsplit

from ila.auth import hash_password
from ila.exchange import Entry, database, init
from ila.storage import Storage


def issue(args):
    if not args.school.is_file():
        raise ValueError("Provide an existing school database")
    with database(args.school) as db:
        user = db.execute(
            "SELECT * FROM users WHERE role=? AND lower(student_identifier)=lower(?)",
            (args.role, args.identifier),
        ).fetchone()
    if not user or not user["is_active"]:
        raise ValueError("Provision this active account in the school portal first")
    url = urlsplit(args.url)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username
        or url.password
        or url.query
        or url.fragment
    ):
        raise ValueError("Provide the school's HTTPS origin")
    path = args.school.with_name("exchange.sqlite3")
    init(path)
    token, device = secrets.token_urlsafe(40), str(uuid.uuid4())
    profile = {
        k: user[k] for k in ("full_name", "class_level", "section", "student_identifier", "role")
    }
    with args.output.open("x", encoding="utf8") as out, database(path) as db:
        db.execute(
            "INSERT INTO devices VALUES(?,?,?)",
            (device, user["id"], hashlib.sha256(token.encode()).hexdigest()),
        )
        json.dump(
            dict(profile=profile, device=device, token=token, url=args.url.rstrip("/")),
            out,
            indent=2,
        )


def revoke(args):
    path = args.school.with_name("exchange.sqlite3")
    if not path.is_file():
        raise ValueError("School device registry missing")
    with database(path) as db:
        if not db.execute("DELETE FROM devices WHERE id=?", (str(args.device),)).rowcount:
            raise ValueError("Device enrollment not found")


def install(args):
    config = json.loads(args.enrollment.read_text(encoding="utf8"))
    password = (
        sys.stdin.buffer.readline(256).decode("utf8").rstrip("\r\n")
        if getattr(args, "password_stdin", False)
        else getpass.getpass("New local portal password (8+ characters): ")
    )
    if len(password) < 8 or len(password.encode("utf8")) > 72:
        raise ValueError("Choose at least eight characters and at most 72 UTF-8 bytes")
    home = args.home.resolve()
    models = args.models.resolve()
    if not (models / "llm/Qwen3.5-2B-Q4_K_M.gguf").is_file():
        raise ValueError("Provide the verified model directory")
    home.mkdir(parents=True, exist_ok=False)
    store = Storage(home / "data/ila.sqlite3")
    profile = config["profile"]
    user = store.create_user(**profile, password_hash=hash_password(password))
    config.update(local_user=user["id"], models=str(models), receive_lessons=True)
    init(home / "data/exchange.sqlite3")
    (home / "device.json").write_text(json.dumps(config, indent=2), encoding="utf8")


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def collect_portal_records(path, config):
    """Mirror only explicitly published lessons and non-private progress summaries."""
    who = config["local_user"]
    profile = config["profile"]
    with database(path.with_name("ila.sqlite3")) as source, database(path) as queue:
        if profile["role"] == "teacher":
            rows = source.execute(
                """
                SELECT id, 'lesson' AS kind, class_level, section, subject, title,
                    coalesce(nullif(notes_markdown,''),nullif(transcript,''),title) AS body,
                    updated_at AS created FROM lessons
                WHERE teacher_id=? AND status='published'
            """,
                (who,),
            )
        else:
            rows = source.execute(
                """
                SELECT q.id, 'result' AS kind, q.class_level, e.section, q.subject,
                    'Practice quiz' AS title,
                    CAST((SELECT count(*) FROM quiz_attempts a WHERE a.quiz_id=q.id AND a.correct=1) AS TEXT)
                    || '/' || (SELECT count(*) FROM quiz_attempts a WHERE a.quiz_id=q.id) || ' correct' AS body,
                    q.updated_at AS created FROM quiz_sessions q JOIN student_enrollments e ON e.student_id=?
                WHERE q.student_id IN (?,?) AND q.completed=1
                UNION ALL
                SELECT CAST(a.id AS TEXT),'activity',l.class_level,l.section,l.subject,'Lesson activity',
                    a.event_type,a.created_at FROM lesson_activity a JOIN lessons l ON l.id=a.lesson_id
                    WHERE a.student_id=? AND l.status='published'
            """,
                (who, who, profile["student_identifier"], who),
            )
        for row in rows:
            if row["class_level"] not in (8, 9, 10) or row["subject"] not in ("science", "maths"):
                continue
            key = str(
                uuid.uuid5(
                    uuid.UUID(config["device"]),
                    f"{row['kind']}/{row['id']}/{row['created']}/{row['body']}",
                )
            )
            event = Entry(
                id=key,
                kind=row["kind"],
                level=row["class_level"],
                section=row["section"],
                subject=row["subject"],
                title=row["title"][:180],
                body=row["body"][:100000],
                created=row["created"],
            )
            queue.execute(
                "INSERT OR IGNORE INTO library VALUES(?,?,?,?,?,?,?)",
                (
                    key,
                    event.kind,
                    event.title,
                    event.body,
                    row["created"],
                    "pending",
                    event.model_dump_json(),
                ),
            )


def sync(path, config):
    url = config["url"]
    if urlsplit(url).scheme != "https":
        raise ValueError("School synchronization requires HTTPS")
    client = request.build_opener(
        NoRedirect(),
        request.ProxyHandler({}),
        request.HTTPSHandler(context=ssl.create_default_context(cafile=config.get("ca"))),
    )
    with database(path) as db:
        pending = list(
            db.execute(
                "SELECT id,payload FROM library WHERE status='pending' ORDER BY rowid LIMIT 100"
            )
        )

    def exchange(method, data=None):
        req = request.Request(
            url
            + "/api/school/exchange"
            + (
                "?lessons=false"
                if method == "GET" and not config.get("receive_lessons", True)
                else ""
            ),
            data=data,
            method=method,
            headers={
                "Authorization": "Bearer " + config["token"],
                "Content-Type": "application/json",
            },
        )
        with client.open(req, timeout=15) as response:
            return json.load(response)

    for row in pending:
        try:
            exchange("POST", row["payload"].encode())
        except request.HTTPError as exc:
            if exc.code not in (403, 409, 422):
                raise
            with database(path) as db:
                db.execute(
                    "UPDATE library SET status=? WHERE id=?", (f"rejected ({exc.code})", row["id"])
                )
            continue
        with database(path) as db:
            db.execute("UPDATE library SET status='synchronized' WHERE id=?", (row["id"],))
    items = exchange("GET")
    with database(path) as db:
        db.execute("DELETE FROM library WHERE status='school'")
        for item in items:
            db.execute(
                "INSERT OR IGNORE INTO library VALUES(?,?,?,?,?,?,?)",
                (
                    item["id"],
                    item["kind"],
                    item["title"],
                    item["body"],
                    item["created"],
                    "school",
                    json.dumps(item),
                ),
            )


def run(args):
    import uvicorn

    home = args.home.resolve()
    config = json.loads((home / "device.json").read_text(encoding="utf8"))
    if not (home / "data/ila.sqlite3").is_file():
        raise ValueError("Local database missing")
    init(home / "data/exchange.sqlite3")
    os.environ.update(
        ILA_HOME=str(home),
        ILA_DATA_DIR=str(home / "data"),
        ILA_DEVICE_HOME=str(home),
        ILA_ASR__MODEL_DIR=config["models"],
        ILA_ASR__LOCAL_FILES_ONLY="true",
        HF_HUB_OFFLINE="1",
        ILA_LLM__MODEL_DIR=str(Path(config["models"]) / "llm"),
    )
    stop = threading.Event()

    def worker():
        while not stop.is_set():
            try:
                collect_portal_records(home / "data/exchange.sqlite3", config)
                sync(home / "data/exchange.sqlite3", config)
            except Exception as exc:
                logging.warning("School synchronization deferred: %s", exc)
            stop.wait(max(1, int(config.get("sync_interval", 15))))

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    try:
        uvicorn.run("ila.server:app", host="127.0.0.1", port=args.port)
    finally:
        stop.set()


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(required=True)
    cmd = commands.add_parser("issue")
    cmd.add_argument("school", type=Path)
    cmd.add_argument("role", choices=["student", "teacher"])
    cmd.add_argument("identifier")
    cmd.add_argument("url")
    cmd.add_argument("output", type=Path)
    cmd.set_defaults(action=issue)
    cmd = commands.add_parser("revoke")
    cmd.add_argument("school", type=Path)
    cmd.add_argument("device", type=uuid.UUID)
    cmd.set_defaults(action=revoke)
    cmd = commands.add_parser("install")
    for name in ("enrollment", "home", "models"):
        cmd.add_argument(name, type=Path)
    cmd.add_argument("--password-stdin", action="store_true")
    cmd.set_defaults(action=install)
    cmd = commands.add_parser("run")
    cmd.add_argument("home", type=Path)
    cmd.add_argument("--port", type=int, default=8765)
    cmd.set_defaults(action=run)
    args = parser.parse_args()
    args.action(args)


if __name__ == "__main__":
    main()
