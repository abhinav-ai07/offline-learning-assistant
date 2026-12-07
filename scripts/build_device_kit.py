"""Build an offline Windows kit from a working installation; exclude all school/user data."""

import argparse
import hashlib
import json
import platform
import sys
import sysconfig
import zipfile
from pathlib import Path

from setup_classroom import MODELS, ROOT

SNAPSHOT = (
    "models--Systran--faster-whisper-base.en/snapshots/3d3d5dee26484f91867d81cb899cfcf72b96be6c"
)
WHISPER = {
    "config.json": "f3bc3821e9fc76a27bae538e11ae5b677dcdd352b4600429ce7951d398569aeb",
    "model.bin": "2a166925539a16005f14ff328359f9b9adb9dc4fb631bb3b227526862e93e2ef",
    "tokenizer.json": "929c5252409436dce1b38a75d1abbcb5e132d170d8e324e4e04ed915fa2d22df",
    "vocabulary.txt": "ff77588746d3a2595d32ab5b69ffd7b95ce2441ac57533cb66fc3eb575a115cf",
}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def build(output):
    if sys.prefix == sys.base_prefix or sys.platform != "win32" or sys.version_info[:2] != (3, 11):
        raise SystemExit("Run with the working Windows project venv")
    files = {}

    def add(path, name, expected=None):
        actual = digest(path)
        if expected and actual != expected:
            raise ValueError(f"Integrity mismatch: {path}")
        files[name] = (path, actual)

    def tree(folder, prefix):
        for path in sorted(folder.rglob("*")):
            # Installer provenance can contain a private local checkout URL.
            if (
                prefix == "dependencies"
                and path.parent.name.endswith(".dist-info")
                and path.name == "direct_url.json"
            ):
                continue
            if (
                path.is_file()
                and not ({"__pycache__", ".pytest_cache"} & set(path.parts))
                and path.suffix not in (".pyc", ".pyo")
                and not path.name.startswith("_editable")
            ):
                add(path, prefix + "/" + path.relative_to(folder).as_posix())

    modelroot = ROOT / ".ila/models"
    add(
        modelroot / "llm/Qwen3.5-0.8B-Q4_K_M.gguf",
        ".ila/models/llm/Qwen3.5-0.8B-Q4_K_M.gguf",
        "bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517",
    )
    for name, expected in MODELS.items():
        add(modelroot / "llm" / name, ".ila/models/llm/" + name, expected)
    for name, expected in WHISPER.items():
        add(modelroot / SNAPSHOT / name, ".ila/models/" + SNAPSHOT + "/" + name, expected)
    ref = "models--Systran--faster-whisper-base.en/refs/main"
    add(modelroot / ref, ".ila/models/" + ref)
    runtime = ROOT / ".ila/runtime"
    archive = runtime / "llama-b12719-bin-win-cpu-x64.zip"
    if digest(archive) != "e5fd57de2071f7f46e9d1825ac56ec60afa838880c4642a0eb22253e39eebecc":
        raise ValueError("Runtime archive digest mismatch")
    with zipfile.ZipFile(archive) as src:
        for name in src.namelist():
            file = Path(name)
            if file.suffix.lower() == ".dll" or file.name in {
                "llama-server.exe",
                "LICENSE-LLVM-OpenMP",
            }:
                add(
                    runtime / file.name,
                    ".ila/runtime/" + file.name,
                    hashlib.sha256(src.read(name)).hexdigest(),
                )
    for folder in ("src/ila", "dashboard/dist", "notes"):
        tree(ROOT / folder, folder)
    python = Path(sys.base_prefix)
    for name in (
        "python.exe",
        "python3.dll",
        f"python{sys.version_info.major}{sys.version_info.minor}.dll",
        "LICENSE.txt",
        "vcruntime140.dll",
        "vcruntime140_1.dll",
    ):
        add(python / name, "python/" + name)
    tree(python / "DLLs", "python/DLLs")
    for child in (python / "Lib").iterdir():
        if child.name in ("site-packages", "__pycache__", "test", "idlelib", "tkinter"):
            continue
        if child.is_dir():
            tree(child, "python/Lib/" + child.name)
        elif child.suffix == ".py":
            add(child, "python/Lib/" + child.name)
    add(ROOT / "scripts/device-python._pth", "python/python311._pth")
    tree(Path(sysconfig.get_paths()["purelib"]), "dependencies")
    add(ROOT / "scripts/install-device.ps1", "install-device.ps1")
    add(ROOT / "scripts/start-device.ps1", "start-device.ps1")
    with zipfile.ZipFile(output, "x", allowZip64=True) as kit:
        for name, (path, _) in files.items():
            kit.write(path, name)
        kit.writestr(
            "manifest.json",
            json.dumps(
                dict(
                    python=platform.python_version(),
                    machine=platform.machine(),
                    hashes={k: v[1] for k, v in files.items()},
                ),
                indent=2,
            ),
        )
    print(f"{output} ({output.stat().st_size:,} bytes), SHA256 {digest(output)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
