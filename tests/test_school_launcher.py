"""Launch configuration must fail before opening a school or profile database."""
import runpy
import shutil
from pathlib import Path

import pytest


def launcher(tmp_path):
    path = tmp_path / "start.py"
    shutil.copyfile(Path(__file__).resolve().parents[1] / "start.py", path)
    return path


def test_ambiguous_development_home_requires_selection(tmp_path, monkeypatch):
    path = launcher(tmp_path)
    monkeypatch.delenv("ILA_HOME", raising=False)
    profile = tmp_path / "profile"
    monkeypatch.setattr(Path, "home", lambda: profile)
    for base in (tmp_path, profile):
        db = base / ".ila/data/ila.sqlite3"
        db.parent.mkdir(parents=True)
        db.touch()
    settings = runpy.run_path(str(path))
    with pytest.raises(SystemExit, match="Two ILA databases"):
        settings["_resolve_ila_home"]()
    monkeypatch.setenv("ILA_HOME", str(profile / ".ila"))
    assert settings["_resolve_ila_home"]() == profile / ".ila"


def test_incomplete_school_configuration_fails_closed(tmp_path):
    path = launcher(tmp_path)
    (tmp_path / "school.local.ini").write_text("[school]\n")
    with pytest.raises(SystemExit, match="Missing school setting: home"):
        runpy.run_path(str(path))
