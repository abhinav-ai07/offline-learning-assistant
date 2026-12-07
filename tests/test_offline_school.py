"""School synchronization against an isolated database and the production dashboard."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from ila import server
from ila.auth import hash_password, compute_expiration
from ila.storage import Storage


@pytest.fixture
def school(tmp_path, monkeypatch):
    store = Storage(tmp_path / "school.sqlite3")
    monkeypatch.setattr(server, "_STORE", store)
    password = hash_password("offline-test-pass")
    teacher = store.create_user(full_name="School Teacher", role="teacher",
                                student_identifier="T", password_hash=password)
    import wave
    audio_path = Path("recordings") / "class_10" / "maths" / teacher["id"] / "lecture.wav"
    (tmp_path / audio_path.parent).mkdir(parents=True)
    with wave.open(str(tmp_path / audio_path), "wb") as clip:
        clip.setparams((1, 2, 8000, 0, "NONE", ""))
        clip.writeframes(bytes(1600))
    lesson = store.create_lesson(title="Linear equations", class_level=10, subject="maths",
        chapter_number=1, chapter_title="Real Numbers", teacher_id=teacher["id"],
        teaching_date="2026-12-04", transcript="A rational number is a number expressible as a ratio of integers.",
        audio_path=audio_path.as_posix(), notes_markdown="Integers can be written as fractions.")
    client = TestClient(server.app)
    token = uuid4().hex
    store.create_auth_session(teacher["id"], token, compute_expiration())
    client.headers["Authorization"] = f"Bearer {token}"
    assert client.post(f"/api/teacher/lessons/{lesson}/files", files={
        "file": ("handout.pdf", b"%PDF-1.4\nfixture", "application/pdf")}).is_success
    assert client.post(f"/api/teacher/lessons/{lesson}/publish").is_success
    return store, password, lesson, teacher, client


def test_classroom_sync(school):
    store, password, lesson, teacher, staff = school
    base = f"/api/student/lessons/{lesson}"
    assert not TestClient(server.app).get(base + "/download").is_success
    students = []
    for n in range(30):
        student = store.create_user(full_name=f"Learner {n}", student_identifier=f"S{n}", password_hash=password)
        token = uuid4().hex
        store.create_auth_session(student["id"], token, compute_expiration())
        students.append((student["id"], token))

    def study(credentials):
        owner, token = credentials
        with TestClient(server.app, headers={"Authorization": f"Bearer {token}"}) as client:
            bundle = client.get(base + "/download").json()
            file = client.get(base + "/files/" + bundle["files"][0]["id"])
            assert file.content.startswith(b"%PDF")
            answers = {"owner":owner, "event_id":str(uuid4()), "version":bundle["version"],
                       "answers":[0 for _ in bundle["questions"]]}
            assert answers["answers"]
            assert client.post(base + "/results", json={**answers, "owner":teacher["id"]}).status_code == 403
            first = client.post(base + "/results", json=answers)
            assert first.is_success, first.text
            assert client.post(base + "/results", json=answers).json() == first.json()
            doubt = {"owner":owner, "event_id":str(uuid4()), "teacher_id":teacher["id"], "subject":"maths",
                     "chapter_number":1, "question":"Why use a denominator?"}
            for _ in range(2):
                assert client.post("/api/student/doubts", json=doubt).json()["id"] == doubt["event_id"]
            assert client.get(base).json()["completion"]["quiz_score"] == first.json()["score"]
    with ThreadPoolExecutor(max_workers=30) as pool:
        list(pool.map(study, students))
    doubts = staff.get("/api/teacher/doubts").json()
    assert len(doubts) == 30
    assert staff.post(f"/api/teacher/doubts/{doubts[0]['id']}/response",
                      json={"action":"both","reply":"Division requires a nonzero denominator."}).is_success
    student = next(token for owner, token in students if owner == doubts[0]["student_id"])
    inbox = TestClient(server.app, headers={"Authorization":f"Bearer {student}"}).get("/api/student/offline-inbox").json()
    assert inbox["faqs"][0]["answer"] == inbox["replies"][0]["reply"]
    assert any(row["metadata"].get("score") is not None for row in staff.get("/api/teacher/activity").json())
    with store._connection() as db:
        assert db.execute("SELECT COUNT(*) FROM offline_results").fetchone()[0] == 30
        assert db.execute("SELECT COUNT(*) FROM lesson_activity WHERE event_type='quiz_completed'").fetchone()[0] == 30


def test_downloaded_library_browser(school):
    import os
    import socket
    import subprocess
    import threading
    import uvicorn

    if not os.getenv("ILA_TEST_BROWSER"):
        pytest.skip("Set ILA_TEST_BROWSER to the installed Chromium or Edge executable")
    store, password, _, _, _ = school
    store.create_user(full_name="Offline Learner", student_identifier="S0", password_hash=password)
    image_path = Path(__file__).resolve().parents[1] / "dashboard/public/ila-192.png"
    assert school[4].post(f"/api/teacher/lessons/{school[2]}/files", files={
        "file": ("diagram.png", image_path.read_bytes(), "image/png")}).is_success
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        service = uvicorn.Server(uvicorn.Config(server.app, log_level="error"))
        worker = threading.Thread(target=service.run, kwargs={"sockets":[listener]}, daemon=True)
        worker.start()
        try:
            subprocess.run(["node", "test-offline.mjs", f"http://127.0.0.1:{listener.getsockname()[1]}"],
                           env={**os.environ, "ILA_FIXTURE_AUTH": school[4].headers["Authorization"]},
                           cwd=Path(__file__).resolve().parents[1] / "dashboard", check=True, timeout=100)
        finally:
            service.should_exit = True
            worker.join(10)
    with store._connection() as db:
        assert db.execute("SELECT COUNT(*) FROM offline_results").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM student_doubts").fetchone()[0] == 1


def test_other_section_cannot_see_published_work(school):
    store, password, lesson, teacher, staff = school
    student = store.create_user(full_name="Other Section", section="B",
                                student_identifier="SB", password_hash=password)
    token = uuid4().hex
    store.create_auth_session(student["id"], token, compute_expiration())
    client = TestClient(server.app, headers={"Authorization": f"Bearer {token}"})
    second = store.create_lesson(title="Section A only", class_level=10, section="A",
        subject="maths", chapter_number=1, chapter_title="Real Numbers", teacher_id=teacher["id"],
        teaching_date="2026-12-04", transcript="A rational number is a ratio of integers.",
        notes_markdown="A denominator must be nonzero.")
    assert staff.post(f"/api/teacher/lessons/{second}/publish").is_success
    overview = client.get("/api/student/overview").json()
    for key in ("recent_notes", "today_lessons", "pending_quizzes", "notifications"):
        assert overview[key] == []
    assert "Section A only" not in client.get("/api/student/subjects").text
    assert client.get(f"/api/student/lessons/{lesson}/download").status_code == 403
