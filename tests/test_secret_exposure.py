from __future__ import annotations

import json

from fastapi.testclient import TestClient

from client import create_client_app
from crypto_protocol import b64url_decode, b64url_encode, private_key_bytes
from tests.conftest import issue_and_activate


def test_admin_and_payment_html_have_no_sensitive_values_or_fields(issuer, db_path) -> None:
    issued, package, private_key = issue_and_activate(issuer)
    sensitive_values = [package["card_secret"], b64url_encode(private_key_bytes(private_key))]
    for path in ("/admin", "/admin/cards", "/pay"):
        response = issuer.get(path)
        assert response.status_code == 200
        lowered = response.text.lower()
        assert "card_secret" not in lowered
        assert "client_private_key" not in lowered
        assert all(value not in response.text for value in sensitive_values)
    assert issued["card_number"] not in issuer.get("/admin").text


def test_client_browser_receives_only_safe_card_view_and_refreshes_revocation(tmp_path, issuer) -> None:
    _, package, private_key = issue_and_activate(issuer)
    state_path = tmp_path / "client_data" / "card_state.json"
    state_path.parent.mkdir()
    state = {
        **package,
        "client_private_key": b64url_encode(private_key_bytes(private_key)),
        "status": "active",
        "activated_at": 1_700_000_040,
    }
    state_path.write_text(json.dumps(state), encoding="utf-8")

    def revoked_status(method: str, url: str, payload: dict | None = None) -> dict:
        assert method == "GET" and payload is None
        return {
            "card_id": package["card_id"],
            "status": "revoked",
            "failed_attempts": 0,
            "locked_until": 0,
        }

    app = create_client_app(state_path, status_requester=revoked_status)
    with TestClient(app) as client:
        browser_json = client.get("/api/card")
        browser_html = client.get("/")
    assert browser_json.status_code == 200 and browser_html.status_code == 200
    sensitive_values = [package["card_secret"], state["client_private_key"]]
    for content in (browser_json.text, browser_html.text):
        lowered = content.lower()
        assert "card_secret" not in lowered
        assert "client_private_key" not in lowered
        assert all(value not in content for value in sensitive_values)
    assert browser_json.json()["dynamic_cvv"].isdigit()
    assert len(browser_json.json()["dynamic_cvv"]) == 3
    assert browser_json.json()["status"] == "revoked"
    assert "status revoked" in browser_html.text
    assert "This card has been revoked by the issuer" in browser_html.text


def test_client_does_not_fetch_current_code_from_issuer_source() -> None:
    source = open("client.py", encoding="utf-8").read()
    assert "/api/pay" not in source
    assert "/api/cvv" not in source
    assert "/verify" not in source
