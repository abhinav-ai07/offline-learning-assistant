"""Three independent Windows processes, real TLS, separate temporary school/device homes."""

import json
import os
import shutil
import socket
import ssl
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest

from ila.device import issue, install
from ila.exchange import database
from ila.storage import Storage

ROOT = Path(__file__).resolve().parents[1]


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait(fn, seconds=55):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            value = fn()
            if value:
                return value
        except httpx.TransportError:
            pass
        time.sleep(0.3)
    raise AssertionError("Timed out waiting for " + str(fn))


@pytest.fixture
def school(tmp_path, monkeypatch, request):
    cert, key = tmp_path / "ca.pem", tmp_path / "key.pem"
    if shutil.which("pwsh"):
        script = """
        $rsa=[System.Security.Cryptography.RSA]::Create(2048)
        $req=[System.Security.Cryptography.X509Certificates.CertificateRequest]::new('CN=localhost',$rsa,'SHA256',[System.Security.Cryptography.RSASignaturePadding]::Pkcs1)
        $san=[System.Security.Cryptography.X509Certificates.SubjectAlternativeNameBuilder]::new()
        $san.AddIpAddress([ipaddress]::Loopback)
        $req.CertificateExtensions.Add($san.Build())
        $cert=$req.CreateSelfSigned([datetimeoffset]::Now.AddMinutes(-1),[datetimeoffset]::Now.AddDays(1))
        [IO.File]::WriteAllText($env:ILA_TEST_CERT,$cert.ExportCertificatePem())
        [IO.File]::WriteAllText($env:ILA_TEST_KEY,$rsa.ExportPkcs8PrivateKeyPem())
        """
        subprocess.run(
            ["pwsh", "-NoProfile", "-Command", script],
            check=True,
            env=dict(os.environ, ILA_TEST_CERT=str(cert), ILA_TEST_KEY=str(key)),
        )
    elif shutil.which("openssl"):
        subprocess.run(
            [
                "openssl",
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-days",
                "1",
                "-subj",
                "/CN=localhost",
                "-addext",
                "subjectAltName=IP:127.0.0.1",
                "-keyout",
                str(key),
                "-out",
                str(cert),
            ],
            check=True,
            capture_output=True,
        )
    else:
        pytest.skip("PowerShell 7 or OpenSSL needed for temporary TLS certificate")
    main = tmp_path / "school"
    store = Storage(main / "data/ila.sqlite3")
    school_port = port()
    with ExitStack() as stack:

        def process(args, env):
            log = stack.enter_context((tmp_path / (uuid4().hex + ".log")).open("w"))
            p = subprocess.Popen(
                [sys.executable, *args],
                env=dict(os.environ, **env),
                cwd=ROOT,
                stdout=log,
                stderr=log,
            )

            def stop():
                if p.poll() is None:
                    p.terminate()
                    p.wait(15)

            stack.callback(stop)
            return stop

        def server():
            stop = process(
                [
                    "-m",
                    "uvicorn",
                    "ila.server:app",
                    "--port",
                    str(school_port),
                    "--ssl-keyfile",
                    str(key),
                    "--ssl-certfile",
                    str(cert),
                ],
                {"ILA_HOME": str(main), "ILA_DATA_DIR": str(main / "data")},
            )
            wait(
                lambda: (
                    httpx.get(
                        f"https://127.0.0.1:{school_port}/api/health",
                        verify=ssl.create_default_context(cafile=str(cert)),
                        trust_env=False,
                    ).is_success
                )
            )
            return stop

        devices = {}
        for role in ("student", "teacher"):
            store.create_user(
                full_name=role, role=role, student_identifier=role, password_hash="unused"
            )
            package = tmp_path / (role + ".json")
            issue(
                SimpleNamespace(
                    school=store.path,
                    identifier=role,
                    role=role,
                    url=f"https://127.0.0.1:{school_port}",
                    output=package,
                )
            )
            home = tmp_path / role
            monkeypatch.setattr("getpass.getpass", lambda _: "local-demo-password")
            models = ROOT / ".ila/models"
            if request.node.name == "test_disconnected_real_ai":
                models = Path(shutil.copytree(models, tmp_path / (role + "-models")))
            install(SimpleNamespace(enrollment=package, home=home, models=models))
            config = home / "device.json"
            config.write_text(
                json.dumps(dict(json.loads(config.read_text()), ca=str(cert), sync_interval=1))
            )
            device_port = port()
            client = stack.enter_context(
                httpx.Client(
                    base_url=f"http://127.0.0.1:{device_port}", trust_env=False, timeout=900
                )
            )

            def launch(home=home, device_port=device_port, client=client, role=role):
                stop = process(
                    ["-m", "ila.device", "run", str(home), "--port", str(device_port)], {}
                )
                wait(lambda: client.get("/api/health").is_success)
                client.post(
                    "/api/auth/login",
                    json={"identifier": role, "password": "local-demo-password", "role_hint": role},
                ).raise_for_status()
                return stop

            devices[role] = SimpleNamespace(client=client, launch=launch, stop=launch(), home=home)
        yield server, devices, main


