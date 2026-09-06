from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Iterable


SENSITIVE_TRACKED_PATTERNS = (
    ".runtime/",
    "client_data/",
    "card_state.json",
    "cards.db",
    ".pem",
    ".key",
)


def find_root(start: Path) -> Path:
    current = start.resolve()
    for candidate in (current, *current.parents):
        if (candidate / "AGENTS.md").exists():
            return candidate
    return current


def run(command: list[str], cwd: Path) -> tuple[int, str]:
    completed = subprocess.run(
        command,
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )
    combined = "\n".join(
        value.strip()
        for value in (completed.stdout, completed.stderr)
        if value and value.strip()
    )
    return completed.returncode, combined


def truncate(text: str, limit: int = 5000) -> str:
    if len(text) <= limit:
        return text
    return text[:2500] + "\n...\n" + text[-2500:]


def tracked_sensitive_files(root: Path) -> list[str]:
    code, output = run(["git", "ls-files"], root)
    if code != 0:
        return []
    findings: list[str] = []
    for line in output.splitlines():
        normalized = line.replace("\\", "/").lower()
        if any(token in normalized for token in SENSITIVE_TRACKED_PATTERNS):
            findings.append(line)
    return findings


def source_locality_findings(root: Path) -> list[str]:
    findings: list[str] = []
    allowed_suffixes = {".py", ".md", ".json", ".toml", ".yaml", ".yml"}
    ignored_dirs = {".git", ".venv", "venv", "__pycache__", ".pytest_cache"}
    needles = ("--host 0.0.0.0", '"0.0.0.0"', "'0.0.0.0'")

    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in allowed_suffixes:
            continue
        if any(part in ignored_dirs for part in path.parts):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except Exception:
            continue
        for needle in needles:
            if needle in text:
                findings.append(f"{path.relative_to(root)} contains {needle}")
                break
    return findings


def emit_continue() -> None:
    print(json.dumps({"continue": True}, ensure_ascii=False))


def emit_block(reason: str) -> None:
    print(
        json.dumps(
            {
                "decision": "block",
                "reason": reason,
            },
            ensure_ascii=False,
        )
    )


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}

    root = find_root(Path(payload.get("cwd") or os.getcwd()))
    already_continued = bool(payload.get("stop_hook_active"))

    failures: list[str] = []

    compile_code, compile_output = run(
        [sys.executable, "-m", "compileall", "-q", "."],
        root,
    )
    if compile_code != 0:
        failures.append("compileall failed:\n" + truncate(compile_output))

    tests_dir = root / "tests"
    if not tests_dir.exists():
        failures.append(
            "The required tests/ directory is missing. Add deterministic crypto, "
            "activation, payment, and secret-exposure tests."
        )
    else:
        test_code, test_output = run(
            [sys.executable, "-m", "pytest", "-q"],
            root,
        )
        if test_code != 0:
            failures.append("pytest failed:\n" + truncate(test_output))

    diff_code, diff_output = run(["git", "diff", "--check"], root)
    if diff_code not in (0, 128):
        failures.append("git diff --check failed:\n" + truncate(diff_output))

    sensitive = tracked_sensitive_files(root)
    if sensitive:
        failures.append(
            "Runtime or secret-looking files are tracked by Git:\n"
            + "\n".join(f"- {item}" for item in sensitive)
        )

    locality = source_locality_findings(root)
    if locality:
        failures.append(
            "Local-only binding violations found:\n"
            + "\n".join(f"- {item}" for item in locality)
        )

    if not failures:
        emit_continue()
        return 0

    reason = (
        "Validation is not complete. Fix these issues before declaring the task done:\n\n"
        + "\n\n".join(failures)
    )

    # Avoid an endless Stop-hook loop. The first stop continues Codex; a second
    # stop surfaces the unresolved validation warning without blocking again.
    if already_continued:
        print(
            json.dumps(
                {
                    "continue": True,
                    "systemMessage": reason,
                },
                ensure_ascii=False,
            )
        )
    else:
        emit_block(reason)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
