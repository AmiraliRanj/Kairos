from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
import urllib.error
import urllib.request
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Callable

from cryptography.hazmat.primitives.asymmetric import x25519
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from crypto_protocol import (
    PROTOCOL_VERSION,
    ProtocolError,
    b64url_decode,
    b64url_encode,
    decrypt_provisioning_envelope,
    private_key_bytes,
    public_key_bytes,
)
from dynamic_code import generate_dynamic_cvv, seconds_remaining


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_SERVER = "http://127.0.0.1:8000"
STATE_PATH = BASE_DIR / "client_data" / "card_state.json"
TEMPLATES = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def api_request(method: str, url: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    body = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url=url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            error = json.loads(exc.read().decode("utf-8"))
            detail = error.get("detail", "درخواست فعال‌سازی رد شد.")
            if isinstance(detail, dict):
                detail = detail.get("message", "درخواست فعال‌سازی رد شد.")
        except Exception:
            detail = "درخواست فعال‌سازی رد شد."
        raise RuntimeError(f"خطای صادرکننده ({exc.code}): {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError("اتصال به صادرکننده محلی ممکن نیست.") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("پاسخ صادرکننده ساختار معتبری ندارد.") from exc
    if not isinstance(result, dict):
        raise RuntimeError("پاسخ صادرکننده ساختار معتبری ندارد.")
    return result


def save_state(state: dict[str, Any], state_path: Path = STATE_PATH) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    # On POSIX mkstemp creates mode 0600 before any secret is written.
    descriptor, name = tempfile.mkstemp(prefix=f".{state_path.name}.", suffix=".tmp", dir=state_path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(state, stream, ensure_ascii=False, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(state_path)
    finally:
        temporary.unlink(missing_ok=True)


def load_state(state_path: Path = STATE_PATH) -> dict[str, Any] | None:
    if not state_path.exists():
        return None
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("فایل وضعیت کارت محلی خراب یا خواندنی نیست.") from exc
    if not isinstance(state, dict):
        raise RuntimeError("فایل وضعیت کارت محلی معتبر نیست.")
    return state


def activate(
    activation_token: str,
    *,
    server_url: str = DEFAULT_SERVER,
    state_path: Path = STATE_PATH,
    requester: Callable[[str, str, dict[str, Any] | None], dict[str, Any]] = api_request,
    replace_existing: bool = False,
) -> dict[str, Any]:
    normalized_server_url = server_url.rstrip("/")
    existing_state = load_state(state_path)
    if existing_state is not None and not replace_existing:
        existing_state = refresh_card_status(
            existing_state,
            state_path=state_path,
            requester=requester,
            fallback_server_url=normalized_server_url,
        )
        if existing_state.get("status") != "revoked":
            raise RuntimeError(
                "این کلاینت از قبل کارت دارد. اگر عمداً می‌خواهید آن را جایگزین کنید، "
                "دستور فعال‌سازی را با گزینه --replace اجرا کنید."
            )
    client_private_key = x25519.X25519PrivateKey.generate()
    client_public_raw = public_key_bytes(client_private_key.public_key())
    envelope = requester(
        "POST",
        f"{normalized_server_url}/api/activate",
        {
            "protocol_version": PROTOCOL_VERSION,
            "activation_token": activation_token,
            "client_public_key": b64url_encode(client_public_raw),
        },
    )
    try:
        package = decrypt_provisioning_envelope(envelope, client_private_key)
    except ProtocolError as exc:
        raise RuntimeError("اصالت یا ساختار بسته فعال‌سازی تأیید نشد.") from exc
    state = {
        "protocol_version": package["protocol_version"],
        "activation_id": package["activation_id"],
        "card_id": package["card_id"],
        "first_name": package["first_name"],
        "last_name": package["last_name"],
        "card_number": package["card_number"],
        "expiry_month": package["expiry_month"],
        "expiry_year": package["expiry_year"],
        "card_secret": package["card_secret"],
        "cvv_interval_seconds": package["cvv_interval_seconds"],
        "cvv_digits": package["cvv_digits"],
        "unlimited_balance": package["unlimited_balance"],
        "client_private_key": b64url_encode(private_key_bytes(client_private_key)),
        "status": "active",
        "activated_at": int(time.time()),
        "issuer_url": normalized_server_url,
        "status_checked_at": int(time.time()),
    }
    save_state(state, state_path)
    return {
        "card_id": state["card_id"],
        "full_name": f"{state['first_name']} {state['last_name']}",
        "status": state["status"],
    }


def refresh_card_status(
    state: dict[str, Any],
    *,
    state_path: Path = STATE_PATH,
    requester: Callable[[str, str, dict[str, Any] | None], dict[str, Any]] = api_request,
    fallback_server_url: str = DEFAULT_SERVER,
) -> dict[str, Any]:
    card_id = state.get("card_id")
    if not isinstance(card_id, str) or not card_id:
        return state
    issuer_url = str(state.get("issuer_url") or fallback_server_url).rstrip("/")
    try:
        remote = requester("GET", f"{issuer_url}/api/cards/{card_id}/status", None)
    except RuntimeError:
        return state
    remote_status = remote.get("status")
    if remote.get("card_id") != card_id or remote_status not in {"pending_activation", "active", "locked", "revoked"}:
        return state
    updated = dict(state)
    changed = updated.get("status") != remote_status or updated.get("issuer_url") != issuer_url
    updated["status"] = remote_status
    updated["issuer_url"] = issuer_url
    updated["status_checked_at"] = int(time.time())
    updated["failed_attempts"] = int(remote.get("failed_attempts", 0))
    updated["locked_until"] = int(remote.get("locked_until", 0))
    if changed:
        save_state(updated, state_path)
    return updated


def safe_live_card(state: dict[str, Any], timestamp: int | None = None) -> dict[str, Any]:
    required = {
        "card_id",
        "first_name",
        "last_name",
        "card_number",
        "expiry_month",
        "expiry_year",
        "card_secret",
        "cvv_interval_seconds",
        "cvv_digits",
        "unlimited_balance",
        "status",
    }
    if not required.issubset(state):
        raise RuntimeError("فایل وضعیت کارت محلی ناقص است.")
    now = int(time.time()) if timestamp is None else int(timestamp)
    card_secret = b64url_decode(state["card_secret"], expected_length=32, field="stored card secret")
    interval = int(state["cvv_interval_seconds"])
    digits = int(state["cvv_digits"])
    dynamic_cvv = generate_dynamic_cvv(
        card_secret,
        state["card_id"],
        timestamp=now,
        interval_seconds=interval,
        digits=digits,
    )
    return {
        "card_id": state["card_id"],
        "full_name": f"{state['first_name']} {state['last_name']}",
        "card_number": state["card_number"],
        "expiry_month": state["expiry_month"],
        "expiry_year": state["expiry_year"],
        "dynamic_cvv": dynamic_cvv,
        "seconds_remaining": seconds_remaining(now, interval),
        "status": state["status"],
        "unlimited_balance": bool(state["unlimited_balance"]),
    }


def create_client_app(
    state_path: str | Path = STATE_PATH,
    status_requester: Callable[[str, str, dict[str, Any] | None], dict[str, Any]] = api_request,
) -> FastAPI:
    resolved_state_path = Path(state_path)
    status_cache = {"last_check": None}

    def current_state() -> dict[str, Any] | None:
        state = load_state(resolved_state_path)
        if state is None:
            return None
        monotonic_now = time.monotonic()
        last_check = status_cache["last_check"]
        if last_check is None or monotonic_now - last_check >= 2:
            state = refresh_card_status(
                state,
                state_path=resolved_state_path,
                requester=status_requester,
            )
            status_cache["last_check"] = monotonic_now
        return state

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        resolved_state_path.parent.mkdir(parents=True, exist_ok=True)
        yield

    application = FastAPI(title="کارت مجازی آزمایشگاه محلی", lifespan=lifespan)
    application.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

    @application.get("/", response_class=HTMLResponse)
    def card_page(request: Request) -> HTMLResponse:
        state = current_state()
        initial = safe_live_card(state) if state is not None else None
        return TEMPLATES.TemplateResponse(request, "client_card.html", {"card": initial})

    @application.get("/api/card")
    def card_api() -> dict[str, Any]:
        state = current_state()
        if state is None:
            return {"activated": False, "message": "ابتدا با دستور خط فرمان کارت را فعال کنید."}
        return {"activated": True, **safe_live_card(state)}

    @application.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "local_only": True, "activated": resolved_state_path.exists()}

    return application


app = create_client_app()


def cmd_activate(args: argparse.Namespace) -> None:
    result = activate(
        args.activation_token,
        server_url=args.server,
        replace_existing=args.replace,
    )
    print(f"کارت آزمایشی {result['card_id']} با موفقیت فعال شد.")
    print("برای نمایش کارت اجرا کنید: python client.py web")


def cmd_show(_: argparse.Namespace) -> None:
    state = load_state()
    if state is None:
        raise RuntimeError("هنوز کارتی فعال نشده است.")
    try:
        while True:
            card = safe_live_card(state)
            print(
                f"\r{card['card_number']}  |  CVV {card['dynamic_cvv']}  |  {card['seconds_remaining']:02d}s ",
                end="",
                flush=True,
            )
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nمتوقف شد.")


def cmd_web(args: argparse.Namespace) -> None:
    import uvicorn

    uvicorn.run("client:app", host="127.0.0.1", port=args.port, reload=False)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="کارت مجازی آزمایشگاه Dynamic CVV")
    subparsers = parser.add_subparsers(dest="command", required=True)
    activate_parser = subparsers.add_parser("activate", help="فعال‌سازی با توکن یک‌بارمصرف")
    activate_parser.add_argument("activation_token")
    activate_parser.add_argument("--server", default=DEFAULT_SERVER)
    activate_parser.add_argument(
        "--replace",
        action="store_true",
        help="جایگزینی عمدی کارت محلی موجود، فقط پس از فعال‌سازی موفق کارت جدید",
    )
    activate_parser.set_defaults(func=cmd_activate)
    show_parser = subparsers.add_parser("show", help="نمایش CVV زنده در ترمینال")
    show_parser.set_defaults(func=cmd_show)
    web_parser = subparsers.add_parser("web", help="اجرای رابط کارت روی loopback")
    web_parser.add_argument("--port", type=int, default=8001)
    web_parser.set_defaults(func=cmd_web)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        args.func(args)
        return 0
    except (RuntimeError, ProtocolError) as exc:
        print(f"خطا: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