def save(client, kind, title="Chapter 2", body="Acids turn blue litmus red.", **extra):
    response = client.post("/api/device/save/" + kind, json=dict(title=title, body=body, **extra))
    response.raise_for_status()
    return response.json()["id"]


def items(client):
    response = client.get("/api/device/library")
    response.raise_for_status()
    return response.json()["items"]


def test_connected(school):
    server, d, main = school
    server()
    teacher, student = (d[k].client for k in ("teacher", "student"))
    lesson = save(teacher, "lesson")
    wait(lambda: any(r["id"] == lesson for r in items(student)))
    doubt = save(student, "doubt")
    wait(lambda: any(r["id"] == doubt for r in items(teacher)))
    reply = save(teacher, "reply", parent=doubt)
    wait(lambda: any(r["id"] == reply for r in items(student)))

    faq = save(teacher, "faq")
    wait(lambda: any(r["id"] == faq for r in items(student)))
    # A previously prepared quiz, independent of the model-generation test.
    quiz = str(uuid4())
    fixture = {"questions": [{"question": "2+2?", "choices": ["2", "3", "4", "5"], "answer": 2}]}
    with database(d["student"].home / "data/exchange.sqlite3") as db:
        db.execute(
            "INSERT INTO library VALUES(?,?,?,?,?,?,?)",
            (
                quiz,
                "quiz",
                "Practice",
                json.dumps(fixture),
                "2026-01-01",
                "private",
                json.dumps({"subject": "maths", "chapter": 2}),
            ),
        )
    endpoint = f"/api/device/quiz/{quiz}/attempt?attempt_id={uuid4()}"
    assert student.post(endpoint, json=[2]).json()["body"] == "1/1 correct"
    assert student.post(endpoint, json=[2]).json()["body"] == "1/1 correct"
    assert student.post(endpoint, json=[1]).status_code == 409
    wait(lambda: any(r["kind"] == "result" and r["body"] == "1/1 correct" for r in items(teacher)))
    assert len([r for r in items(teacher) if r["kind"] == "result"]) == 1
    # Exercise the central teacher-report endpoint with a separate school login session.
    from ila.auth import compute_expiration, generate_session_token

    config = json.loads((d["teacher"].home / "device.json").read_text())
    store = Storage(main / "data/ila.sqlite3")
    who = store.get_user_by_identifier_and_role("teacher", "teacher")
    token = generate_session_token()
    store.create_auth_session(who["id"], token, compute_expiration())
    records = httpx.get(
        config["url"] + "/api/teacher/device-records",
        verify=ssl.create_default_context(cafile=config["ca"]),
        headers={"Authorization": "Bearer " + token},
        trust_env=False,
    )
    records.raise_for_status()
    assert any(
        r["kind"] == "result" and r["author_name"] == "student" and r["body"] == "1/1 correct"
        for r in records.json()
    )
    note = save(student, "note")
    stamp = next(r["created"] for r in items(student) if r["id"] == note)
    save(student, "note", body="Updated private draft", parent=note, previous=stamp)
    assert (
        student.post(
            "/api/device/save/note",
            json={"title": "Old draft", "body": "Stale", "parent": note, "previous": stamp},
        ).status_code
        == 409
    )


def test_reconnect(school):
    server, d, main = school
    stop = server()
    stop()
    student, teacher = (d[k].client for k in ("student", "teacher"))
    local = save(student, "note")
    queued = save(student, "doubt")
    lesson = save(teacher, "lesson")
    d["student"].stop()
    d["student"].launch()
    assert any(r["id"] == queued and r["status"] == "pending" for r in items(student))
    server()
    wait(lambda: any(r["id"] == queued for r in items(teacher)))
    wait(lambda: any(r["id"] == lesson for r in items(student)))
    # Simulate a lost acknowledgement, then force retry through the running worker.
    with database(d["student"].home / "data/exchange.sqlite3") as db:
        db.execute("UPDATE library SET status='pending' WHERE id=?", (queued,))
    wait(lambda: any(r["id"] == queued and r["status"] == "synchronized" for r in items(student)))
    with database(main / "data/exchange.sqlite3") as db:
        assert db.execute("SELECT count(*) FROM entries WHERE id=?", (queued,)).fetchone()[0] == 1
        assert not db.execute("SELECT 1 FROM entries WHERE id=?", (local,)).fetchone()


