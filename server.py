from __future__ import annotations

import hashlib
import secrets
import sqlite3
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Callable

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict, Field

from crypto_protocol import (
    CARD_SECRET_BYTES,
    PROTOCOL_VERSION,
    ProtocolError,
    b64url_decode,
    b64url_encode,
    create_provisioning_envelope,
)
from database import connect, initialize, transaction
from dynamic_code import DEFAULT_DIGITS, DEFAULT_INTERVAL_SECONDS, verify_dynamic_cvv


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "cards.db"
TEMPLATES = Jinja2Templates(directory=str(BASE_DIR / "templates"))
MAX_FAILED_ATTEMPTS = 5
LOCK_SECONDS = 60
ACTIVATION_TTL_SECONDS = 600
REASON_MESSAGES = {
    "APPROVED": "پرداخت آزمایشی تأیید شد.",
    "INVALID_CARD": "اطلاعات کارت آزمایشی معتبر نیست.",
    "INVALID_EXPIRY": "تاریخ انقضا معتبر نیست.",
    "INVALID_DYNAMIC_CVV": "رمز پویای واردشده معتبر نیست.",
    "CARD_PENDING_ACTIVATION": "کارت هنوز فعال نشده است.",
    "CARD_LOCKED": "کارت موقتاً قفل است؛ کمی بعد دوباره تلاش کنید.",
    "CARD_REVOKED": "این کارت لغو شده است.",
    "MALFORMED_REQUEST": "درخواست پرداخت ساختار معتبری ندارد.",
}


class IssueCardRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    first_name: str = Field(min_length=1, max_length=50)
    last_name: str = Field(min_length=1, max_length=50)
    validity_years: int = Field(default=3, ge=1, le=10)


class ActivationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    protocol_version: str
    activation_token: str
    client_public_key: str


class PaymentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    card_number: str = Field(pattern=r"^9999\d{12}$")
    expiry_month: int = Field(ge=1, le=12)
    expiry_year: int = Field(ge=2020, le=2200)
    amount: str = Field(min_length=1, max_length=30)
    dynamic_cvv: str = Field(min_length=3, max_length=3, pattern=r"^[0-9]{3}$")
    merchant_id: str = Field(default="LOCAL-MERCHANT", min_length=1, max_length=64)
    order_id: str = Field(default_factory=lambda: f"ORDER-{uuid.uuid4().hex[:12].upper()}", min_length=1, max_length=64)


def _now() -> int:
    return int(time.time())


def _clean_name(value: str, field_name: str) -> str:
    cleaned = " ".join(value.strip().split())
    if not cleaned or len(cleaned) > 50 or any(ord(char) < 32 for char in cleaned):
        raise ValueError(f"{field_name} نامعتبر است")
    return cleaned


def _luhn_valid(number: str) -> bool:
    total = 0
    parity = len(number) % 2
    for index, char in enumerate(number):
        digit = int(char)
        if index % 2 == parity:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def _fictional_card_number() -> str:
    while True:
        candidate = "9999" + "".join(str(secrets.randbelow(10)) for _ in range(12))
        if not _luhn_valid(candidate):
            return candidate


def _expiry(validity_years: int, now: int) -> tuple[int, int]:
    current = datetime.fromtimestamp(now, tz=timezone.utc)
    return current.month, current.year + validity_years


def mask_card_number(card_number: str | None) -> str:
    if not card_number or len(card_number) < 8:
        return "نامشخص"
    return f"{card_number[:4]} •••• •••• {card_number[-4:]}"


