from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives.asymmetric import x25519
from fastapi.testclient import TestClient

from crypto_protocol import PROTOCOL_VERSION, b64url_encode, decrypt_provisioning_envelope, public_key_bytes
from server import create_app


@dataclass
class Clock:
    value: int = 1_700_000_040

    def __call__(self) -> int:
        return self.value


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "cards-test.db"


@pytest.fixture
def issuer(db_path: Path, clock: Clock):
    app = create_app(db_path, clock)
    with TestClient(app) as client:
        yield client


def issue_and_activate(client: TestClient) -> tuple[dict[str, Any], dict[str, Any], x25519.X25519PrivateKey]:
    issued_response = client.post(
        "/api/cards",
        json={"first_name": "Test", "last_name": "User", "validity_years": 3},
    )
    assert issued_response.status_code == 201
    issued = issued_response.json()
    private_key = x25519.X25519PrivateKey.generate()
    activated_response = client.post(
        "/api/activate",
        json={
            "protocol_version": PROTOCOL_VERSION,
            "activation_token": issued["activation_token"],
            "client_public_key": b64url_encode(public_key_bytes(private_key.public_key())),
        },
    )
    assert activated_response.status_code == 200, activated_response.text
    package = decrypt_provisioning_envelope(activated_response.json(), private_key)
    return issued, package, private_key