@pytest.mark.skipif(
    os.environ.get("ILA_TEST_DEVICE_AI") != "1", reason="explicit local model acceptance run"
)
def test_disconnected_real_ai(school):
    server, d, _ = school
    teacher, student = (d[k].client for k in ("teacher", "student"))
    d["student"].stop()
    samples = ROOT / "scratch/classroom-verification"
    for client, files in [
        (teacher, [("audio", "classroom-probe.wav")]),
        (student, [("images", "science-probe-1.png")]),
        (student, [("images", "math-probe-1.png"), ("images", "math-probe-2.png")]),
    ]:
        response = client.post(
            "/api/device/notes",
            files=[(field, (name, (samples / name).read_bytes())) for field, name in files],
        )
        assert response.is_success, response.text
        assert response.json()["body"].strip()
        if client is teacher:
            d["teacher"].stop()
            d["student"].launch()
    material = {
        "title": "What happens to blue litmus in acid?",
        "body": "Acids turn blue litmus red.",
        "chapter": 2,
    }
    result = student.post("/api/device/ai/ask", json=material)
    assert result.is_success and result.json()["body"], result.text
    quiz = student.post("/api/device/ai/quiz", json=material)
    assert quiz.is_success, quiz.text
    key = quiz.json()["id"]
    questions = json.loads(next(r["body"] for r in items(student) if r["id"] == key))
    student.post(f"/api/device/quiz/{key}/attempt", json=[0] * len(questions)).raise_for_status()
    assert any(r["kind"] == "result" and r["status"] == "pending" for r in items(student))
    short = student.post("/api/device/ai/quiz", json=dict(material, format="short"))
    assert short.is_success, short.text
    short_key = short.json()["id"]
    questions = json.loads(next(r["body"] for r in items(student) if r["id"] == short_key))
    assert all(not q["choices"] for q in questions)
    student.post(
        f"/api/device/quiz/{short_key}/attempt", json=["practice answer"] * len(questions)
    ).raise_for_status()
    d["teacher"].launch()
    server()
    wait(lambda: any(r["kind"] == "result" for r in items(teacher)))


def test_exchange_privacy_and_conflicts(tmp_path):
    from fastapi import HTTPException
    from ila.exchange import Entry, accept, feed, init, now

    path = tmp_path / "exchange.sqlite3"
    init(path)
    scope = {(10, "A", "science")}
    first = {"id": "first", "role": "student"}
    other = {"id": "second", "role": "student"}
    teacher = {"id": "teacher", "role": "teacher"}
    doubt = Entry(
        id=uuid4(),
        kind="doubt",
        level=10,
        section="A",
        subject="science",
        title="Question",
        body="My question",
        created=now(),
    )
    with database(path) as db:
        accept(db, "first-device", first, scope, doubt)
        assert not feed(db, other, scope)
        assert not feed(db, teacher, {(10, "B", "science")})
        reply = doubt.model_copy(update={"id": uuid4(), "kind": "reply", "parent": doubt.id})
        accept(db, "teacher-device", teacher, scope, reply)
        assert len(feed(db, first, scope)) == 2
        assert not feed(db, other, scope)
        with pytest.raises(HTTPException) as collision:
            accept(db, "first-device", first, scope, doubt.model_copy(update={"body": "different"}))
        assert collision.value.status_code == 409
        with pytest.raises(HTTPException) as forbidden:
            accept(db, "first-device", first, scope, doubt.model_copy(update={"kind": "lesson"}))
        assert forbidden.value.status_code == 403


@pytest.mark.skipif(not os.environ.get("ILA_TEST_BROWSER"), reason="Chromium executable required")
def test_offline_device_browser(school):
    _, devices, _ = school
    subprocess.run(
        ["node", "test-device.mjs", str(devices["student"].client.base_url).rstrip("/")],
        cwd=ROOT / "dashboard",
        check=True,
        timeout=120,
    )
