from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit

import pytest

from client import activate, load_state
from database import connect


def issuer_requester(issuer):
    def request(method: str, url: str, payload: dict | None = None) -> dict:
        response = issuer.request(method, urlsplit(url).path, json=payload)
        if response.status_code >= 400:
            raise RuntimeError("issuer rejected request")
        return response.json()

    return request


def issue(issuer, suffix: str) -> dict:
    response = issuer.post(
        "/api/cards",
        json={"first_name": "Client", "last_name": suffix, "validity_years": 3},
    )
    assert response.status_code == 201
    return response.json()


def test_revoked_card_is_automatically_replaced_but_active_card_needs_confirmation(
    issuer, db_path: Path, tmp_path: Path
) -> None:
    requester = issuer_requester(issuer)
    state_path = tmp_path / "client_data" / "card_state.json"
    first = issue(issuer, "First")
    activate(first["activation_token"], state_path=state_path, requester=requester)
    assert load_state(state_path)["card_id"] == first["card_id"]

    second = issue(issuer, "Second")
    with pytest.raises(RuntimeError, match="--replace"):
        activate(second["activation_token"], state_path=state_path, requester=requester)
    db = connect(db_path)
    try:
        second_activation = db.execute(
            "SELECT consumed_at FROM activation_tokens WHERE card_id = ?", (second["card_id"],)
        ).fetchone()
    finally:
        db.close()
    assert second_activation["consumed_at"] is None

    revoked = issuer.post(f"/admin/cards/{first['card_id']}/revoke", follow_redirects=False)
    assert revoked.status_code == 303
    activate(second["activation_token"], state_path=state_path, requester=requester)
    replaced_state = load_state(state_path)
    assert replaced_state["card_id"] == second["card_id"]
    assert replaced_state["status"] == "active"
    assert replaced_state["issuer_url"] == "http://127.0.0.1:8000"

    third = issue(issuer, "Third")
    activate(
        third["activation_token"],
        state_path=state_path,
        requester=requester,
        replace_existing=True,
    )
    assert load_state(state_path)["card_id"] == third["card_id"]


def test_safe_status_endpoint_reports_revocation_without_card_details(issuer) -> None:
    issued = issue(issuer, "Status")
    before = issuer.get(f"/api/cards/{issued['card_id']}/status")
    assert before.status_code == 200
    assert before.json()["status"] == "pending_activation"
    assert set(before.json()) == {"card_id", "status", "failed_attempts", "locked_until"}
    issuer.post(f"/admin/cards/{issued['card_id']}/revoke", follow_redirects=False)
    after = issuer.get(f"/api/cards/{issued['card_id']}/status")
    assert after.json()["status"] == "revoked"
    assert issued["card_number"] not in after.text
    assert issued["activation_token"] not in after.text