def issue_card(db_path: Path, payload: IssueCardRequest, now: int) -> dict[str, Any]:
    first_name = _clean_name(payload.first_name, "نام")
    last_name = _clean_name(payload.last_name, "نام خانوادگی")
    expiry_month, expiry_year = _expiry(payload.validity_years, now)
    card_secret = secrets.token_bytes(CARD_SECRET_BYTES)
    raw_token = secrets.token_bytes(32)
    activation_token = b64url_encode(raw_token)
    token_hash = hashlib.sha256(raw_token).digest()
    card_id = f"CARD-{uuid.uuid4().hex.upper()}"
    activation_id = f"ACT-{uuid.uuid4().hex.upper()}"

    for _ in range(20):
        card_number = _fictional_card_number()
        try:
            with transaction(db_path, immediate=True) as db:
                db.execute(
                    """
                    INSERT INTO cards (
                        card_id, first_name, last_name, card_number, expiry_month,
                        expiry_year, card_secret_b64, status, created_at, unlimited_balance
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending_activation', ?, 1)
                    """,
                    (
                        card_id,
                        first_name,
                        last_name,
                        card_number,
                        expiry_month,
                        expiry_year,
                        b64url_encode(card_secret),
                        now,
                    ),
                )
                db.execute(
                    """
                    INSERT INTO activation_tokens (
                        activation_id, card_id, token_hash, expires_at, created_at
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (activation_id, card_id, token_hash, now + ACTIVATION_TTL_SECONDS, now),
                )
            break
        except sqlite3.IntegrityError:
            continue
    else:
        raise RuntimeError("Could not allocate a unique fictional card number")

    return {
        "card_id": card_id,
        "first_name": first_name,
        "last_name": last_name,
        "card_number": card_number,
        "expiry_month": expiry_month,
        "expiry_year": expiry_year,
        "status": "pending_activation",
        "unlimited_balance": True,
        "activation_token": activation_token,
        "activation_expires_at": now + ACTIVATION_TTL_SECONDS,
    }


def activate_card(db_path: Path, payload: ActivationRequest, now: int) -> dict[str, str]:
    if payload.protocol_version != PROTOCOL_VERSION:
        raise HTTPException(status_code=400, detail={"code": "UNSUPPORTED_PROTOCOL", "message": "نسخه پروتکل پشتیبانی نمی‌شود."})
    try:
        raw_token = b64url_decode(payload.activation_token, expected_length=32, field="activation token")
        client_public_raw = b64url_decode(payload.client_public_key, expected_length=32, field="client public key")
    except ProtocolError as exc:
        raise HTTPException(status_code=400, detail={"code": "MALFORMED_ACTIVATION", "message": str(exc)}) from exc
    token_hash = hashlib.sha256(raw_token).digest()

    with transaction(db_path, immediate=True) as db:
        activation = db.execute(
            "SELECT * FROM activation_tokens WHERE token_hash = ?",
            (token_hash,),
        ).fetchone()
        if activation is None:
            raise HTTPException(status_code=404, detail={"code": "ACTIVATION_TOKEN_INVALID", "message": "توکن فعال‌سازی معتبر نیست."})
        if activation["consumed_at"] is not None:
            raise HTTPException(status_code=409, detail={"code": "ACTIVATION_TOKEN_CONSUMED", "message": "توکن قبلاً مصرف شده است."})
        if int(activation["expires_at"]) <= now:
            raise HTTPException(status_code=410, detail={"code": "ACTIVATION_TOKEN_EXPIRED", "message": "توکن فعال‌سازی منقضی شده است."})
        card = db.execute("SELECT * FROM cards WHERE card_id = ?", (activation["card_id"],)).fetchone()
        if card is None or card["status"] != "pending_activation":
            raise HTTPException(status_code=409, detail={"code": "CARD_NOT_PENDING", "message": "کارت آماده فعال‌سازی نیست."})
        try:
            card_secret = b64url_decode(card["card_secret_b64"], expected_length=32, field="stored card secret")
            package = {
                "protocol_version": PROTOCOL_VERSION,
                "activation_id": activation["activation_id"],
                "card_id": card["card_id"],
                "first_name": card["first_name"],
                "last_name": card["last_name"],
                "card_number": card["card_number"],
                "expiry_month": card["expiry_month"],
                "expiry_year": card["expiry_year"],
                "card_secret": b64url_encode(card_secret),
                "cvv_interval_seconds": DEFAULT_INTERVAL_SECONDS,
                "cvv_digits": DEFAULT_DIGITS,
                "unlimited_balance": True,
            }
            envelope = create_provisioning_envelope(
                activation_id=activation["activation_id"],
                card_id=card["card_id"],
                client_public_key_raw=client_public_raw,
                provisioning_package=package,
            )
        except ProtocolError as exc:
            raise HTTPException(status_code=400, detail={"code": "INVALID_CLIENT_KEY", "message": "کلید عمومی کلاینت پذیرفته نشد."}) from exc
        db.execute("UPDATE activation_tokens SET consumed_at = ? WHERE activation_id = ? AND consumed_at IS NULL", (now, activation["activation_id"]))
        db.execute(
            """
            UPDATE cards
            SET status = 'active', activated_at = ?, client_public_key_b64 = ?
            WHERE card_id = ? AND status = 'pending_activation'
            """,
            (now, b64url_encode(client_public_raw), card["card_id"]),
        )
        return envelope


def _parse_amount(value: str) -> Decimal | None:
    try:
        amount = Decimal(value)
    except (InvalidOperation, ValueError):
        return None
    if not amount.is_finite() or amount <= 0 or amount > Decimal("999999999999.99") or -amount.as_tuple().exponent > 2:
        return None
    return amount


def _record_transaction(
    db: sqlite3.Connection,
    *,
    card_id: str | None,
    masked_number: str,
    merchant_id: str,
    order_id: str,
    amount: str,
    approved: bool,
    reason_code: str,
    now: int,
) -> str:
    transaction_id = f"TX-{uuid.uuid4().hex.upper()}"
    db.execute(
        """
        INSERT INTO transactions (
            transaction_id, card_id, masked_card_number, merchant_id, order_id,
            amount, decision, reason_code, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            transaction_id,
            card_id,
            masked_number,
            merchant_id,
            order_id,
            amount,
            "approved" if approved else "declined",
            reason_code,
            now,
        ),
    )
    return transaction_id


