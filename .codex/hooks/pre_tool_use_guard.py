from __future__ import annotations

import json
import re
import sys


BLOCK_RULES: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"(?i)(--host(?:\s+|=)['\"]?(?:0\.0\.0\.0|::)(?=[\s'\"]|$)|host\s*=\s*['\"](?:0\.0\.0\.0|::)['\"])"),
        "This repository is local-only. Bind services to 127.0.0.1, not 0.0.0.0.",
    ),
    (
        re.compile(r"(?i)\b(ngrok|cloudflared\s+tunnel|localtunnel|lt\s+--port)\b"),
        "Public tunnels are outside this local-only simulation.",
    ),
    (
        re.compile(r"(?i)\b(vercel|railway|render|flyctl|heroku)\b.*\b(deploy|up|push)\b"),
        "Deployment is outside this local-only simulation.",
    ),
]


def deny(reason: str) -> None:
    result = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }
    print(json.dumps(result, ensure_ascii=False))


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0

    if not isinstance(payload, dict):
        return 0
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return 0

    command = tool_input.get("command", tool_input.get("cmd"))
    if not isinstance(command, str):
        return 0

    for pattern, reason in BLOCK_RULES:
        if pattern.search(command):
            deny(reason)
            return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
