from __future__ import annotations

import copy

import pytest
from cryptography.hazmat.primitives.asymmetric import x25519

from crypto_protocol import (
    PROTOCOL_VERSION,
    ProtocolError,
    b64url_decode,
    b64url_encode,
    build_context,
    create_provisioning_envelope,
    decrypt_provisioning_envelope,
    derive_transport_key,
    exchange,
    public_key_bytes,
)


def private(value: int) -> x25519.X25519PrivateKey:
    return x25519.X25519PrivateKey.from_private_bytes(bytes([value]) * 32)


def package() -> dict:
    return {
        "protocol_version": PROTOCOL_VERSION,
        "activation_id": "ACT-ONE",
        "card_id": "CARD-ONE",
        "first_name": "Test",
        "last_name": "User",
        "card_number": "9999000000000042",
        "expiry_month": 12,
        "expiry_year": 2030,
        "card_secret": b64url_encode(bytes(range(32))),
        "cvv_interval_seconds": 60,
        "cvv_digits": 3,
        "unlimited_balance": True,
    }


def test_client_and_server_derive_identical_transport_keys() -> None:
    client_private = private(1)
    server_private = private(2)
    client_public = public_key_bytes(client_private.public_key())
    server_public = public_key_bytes(server_private.public_key())
    context = build_context("ACT-ONE", "CARD-ONE", client_public, server_public)
    salt = bytes(range(32))
    server_key = derive_transport_key(exchange(server_private, client_public), salt, context)
    client_key = derive_transport_key(exchange(client_private, server_public), salt, context)
    assert server_key == client_key


def test_changed_key_pairs_change_transport_keys() -> None:
    server_private = private(2)
    other_server_private = private(3)
    first_client = private(1)
    second_client = private(4)
    salt = bytes(range(32))
    first_context = build_context(
        "ACT", "CARD", public_key_bytes(first_client.public_key()), public_key_bytes(server_private.public_key())
    )
    second_context = build_context(
        "ACT", "CARD", public_key_bytes(second_client.public_key()), public_key_bytes(server_private.public_key())
    )
    third_context = build_context(
        "ACT", "CARD", public_key_bytes(first_client.public_key()), public_key_bytes(other_server_private.public_key())
    )
    first = derive_transport_key(exchange(server_private, public_key_bytes(first_client.public_key())), salt, first_context)
    second = derive_transport_key(exchange(server_private, public_key_bytes(second_client.public_key())), salt, second_context)
    third = derive_transport_key(exchange(other_server_private, public_key_bytes(first_client.public_key())), salt, third_context)
    assert len({first, second, third}) == 3


def test_invalid_public_key_length_and_all_zero_are_rejected() -> None:
    with pytest.raises(ProtocolError):
        exchange(private(1), b"short")
    with pytest.raises(ProtocolError):
        exchange(private(1), bytes(32))


def test_modified_ciphertext_and_aad_fail_authentication() -> None:
    client_private = private(1)
    envelope = create_provisioning_envelope(
        activation_id="ACT-ONE",
        card_id="CARD-ONE",
        client_public_key_raw=public_key_bytes(client_private.public_key()),
        provisioning_package=package(),
        server_ephemeral_private_key=private(2),
        hkdf_salt=bytes(range(32)),
        nonce=bytes(range(12)),
    )
    changed_ciphertext = copy.deepcopy(envelope)
    ciphertext = bytearray(b64url_decode(changed_ciphertext["ciphertext"]))
    ciphertext[0] ^= 1
    changed_ciphertext["ciphertext"] = b64url_encode(bytes(ciphertext))
    with pytest.raises(ProtocolError, match="authentication"):
        decrypt_provisioning_envelope(changed_ciphertext, client_private)

    changed_aad = copy.deepcopy(envelope)
    changed_aad["card_id"] = "CARD-TWO"
    with pytest.raises(ProtocolError, match="authentication"):
        decrypt_provisioning_envelope(changed_aad, client_private)


def test_server_ephemeral_key_is_fresh_for_each_envelope() -> None:
    client_private = private(1)
    args = {
        "activation_id": "ACT-ONE",
        "card_id": "CARD-ONE",
        "client_public_key_raw": public_key_bytes(client_private.public_key()),
        "provisioning_package": package(),
    }
    first = create_provisioning_envelope(**args)
    second = create_provisioning_envelope(**args)
    assert first["server_ephemeral_public_key"] != second["server_ephemeral_public_key"]
    assert first["nonce"] != second["nonce"]
