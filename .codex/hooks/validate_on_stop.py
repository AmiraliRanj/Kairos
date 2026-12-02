from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys


SENSITIVE_TRACKED_PATTERNS = (
    ".runtime/",
    "client_data/",
    "card_state.json",
    "cards.db",
    ".pem",
    ".key",
    ".secret",
    ".env",
)

IGNORED_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache"}


def repository_python(root: Path) -> str:
    candidates = (root / ".venv" / "Scripts" / "python.exe", root / ".venv" / "bin" / "python")
    for candidate in candidates:
        if candidate.is_file():
            # Do not resolve symlinks: Python needs the venv path to select it.
            return str(candidate.absolute())
    return sys.executable


def source_files(root: Path):
    for directory, directories, filenames in os.walk(root):
        directories[:] = [name for name in directories if name not in IGNORED_DIRS]
        for name in filenames:
            yield Path(directory) / name


def syntax_command(interpreter: str) -> list[str]:
    # compile() checks executable Python syntax without creating bytecode files.
    script = (
        "import os, pathlib, tokenize; "
        f"ignored = {sorted(IGNORED_DIRS)!r}\n"
        "for directory, directories, filenames in os.walk('.'):\n"
        " directories[:] = [name for name in directories if name not in ignored]\n"
        " for name in filenames:\n"
        "  if name.endswith('.py'):\n"
        "   path = pathlib.Path(directory) / name\n"
        "   with tokenize.open(path) as source:\n"
        "    compile(source.read(), str(path), 'exec')\n"
    )
    return [interpreter, "-B", "-c", script]


def find_root(start: Path) -> Path:
    current = start.resolve()
    for candidate in (current, *current.parents):
        if (candidate / "AGENTS.md").exists():
            return candidate
    return current


def run(command: list[str], cwd: Path) -> tuple[int, str]:
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    try:
        completed = subprocess.run(
            command, cwd=cwd, text=True, capture_output=True, check=False,
            env=environment, timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, f"Validation command could not complete: {type(exc).__name__}"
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
        return ["Unable to inspect tracked files with git ls-files"]
    findings: list[str] = []
    for line in output.splitlines():
        normalized = line.replace("\\", "/").lower()
        if any(token in normalized for token in SENSITIVE_TRACKED_PATTERNS):
            findings.append(line)
    return findings


def source_locality_findings(root: Path) -> list[str]:
    findings: list[str] = []
    allowed_suffixes = {".py", ".md", ".json", ".toml", ".yaml", ".yml", ".js", ".html", ".css", ".sh", ".ps1"}
    # Assemble test data rather than embedding a forbidden command in this scanner.
    wildcard = re.escape(".".join(["0"] * 4))
    pattern = re.compile(r"--host(?:\s+|=)[\"']?(?:" + wildcard + r"|::)(?=[\s\"']|$)|[\"'](?:" + wildcard + r"|::)[\"']")

    for path in source_files(root):
        if not path.is_file() or path.suffix.lower() not in allowed_suffixes:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            findings.append(f"{path.relative_to(root)} could not be inspected")
            continue
        if pattern.search(text):
            findings.append(f"{path.relative_to(root)} contains a wildcard bind address")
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

    if not isinstance(payload, dict):
        payload = {}
    root = find_root(Path(payload.get("cwd") or os.getcwd()))
    already_continued = bool(payload.get("stop_hook_active"))

    failures: list[str] = []

    interpreter = repository_python(root)
    compile_code, compile_output = run(syntax_command(interpreter), root)
    if compile_code != 0:
        failures.append("Python syntax validation failed:\n" + truncate(compile_output))

    tests_dir = root / "tests"
    if not tests_dir.exists():
        failures.append(
            "The required tests/ directory is missing. Add deterministic crypto, "
            "activation, payment, and secret-exposure tests."
        )
    else:
        test_code, test_output = run(
            [interpreter, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider"],
            root,
        )
        if test_code != 0:
            failures.append("pytest failed:\n" + truncate(test_output))

    diff_code, diff_output = run(["git", "diff", "--check"], root)
    if diff_code != 0:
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
