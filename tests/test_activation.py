from __future__ import annotations

import hashlib

from cryptography.hazmat.primitives.asymmetric import x25519

from crypto_protocol import PROTOCOL_VERSION, b64url_decode, b64url_encode, public_key_bytes
from database import connect


def test_many_issued_cards_have_unique_server_fields_and_secrets(issuer, db_path) -> None:
    cards = [
        issuer.post("/api/cards", json={"first_name": f"Test{i}", "last_name": "User"}).json()
        for i in range(12)
    ]
    assert len({item["card_id"] for item in cards}) == 12
    assert len({item["card_number"] for item in cards}) == 12
    assert all(item["card_number"].startswith("9999") for item in cards)
    assert all(item["unlimited_balance"] is True for item in cards)
    db = connect(db_path)
    try:
        rows = db.execute("SELECT card_secret_b64 FROM cards").fetchall()
        token_rows = db.execute("SELECT token_hash FROM activation_tokens").fetchall()
    finally:
        db.close()
    assert len({row["card_secret_b64"] for row in rows}) == 12
    assert all(len(b64url_decode(row["card_secret_b64"])) == 32 for row in rows)
    assert len(token_rows) == 12 and all(len(row["token_hash"]) == 32 for row in token_rows)
    issued_token_hashes = {hashlib.sha256(b64url_decode(item["activation_token"])).digest() for item in cards}
    assert issued_token_hashes == {row["token_hash"] for row in token_rows}


def test_client_cannot_choose_server_generated_card_fields(issuer) -> None:
    response = issuer.post(
        "/api/cards",
        json={
            "first_name": "Test",
            "last_name": "User",
            "card_id": "CHOSEN",
            "card_number": "9999000000000000",
            "card_secret": "chosen",
        },
    )
    assert response.status_code == 422


def test_activation_is_encrypted_one_time_and_plaintext_is_absent(issuer, db_path) -> None:
    issued = issuer.post("/api/cards", json={"first_name": "Test", "last_name": "User"}).json()
    private_key = x25519.X25519PrivateKey.generate()
    request = {
        "protocol_version": PROTOCOL_VERSION,
        "activation_token": issued["activation_token"],
        "client_public_key": b64url_encode(public_key_bytes(private_key.public_key())),
    }
    response = issuer.post("/api/activate", json=request)
    assert response.status_code == 200
    assert set(response.json()) == {
        "protocol_version", "activation_id", "card_id", "server_ephemeral_public_key", "hkdf_salt", "nonce", "ciphertext"
    }
    db = connect(db_path)
    try:
        stored = db.execute("SELECT card_secret_b64 FROM cards WHERE card_id = ?", (issued["card_id"],)).fetchone()[0]
    finally:
        db.close()
    assert stored not in response.text
    assert issued["card_number"] not in response.text
    reused = issuer.post("/api/activate", json=request)
    assert reused.status_code == 409
    assert reused.json()["detail"]["code"] == "ACTIVATION_TOKEN_CONSUMED"


def test_expired_token_and_malformed_or_low_order_keys_fail(issuer, db_path, clock) -> None:
    issued = issuer.post("/api/cards", json={"first_name": "Test", "last_name": "Expired"}).json()
    clock.value += 601
    private_key = x25519.X25519PrivateKey.generate()
    base = {"protocol_version": PROTOCOL_VERSION, "activation_token": issued["activation_token"]}
    expired = issuer.post("/api/activate", json={**base, "client_public_key": b64url_encode(public_key_bytes(private_key.public_key()))})
    assert expired.status_code == 410
    assert expired.json()["detail"]["code"] == "ACTIVATION_TOKEN_EXPIRED"

    issued2 = issuer.post("/api/cards", json={"first_name": "Test", "last_name": "BadKey"}).json()
    malformed = issuer.post("/api/activate", json={"protocol_version": PROTOCOL_VERSION, "activation_token": issued2["activation_token"], "client_public_key": b64url_encode(b"short")})
    assert malformed.status_code == 400
    low_order = issuer.post("/api/activate", json={"protocol_version": PROTOCOL_VERSION, "activation_token": issued2["activation_token"], "client_public_key": b64url_encode(bytes(32))})
    assert low_order.status_code == 400
    db = connect(db_path)
    try:
        row = db.execute("SELECT consumed_at FROM activation_tokens WHERE card_id = ?", (issued2["card_id"],)).fetchone()
    finally:
        db.close()
    assert row["consumed_at"] is None
