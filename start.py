"""One-command runner for Offline Intelligent Learning Assistant (ILA).

Usage:
    python start.py
    (or double-click start.bat)

Port-conflict behaviour
-----------------------
* If port 8765 is already occupied and the occupying process is a healthy ILA
  server, the script reuses it (opens the browser) and exits cleanly.
* If the port is occupied by an *unrelated* process, the script prints the PID,
  explains the conflict, and exits without starting a second server.
* Only when the port is free does the script actually launch uvicorn.
* The browser is opened only after a confirmed HTTP /api/health response.
"""

from __future__ import annotations

import configparser
import ipaddress
import os
import ssl
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DASHBOARD_DIST = ROOT / "dashboard" / "dist" / "index.html"
# An ignored, persistent configuration makes Explorer launches reproducible.
SCHOOL_FILE = ROOT / "school.local.ini"
SCHOOL = SCHOOL_FILE.exists()
school = configparser.ConfigParser(interpolation=None)
if SCHOOL:
    with SCHOOL_FILE.open(encoding="utf-8-sig") as stream:
        school.read_file(stream)
    if not school.has_section("school"):
        raise SystemExit("Expected [school] in school.local.ini")
    for field, variable in (("home", "ILA_HOME"), ("host", "ILA_SERVER__HOST"),
                            ("port", "ILA_SERVER__PORT"), ("hostname", "ILA_PUBLIC_HOST"),
                            ("certificate", "ILA_TLS_CERT"), ("private_key", "ILA_TLS_KEY")):
        value = school.get("school", field, fallback="").strip()
        if not value:
            raise SystemExit(f"Missing school setting: {field}")
        os.environ[variable] = value

HOST = os.environ.get("ILA_SERVER__HOST", "127.0.0.1")
PORT = int(os.environ.get("ILA_SERVER__PORT", "8765"))
PROBE_HOST = "127.0.0.1" if HOST == "0.0.0.0" else HOST
PUBLIC_HOST = os.environ.get("ILA_PUBLIC_HOST", PROBE_HOST)
CERT = os.environ.get("ILA_TLS_CERT")
KEY = os.environ.get("ILA_TLS_KEY")
if bool(CERT) != bool(KEY):
    raise SystemExit("Configure both the TLS certificate and private key")
if SCHOOL:
    if not 1 <= PORT <= 65535:
        raise SystemExit("School port must be between 1 and 65535")
    if not Path(os.environ["ILA_HOME"]).is_absolute():
        raise SystemExit("School home must be absolute")
    if not (Path(os.environ["ILA_HOME"]) / "data" / "ila.sqlite3").is_file():
        raise SystemExit("School database missing. Check home before starting.")
    if any(ipaddress.ip_address(socket.gethostbyname(name)).is_loopback
           for name in (HOST, PUBLIC_HOST)) or PUBLIC_HOST == "0.0.0.0":
        raise SystemExit("School deployment needs a reachable LAN hostname and bind address")
URL = f"{'https' if CERT else 'http'}://{PUBLIC_HOST}:{PORT}"
HEALTH_URL = f"{URL}/api/health"
PROBE_TLS = ssl.create_default_context() if CERT else None
if PROBE_TLS:
    PROBE_TLS.hostname_checks_common_name = False

