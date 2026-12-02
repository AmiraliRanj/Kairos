from __future__ import annotations

import io
import json
import runpy
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def hook(name):
    return runpy.run_path(str(ROOT / ".codex" / "hooks" / name), run_name="hook_test")


def test_locality_scanner_does_not_flag_itself():
    validator = hook("validate_on_stop.py")
    assert validator["source_locality_findings"](ROOT) == []


@pytest.mark.parametrize("suffix", [".py", ".js", ".html", ".sh", ".ps1"])
def test_locality_scanner_still_rejects_wildcard_binds(tmp_path, suffix):
    wildcard = ".".join(["0"] * 4)
    path = tmp_path / ("unsafe" + suffix)
    path.write_text(f'host="{wildcard}"', encoding="utf-8")
    validator = hook("validate_on_stop.py")
    assert len(validator["source_locality_findings"](tmp_path)) == 1


def test_repository_interpreter_selection(tmp_path):
    select = hook("validate_on_stop.py")["repository_python"]
    assert select(tmp_path) == sys.executable
    posix = tmp_path / ".venv" / "bin" / "python"
    posix.parent.mkdir(parents=True)
    posix.touch()
    assert select(tmp_path) == str(posix)
    windows = tmp_path / ".venv" / "Scripts" / "python.exe"
    windows.parent.mkdir()
    windows.touch()
    assert select(tmp_path) == str(windows)


def test_syntax_check_catches_errors_without_cache(tmp_path):
    validator = hook("validate_on_stop.py")
    path = tmp_path / "sample.py"
    path.write_text("value = 1\n", encoding="utf-8")
    command = validator["syntax_command"](sys.executable)
    assert validator["run"](command, tmp_path)[0] == 0
    assert list(tmp_path.iterdir()) == [path]
    path.write_text("return 1\n", encoding="utf-8")
    assert validator["run"](command, tmp_path)[0] != 0
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("field", ["command", "cmd"])
def test_pre_tool_guard_handles_shell_payloads(monkeypatch, capsys, field):
    guard = hook("pre_tool_use_guard.py")
    wildcard = ".".join(["0"] * 4)
    payload = {"tool_input": {field: f"python -m uvicorn server:app --host={wildcard}"}}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    assert guard["main"]() == 0
    assert json.loads(capsys.readouterr().out)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_pre_tool_guard_allows_loopback(monkeypatch, capsys):
    guard = hook("pre_tool_use_guard.py")
    payload = {"tool_input": {"cmd": "python -m uvicorn server:app --host 127.0.0.1"}}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    assert guard["main"]() == 0
    assert capsys.readouterr().out == ""


def test_stop_uses_venv_and_disables_pytest_cache(tmp_path, monkeypatch, capsys):
    validator = hook("validate_on_stop.py")
    (tmp_path / "AGENTS.md").touch()
    (tmp_path / "tests").mkdir()
    interpreter = tmp_path / ".venv" / "bin" / "python"
    interpreter.parent.mkdir(parents=True)
    interpreter.touch()
    calls = []

    def fake_run(command, cwd):
        calls.append(command)
        return 0, ""

    monkeypatch.setitem(validator["main"].__globals__, "run", fake_run)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"cwd": str(tmp_path)})))
    validator["main"]()
    assert json.loads(capsys.readouterr().out) == {"continue": True}
    assert calls[0][0] == str(interpreter)
    assert [str(interpreter), "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider"] in calls


def test_sensitive_tracked_file_check_is_preserved(monkeypatch):
    validator = hook("validate_on_stop.py")
    scan = validator["tracked_sensitive_files"]
    monkeypatch.setitem(scan.__globals__, "run", lambda *args: (0, "server.py\nclient_data/card_state.json\nprivate.key"))
    assert scan(ROOT) == ["client_data/card_state.json", "private.key"]