def process_payment(db_path: Path, payload: PaymentRequest, now: int) -> dict[str, Any]:
    amount = _parse_amount(payload.amount)
    if amount is None:
        return {
            "approved": False,
            "reason_code": "MALFORMED_REQUEST",
            "message": REASON_MESSAGES["MALFORMED_REQUEST"],
            "reference_id": None,
        }
    canonical_amount = format(amount, "f")
    with transaction(db_path, immediate=True) as db:
        card = db.execute("SELECT * FROM cards WHERE card_number = ?", (payload.card_number,)).fetchone()
        reason = "APPROVED"
        approved = False
        card_id: str | None = None
        masked = mask_card_number(payload.card_number)
        if card is None:
            reason = "INVALID_CARD"
        else:
            card_id = card["card_id"]
            masked = mask_card_number(card["card_number"])
            if card["status"] == "pending_activation":
                reason = "CARD_PENDING_ACTIVATION"
            elif card["status"] == "revoked":
                reason = "CARD_REVOKED"
            elif int(card["locked_until"]) > now:
                reason = "CARD_LOCKED"
            elif int(card["expiry_month"]) != payload.expiry_month or int(card["expiry_year"]) != payload.expiry_year:
                reason = "INVALID_EXPIRY"
            elif (int(card["expiry_year"]), int(card["expiry_month"])) < (
                datetime.fromtimestamp(now, tz=timezone.utc).year,
                datetime.fromtimestamp(now, tz=timezone.utc).month,
            ):
                reason = "INVALID_EXPIRY"
            else:
                failed_attempts = int(card["failed_attempts"])
                if int(card["locked_until"]) and int(card["locked_until"]) <= now:
                    failed_attempts = 0
                    db.execute("UPDATE cards SET failed_attempts = 0, locked_until = 0 WHERE card_id = ?", (card_id,))
                card_secret = b64url_decode(card["card_secret_b64"], expected_length=32, field="stored card secret")
                if verify_dynamic_cvv(
                    payload.dynamic_cvv,
                    card_secret,
                    card_id,
                    timestamp=now,
                    interval_seconds=DEFAULT_INTERVAL_SECONDS,
                    digits=DEFAULT_DIGITS,
                ):
                    approved = True
                    db.execute("UPDATE cards SET failed_attempts = 0, locked_until = 0 WHERE card_id = ?", (card_id,))
                else:
                    reason = "INVALID_DYNAMIC_CVV"
                    failed_attempts += 1
                    locked_until = now + LOCK_SECONDS if failed_attempts >= MAX_FAILED_ATTEMPTS else 0
                    db.execute(
                        "UPDATE cards SET failed_attempts = ?, locked_until = ? WHERE card_id = ?",
                        (failed_attempts, locked_until, card_id),
                    )
        reference_id = _record_transaction(
            db,
            card_id=card_id,
            masked_number=masked,
            merchant_id=payload.merchant_id,
            order_id=payload.order_id,
            amount=canonical_amount,
            approved=approved,
            reason_code=reason,
            now=now,
        )
    return {
        "approved": approved,
        "reason_code": reason,
        "message": REASON_MESSAGES[reason],
        "reference_id": reference_id,
        "amount": canonical_amount,
        "timestamp": now,
    }


def _dashboard_data(db_path: Path, now: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, int]]:
    db = connect(db_path)
    try:
        raw_cards = db.execute("SELECT * FROM cards ORDER BY created_at DESC").fetchall()
        raw_transactions = db.execute("SELECT * FROM transactions ORDER BY created_at DESC LIMIT 100").fetchall()
        transaction_counts = db.execute(
            "SELECT decision, COUNT(*) AS total FROM transactions GROUP BY decision"
        ).fetchall()
    finally:
        db.close()
    cards: list[dict[str, Any]] = []
    counts = {"pending_activation": 0, "active": 0, "locked": 0, "revoked": 0}
    for row in raw_cards:
        item = dict(row)
        effective_status = "locked" if row["status"] == "active" and int(row["locked_until"]) > now else row["status"]
        counts[effective_status] += 1
        item["effective_status"] = effective_status
        item["masked_card_number"] = mask_card_number(row["card_number"])
        item.pop("card_secret_b64", None)
        item.pop("client_public_key_b64", None)
        cards.append(item)
    transactions = [dict(row) for row in raw_transactions]
    count_map = {row["decision"]: int(row["total"]) for row in transaction_counts}
    counts["approved_transactions"] = count_map.get("approved", 0)
    counts["declined_transactions"] = count_map.get("declined", 0)
    return cards, transactions, counts


