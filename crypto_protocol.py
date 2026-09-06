from __future__ import annotations

import base64
import binascii
import json
import re
import secrets
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


PROTOCOL_VERSION = "dcvv-provision-v1"
PUBLIC_KEY_BYTES = 32
CARD_SECRET_BYTES = 32
HKDF_SALT_BYTES = 32
NONCE_BYTES = 12
_B64URL_RE = re.compile(r"^[A-Za-z0-9_-]*$")


class ProtocolError(ValueError):
    pass


def b64url_encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def b64url_decode(value: str, *, expected_length: int | None = None, field: str = "value") -> bytes:
    if not isinstance(value, str) or not value or "=" in value or not _B64URL_RE.fullmatch(value):
        raise ProtocolError(f"Malformed {field}")
    try:
        decoded = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    except (ValueError, binascii.Error) as exc:
        raise ProtocolError(f"Malformed {field}") from exc
    if expected_length is not None and len(decoded) != expected_length:
        raise ProtocolError(f"Invalid {field} length")
    return decoded


def public_key_bytes(public_key: x25519.X25519PublicKey) -> bytes:
    return public_key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def private_key_bytes(private_key: x25519.X25519PrivateKey) -> bytes:
    return private_key.private_bytes(
        serialization.Encoding.Raw,
        serialization.PrivateFormat.Raw,
        serialization.NoEncryption(),
    )


def load_public_key(raw: bytes) -> x25519.X25519PublicKey:
    if len(raw) != PUBLIC_KEY_BYTES:
        raise ProtocolError("Invalid X25519 public-key length")
    try:
        return x25519.X25519PublicKey.from_public_bytes(raw)
    except ValueError as exc:
        raise ProtocolError("Invalid X25519 public key") from exc


def exchange(private_key: x25519.X25519PrivateKey, peer_public_raw: bytes) -> bytes:
    peer_public_key = load_public_key(peer_public_raw)
    try:
        shared = private_key.exchange(peer_public_key)
    except ValueError as exc:
        raise ProtocolError("Rejected low-order X25519 public key") from exc
    if len(shared) != 32 or secrets.compare_digest(shared, bytes(32)):
        raise ProtocolError("Rejected all-zero X25519 shared secret")
    return shared


def build_context(
    activation_id: str,
    card_id: str,
    client_public_key_raw: bytes,
    server_ephemeral_public_key_raw: bytes,
) -> bytes:
    if not activation_id or not card_id or "\x00" in activation_id or "\x00" in card_id:
        raise ProtocolError("Invalid activation context identifier")
    if len(client_public_key_raw) != PUBLIC_KEY_BYTES or len(server_ephemeral_public_key_raw) != PUBLIC_KEY_BYTES:
        raise ProtocolError("Invalid activation context public key")
    return (
        PROTOCOL_VERSION.encode("ascii")
        + b"\x00"
        + activation_id.encode("utf-8")
        + b"\x00"
        + card_id.encode("utf-8")
        + b"\x00"
        + client_public_key_raw
        + b"\x00"
        + server_ephemeral_public_key_raw
    )


def derive_transport_key(ecdh_shared_secret: bytes, hkdf_salt: bytes, context: bytes) -> bytes:
    if len(ecdh_shared_secret) != 32 or secrets.compare_digest(ecdh_shared_secret, bytes(32)):
        raise ProtocolError("Invalid ECDH shared secret")
    if len(hkdf_salt) != HKDF_SALT_BYTES:
        raise ProtocolError("Invalid HKDF salt length")
    if not context:
        raise ProtocolError("HKDF context is required")
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=hkdf_salt, info=context).derive(ecdh_shared_secret)


def create_provisioning_envelope(
    *,
    activation_id: str,
    card_id: str,
    client_public_key_raw: bytes,
    provisioning_package: dict[str, Any],
    server_ephemeral_private_key: x25519.X25519PrivateKey | None = None,
    hkdf_salt: bytes | None = None,
    nonce: bytes | None = None,
) -> dict[str, str]:
    load_public_key(client_public_key_raw)
    ephemeral_private = server_ephemeral_private_key or x25519.X25519PrivateKey.generate()
    ephemeral_public_raw = public_key_bytes(ephemeral_private.public_key())
    shared = exchange(ephemeral_private, client_public_key_raw)
    salt = secrets.token_bytes(HKDF_SALT_BYTES) if hkdf_salt is None else hkdf_salt
    aead_nonce = secrets.token_bytes(NONCE_BYTES) if nonce is None else nonce
    if len(aead_nonce) != NONCE_BYTES:
        raise ProtocolError("Invalid AEAD nonce length")
    context = build_context(activation_id, card_id, client_public_key_raw, ephemeral_public_raw)
    transport_key = derive_transport_key(shared, salt, context)
    plaintext = json.dumps(
        provisioning_package,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    ciphertext = ChaCha20Poly1305(transport_key).encrypt(aead_nonce, plaintext, context)
    return {
        "protocol_version": PROTOCOL_VERSION,
        "activation_id": activation_id,
        "card_id": card_id,
        "server_ephemeral_public_key": b64url_encode(ephemeral_public_raw),
        "hkdf_salt": b64url_encode(salt),
        "nonce": b64url_encode(aead_nonce),
        "ciphertext": b64url_encode(ciphertext),
    }


def decrypt_provisioning_envelope(
    envelope: dict[str, Any],
    client_private_key: x25519.X25519PrivateKey,
) -> dict[str, Any]:
    if envelope.get("protocol_version") != PROTOCOL_VERSION:
        raise ProtocolError("Unsupported protocol version")
    activation_id = envelope.get("activation_id")
    card_id = envelope.get("card_id")
    if not isinstance(activation_id, str) or not isinstance(card_id, str):
        raise ProtocolError("Missing activation routing fields")
    server_public_raw = b64url_decode(
        envelope.get("server_ephemeral_public_key"), expected_length=PUBLIC_KEY_BYTES, field="server public key"
    )
    salt = b64url_decode(envelope.get("hkdf_salt"), expected_length=HKDF_SALT_BYTES, field="HKDF salt")
    nonce = b64url_decode(envelope.get("nonce"), expected_length=NONCE_BYTES, field="AEAD nonce")
    ciphertext = b64url_decode(envelope.get("ciphertext"), field="ciphertext")
    if len(ciphertext) < 16:
        raise ProtocolError("Ciphertext is too short")
    client_public_raw = public_key_bytes(client_private_key.public_key())
    context = build_context(activation_id, card_id, client_public_raw, server_public_raw)
    shared = exchange(client_private_key, server_public_raw)
    transport_key = derive_transport_key(shared, salt, context)
    try:
        plaintext = ChaCha20Poly1305(transport_key).decrypt(nonce, ciphertext, context)
    except InvalidTag as exc:
        raise ProtocolError("Provisioning package authentication failed") from exc
    try:
        package = json.loads(plaintext.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProtocolError("Invalid provisioning package") from exc
    if not isinstance(package, dict):
        raise ProtocolError("Invalid provisioning package")
    if package.get("protocol_version") != PROTOCOL_VERSION:
        raise ProtocolError("Provisioning version mismatch")
    if package.get("activation_id") != activation_id or package.get("card_id") != card_id:
        raise ProtocolError("Provisioning context mismatch")
    b64url_decode(package.get("card_secret"), expected_length=CARD_SECRET_BYTES, field="card secret")
    if package.get("cvv_interval_seconds") != 60 or package.get("cvv_digits") != 3:
        raise ProtocolError("Unsupported dynamic CVV parameters")
    if package.get("unlimited_balance") is not True:
        raise ProtocolError("Invalid card balance marker")
    return package
