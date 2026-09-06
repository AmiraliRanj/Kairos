from __future__ import annotations

from crypto_protocol import b64url_decode
from database import connect
from dynamic_code import generate_dynamic_cvv
from tests.conftest import issue_and_activate


def payment_payload(issued, package, code: str) -> dict:
    return {
        "card_number": issued["card_number"],
        "expiry_month": issued["expiry_month"],
        "expiry_year": issued["expiry_year"],
        "amount": "125000.00",
        "dynamic_cvv": code,
        "merchant_id": "LOCAL-MERCHANT",
        "order_id": "ORDER-TEST",
    }


def test_payment_vertical_slice_approves_and_declines_independently(issuer, db_path, clock) -> None:
    issued, package, _ = issue_and_activate(issuer)
    client_copy = b64url_decode(package["card_secret"])
    code = generate_dynamic_cvv(client_copy, package["card_id"], timestamp=clock.value)
    approved = issuer.post("/api/pay", json=payment_payload(issued, package, code)).json()
    assert approved["approved"] is True
    assert approved["reason_code"] == "APPROVED"
    wrong = "000" if code != "000" else "001"
    declined = issuer.post("/api/pay", json=payment_payload(issued, package, wrong)).json()
    assert declined["approved"] is False
    assert declined["reason_code"] == "INVALID_DYNAMIC_CVV"

    db = connect(db_path)
    try:
        columns = {row["name"] for row in db.execute("PRAGMA table_info(transactions)")}
        rows = db.execute("SELECT * FROM transactions ORDER BY created_at").fetchall()
    finally:
        db.close()
    assert "dynamic_cvv" not in columns and "submitted_cvv" not in columns and "expected_cvv" not in columns
    assert len(rows) == 2
    persisted_values = {str(value) for row in rows for value in dict(row).values()}
    assert code not in persisted_values
    assert wrong not in persisted_values


def test_five_invalid_attempts_lock_card_for_sixty_seconds(issuer, db_path, clock) -> None:
    issued, package, _ = issue_and_activate(issuer)
    client_code = generate_dynamic_cvv(b64url_decode(package["card_secret"]), package["card_id"], timestamp=clock.value)
    wrong = "000" if client_code != "000" else "001"
    for _ in range(5):
        result = issuer.post("/api/pay", json=payment_payload(issued, package, wrong)).json()
        assert result["reason_code"] == "INVALID_DYNAMIC_CVV"
    locked = issuer.post("/api/pay", json=payment_payload(issued, package, client_code)).json()
    assert locked["reason_code"] == "CARD_LOCKED"
    db = connect(db_path)
    try:
        card = db.execute("SELECT failed_attempts, locked_until FROM cards WHERE card_id = ?", (issued["card_id"],)).fetchone()
    finally:
        db.close()
    assert card["failed_attempts"] == 5
    assert card["locked_until"] == clock.value + 60


def test_revoked_pending_invalid_expiry_and_malformed_are_controlled(issuer, clock) -> None:
    pending = issuer.post("/api/cards", json={"first_name": "Pending", "last_name": "User"}).json()
    pending_payload = {
        "card_number": pending["card_number"], "expiry_month": pending["expiry_month"], "expiry_year": pending["expiry_year"],
        "amount": "1", "dynamic_cvv": "000"
    }
    assert issuer.post("/api/pay", json=pending_payload).json()["reason_code"] == "CARD_PENDING_ACTIVATION"
    issued, package, _ = issue_and_activate(issuer)
    code = generate_dynamic_cvv(b64url_decode(package["card_secret"]), package["card_id"], timestamp=clock.value)
    wrong_expiry = payment_payload(issued, package, code)
    wrong_expiry["expiry_month"] = 1 if issued["expiry_month"] != 1 else 2
    assert issuer.post("/api/pay", json=wrong_expiry).json()["reason_code"] == "INVALID_EXPIRY"
    issuer.post(f"/admin/cards/{issued['card_id']}/revoke", follow_redirects=False)
    assert issuer.post("/api/pay", json=payment_payload(issued, package, code)).json()["reason_code"] == "CARD_REVOKED"
    malformed = issuer.post("/api/pay", json={"card_number": "real-card"})
    assert malformed.status_code == 422
    assert malformed.json()["reason_code"] == "MALFORMED_REQUEST"