def create_app(db_path: str | Path = DB_PATH, now_fn: Callable[[], int] = _now) -> FastAPI:
    resolved_db_path = Path(db_path)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        initialize(resolved_db_path)
        yield

    application = FastAPI(title="آزمایشگاه محلی کارت پویا", version="1.0.0", lifespan=lifespan)
    application.state.db_path = resolved_db_path
    application.state.now_fn = now_fn
    application.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

    @application.get("/", include_in_schema=False)
    def issuer_home() -> RedirectResponse:
        return RedirectResponse(url="/admin/cards", status_code=303)

    @application.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, _: RequestValidationError) -> JSONResponse:
        if request.url.path == "/api/pay":
            return JSONResponse(
                status_code=422,
                content={"approved": False, "reason_code": "MALFORMED_REQUEST", "message": REASON_MESSAGES["MALFORMED_REQUEST"], "reference_id": None},
            )
        return JSONResponse(status_code=422, content={"detail": "ساختار درخواست معتبر نیست."})

    @application.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "local_only": True, "protocol_version": PROTOCOL_VERSION}

    @application.post("/api/cards", status_code=201)
    def api_issue_card(payload: IssueCardRequest) -> dict[str, Any]:
        try:
            return issue_card(resolved_db_path, payload, now_fn())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @application.post("/api/activate")
    def api_activate(payload: ActivationRequest) -> dict[str, str]:
        return activate_card(resolved_db_path, payload, now_fn())

    @application.get("/api/cards/{card_id}/status")
    def api_card_status(card_id: str) -> dict[str, Any]:
        db = connect(resolved_db_path)
        try:
            card = db.execute(
                "SELECT card_id, status, failed_attempts, locked_until FROM cards WHERE card_id = ?",
                (card_id,),
            ).fetchone()
        finally:
            db.close()
        if card is None:
            raise HTTPException(status_code=404, detail={"code": "INVALID_CARD", "message": REASON_MESSAGES["INVALID_CARD"]})
        now = now_fn()
        effective_status = (
            "locked"
            if card["status"] == "active" and int(card["locked_until"]) > now
            else card["status"]
        )
        return {
            "card_id": card["card_id"],
            "status": effective_status,
            "failed_attempts": int(card["failed_attempts"]),
            "locked_until": int(card["locked_until"]),
        }

    @application.post("/api/pay")
    def api_pay(payload: PaymentRequest) -> dict[str, Any]:
        return process_payment(resolved_db_path, payload, now_fn())

    @application.get("/admin/cards", response_class=HTMLResponse)
    def admin_cards(request: Request) -> HTMLResponse:
        cards, _, _ = _dashboard_data(resolved_db_path, now_fn())
        return TEMPLATES.TemplateResponse(request, "admin_cards.html", {"cards": cards, "issued": None, "error": None})

    @application.post("/admin/cards", response_class=HTMLResponse)
    def admin_issue_card(
        request: Request,
        first_name: str = Form(...),
        last_name: str = Form(...),
        validity_years: int = Form(3),
    ) -> HTMLResponse:
        try:
            issued = issue_card(
                resolved_db_path,
                IssueCardRequest(first_name=first_name, last_name=last_name, validity_years=validity_years),
                now_fn(),
            )
            error = None
        except (ValueError, RuntimeError) as exc:
            issued = None
            error = str(exc)
        cards, _, _ = _dashboard_data(resolved_db_path, now_fn())
        return TEMPLATES.TemplateResponse(request, "admin_cards.html", {"cards": cards, "issued": issued, "error": error})

    @application.post("/admin/cards/{card_id}/revoke")
    def revoke_card(card_id: str) -> RedirectResponse:
        with transaction(resolved_db_path, immediate=True) as db:
            result = db.execute("UPDATE cards SET status = 'revoked', locked_until = 0 WHERE card_id = ?", (card_id,))
            if result.rowcount == 0:
                raise HTTPException(status_code=404, detail="کارت پیدا نشد.")
        return RedirectResponse(url="/admin/cards", status_code=303)

    @application.get("/admin", response_class=HTMLResponse)
    def dashboard(request: Request) -> HTMLResponse:
        cards, transactions, counts = _dashboard_data(resolved_db_path, now_fn())
        return TEMPLATES.TemplateResponse(
            request,
            "admin_dashboard.html",
            {"cards": cards, "transactions": transactions, "counts": counts},
        )

    @application.get("/pay", response_class=HTMLResponse)
    def payment_page(request: Request) -> HTMLResponse:
        return TEMPLATES.TemplateResponse(request, "payment.html", {})

    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("server:app", host="127.0.0.1", port=8000, reload=False)