BANNER = f"""
{'=' * 72}
   OFFLINE INTELLIGENT LEARNING ASSISTANT  (ILA)
   Unified Server: FastAPI backend + Classroom Dashboard
   URL : {URL}
{'=' * 72}
"""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _port_in_use() -> bool:
    """Return True if something is already listening on PORT."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        if s.connect_ex((PROBE_HOST, PORT)) == 0:
            return True
    # Fallback bind check catches listeners on 0.0.0.0 or restricted loopback
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            s.bind((HOST, PORT))
            return False
        except OSError:
            return True


def _ila_health_check(timeout: float = 2.0) -> bool:
    """Return True if /api/health replies with status=ok."""
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=timeout, context=PROBE_TLS) as resp:
            import json
            body = json.loads(resp.read())
            if body.get("status") != "ok":
                return False
        with urllib.request.urlopen(f"{URL}/admin/login", timeout=timeout, context=PROBE_TLS) as page:
            if page.headers.get_content_type() != "text/html":
                return False
        try:
            urllib.request.urlopen(f"{URL}/api/admin/school", timeout=timeout, context=PROBE_TLS).close()
        except urllib.error.HTTPError as exc:
            return exc.code == 401
        return False
    except Exception:
        return False


def _pid_on_port() -> int | None:
    """Return the PID of the process listening on PORT (Windows only)."""
    try:
        output = subprocess.check_output(
            ["netstat", "-ano", "-p", "TCP"],
            text=True,
            stderr=subprocess.DEVNULL,
        )
        for line in output.splitlines():
            if f":{PORT}" in line and "LISTENING" in line:
                parts = line.split()
                if parts:
                    return int(parts[-1])
    except Exception:
        pass
    return None


def _wait_for_ila(max_wait: float = 30.0, interval: float = 0.5) -> bool:
    """Poll /api/health until ILA responds or we time out."""
    deadline = time.monotonic() + max_wait
    dots = 0
    while time.monotonic() < deadline:
        if _ila_health_check(timeout=interval):
            return True
        time.sleep(interval)
        dots += 1
        if dots % 4 == 0:
            print(".", end="", flush=True)
    return False


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def _resolve_ila_home() -> Path:
    """Keep existing user data/models in ~/.ila if present; otherwise use repo-local .ila."""
    existing_env = os.environ.get("ILA_HOME")
    if existing_env:
        return Path(existing_env).expanduser().resolve()
    user_ila = Path.home() / ".ila"
    if (user_ila / "data" / "ila.sqlite3").is_file():
        if (ROOT / ".ila/data/ila.sqlite3").is_file() and user_ila.resolve() != (ROOT / ".ila").resolve():
            raise SystemExit("Two ILA databases exist. Set ILA_HOME or configure school.local.ini.")
        return user_ila
    return ROOT / ".ila"


def _dashboard_needs_build() -> bool:
    """Return True if dashboard/dist is missing or older than dashboard/src."""
    if not DASHBOARD_DIST.is_file() or not (DASHBOARD_DIST.parent / "sw.js").is_file():
        return True
    src_dir = ROOT / "dashboard" / "src"
    if not (ROOT / "dashboard" / "node_modules").is_dir() or not src_dir.is_dir():
        return False
    dist_mtime = DASHBOARD_DIST.stat().st_mtime
    for candidate in [ROOT / "dashboard" / "index.html", ROOT / "dashboard/build-worker.mjs", *(ROOT / "dashboard/public").rglob("*"), *src_dir.rglob("*")]:
        if candidate.is_file() and candidate.stat().st_mtime > dist_mtime:
            return True
    return False


def _served_index_matches_dist(timeout: float = 2.0) -> bool:
    """Check whether the running ILA server is already serving our current dashboard/dist."""
    if not DASHBOARD_DIST.is_file():
        return True
    try:
        dist_html = DASHBOARD_DIST.read_text(encoding="utf-8")
        import re
        match = re.search(r'/assets/(index-[A-Za-z0-9_-]+\.js)', dist_html)
        if not match:
            return True
        expected_asset = match.group(1)
        with urllib.request.urlopen(f"{URL}/", timeout=timeout) as resp:
            live_html = resp.read().decode("utf-8", errors="ignore")
        return expected_asset in live_html
    except Exception:
        return False


def _stop_pid_tree(pid: int) -> None:
    """Terminate an older ILA server process tree cleanly so the updated build can bind PORT."""
    try:
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except Exception:
        pass


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    os.chdir(ROOT)
    ila_home = _resolve_ila_home()
    os.environ["ILA_HOME"] = str(ila_home)

    if SCHOOL:
        os.environ["ILA_DATA_DIR"] = str(ila_home / "data")
        os.environ.setdefault("ILA_ASR__LOCAL_FILES_ONLY", "true")
    if CERT:
        ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER).load_cert_chain(CERT, KEY)

    if "--create-admin" in sys.argv:
        from ila.cli import create_admin
        create_admin()
        return

    print(BANNER)
    print(f"[i] Data & models directory: {ila_home}\n")

    # 1. Build/refresh dashboard dist if missing or out-of-date ---------------
    if _dashboard_needs_build():
        print("[*] Building dashboard (npm run build)...")
        dashboard_dir = ROOT / "dashboard"
        try:
            subprocess.run(
                ["npm", "run", "build"],
                cwd=dashboard_dir,
                check=True,
                shell=True,
            )
            print("[✓] Dashboard built successfully.")
        except Exception as exc:
            if SCHOOL:
                raise SystemExit(f"School dashboard build failed: {exc}") from exc
            print(
                f"[!] Warning: Could not auto-build dashboard ({exc}).\n"
                "    Run  cd dashboard && npm run build  manually if the UI looks broken."
            )

    # 2. Check if the port is already occupied --------------------------------
    if _port_in_use():
        print(f"[i] Port {PORT} is already in use.")

        if SCHOOL:
            raise SystemExit("School port is occupied. Stop the existing listener before restarting.")
        if _ila_health_check():
            if _served_index_matches_dist():
                print(f"[✓] Up-to-date ILA server is already running at {URL}")
                if "--no-browser" not in sys.argv:
                    print("    Opening browser...")
                    webbrowser.open(URL)
                print("\n    To stop the existing server, press Ctrl+C in its terminal window.")
                return
            pid = _pid_on_port()
            if pid:
                print(f"[*] Replacing older ILA server (PID {pid}) with updated build...")
                _stop_pid_tree(pid)
                for _ in range(20):
                    if not _port_in_use():
                        break
                    time.sleep(0.25)

        if _port_in_use():
            # Port occupied by something else
            pid = _pid_on_port()
            pid_msg = f" (PID {pid})" if pid else ""
            print(f"\n[✗] ERROR: Port {PORT} is occupied by another process{pid_msg}.")
            print(    "    The listener did not pass the Administration Portal readiness check.")
            print(    "\n    Options:")
            if pid:
                print(f"      • If this is an older ILA server, stop its terminal with Ctrl+C and restart this launcher.")
            print(    "      • Use a different port by setting ILA_SERVER__PORT.")
            print(    "      • Restart your computer if the process is a stale socket.\n")
            sys.exit(1)

    if sys.stdin.isatty():
        from ila.storage import Storage
        school = Storage(ila_home / "data" / "ila.sqlite3")
        if not school.count_users("admin"):
            from ila.cli import create_admin
            print("First launch: create the school administrator account.")
            create_admin()

    # 3. Determine Python executable ------------------------------------------
    python_exe = sys.executable
    venv_python = ROOT / ".venv" / "Scripts" / "python.exe"
    if venv_python.is_file():
        python_exe = str(venv_python)

    print(f"[*] Starting ILA server on {HOST}:{PORT}...")
    print("    Press Ctrl+C to stop.\n")

    # 4. Launch uvicorn in a subprocess so we can monitor it ------------------
    env = {**os.environ, "PYTHONUNBUFFERED": "1", "ILA_HOME": str(ila_home)}
    home_models = ila_home / "models"
    repo_models = ROOT / ".ila" / "models"
    if SCHOOL:
        env.setdefault("ILA_ASR__MODEL_DIR", str(home_models))
        env.setdefault("ILA_LLM__MODEL_DIR", str(home_models / "llm"))
        print(f"School database: {ila_home / 'data' / 'ila.sqlite3'}")
        print(f"ASR models: {env['ILA_ASR__MODEL_DIR']}")
        print(f"LLM models: {env['ILA_LLM__MODEL_DIR']}")
    else:
        for candidate in (home_models, repo_models):
            if any(candidate.glob("models--Systran--faster-whisper-*")):
                env.setdefault("ILA_ASR__MODEL_DIR", str(candidate))
                break
        for candidate in (home_models / "llm", repo_models / "llm"):
            if any(candidate.glob("*.gguf")):
                env.setdefault("ILA_LLM__MODEL_DIR", str(candidate))
                break
    try:
        server_proc = subprocess.Popen(
            [
                python_exe, "-m", "uvicorn",
                "ila.server:app",
                "--host", HOST,
                "--port", str(PORT),
                *([] if SCHOOL else ["--reload", "--reload-dir", "src"]),
                *(["--ssl-certfile", CERT, "--ssl-keyfile", KEY] if CERT else []),
                "--log-level", "info",
            ],
            env=env,
        )
    except FileNotFoundError:
        print("[✗] Could not locate uvicorn. Is the virtual environment activated?")
        sys.exit(1)

    # 5. Wait for ILA to respond to /api/health before opening the browser ----
    print("[*] Waiting for server to become ready", end="", flush=True)
    ready = _wait_for_ila(max_wait=40.0)
    print()  # newline after dots

    if not ready:
        print(
            "\n[✗] Server did not become healthy within the expected time.\n"
            "    Check the logs above for errors (e.g. import errors, missing deps)."
        )
        server_proc.terminate()
        sys.exit(1)

    print(f"\n[SUCCESS] ILA server is ready! Opening {URL} in your browser...\n")
    if "--no-browser" not in sys.argv:
        webbrowser.open(URL)

    # 6. Wait for Ctrl+C, then shut down cleanly ------------------------------
    try:
        server_proc.wait()
    except KeyboardInterrupt:
        print("\n[*] Ctrl+C received — shutting down ILA server...")
        try:
            server_proc.send_signal(signal.CTRL_C_EVENT)
        except Exception:
            server_proc.terminate()
        try:
            server_proc.wait(timeout=5)
        except Exception:
            server_proc.kill()
        print("[✓] Server stopped.")


if __name__ == "__main__":
    main()
