from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import client as card_client
import database
from tests.conftest import issue_and_activate
from tests.test_payment import payment_payload


def test_issuer_root_redirects_to_card_administration(issuer):
    response = issuer.get("/", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/admin/cards"


@pytest.mark.parametrize("path", ["/admin", "/admin/cards", "/pay"])
def test_issuer_pages_use_english_left_to_right(issuer, path):
    response = issuer.get(path)
    assert response.status_code == 200
    assert '<html lang="en" dir="ltr">' in response.text


def test_first_status_refresh_and_subsequent_throttling(tmp_path, issuer, monkeypatch):
    _, package, _ = issue_and_activate(issuer)
    path = tmp_path / "state.json"
    card_client.save_state({**package, "status": "active"}, path)
    ticks = [0.0]
    calls = []
    remote_status = ["active"]
    monkeypatch.setattr(card_client.time, "monotonic", lambda: ticks[0])

    def requester(method, url, payload):
        calls.append(url)
        return {"card_id": package["card_id"], "status": remote_status[0]}

    with TestClient(card_client.create_client_app(path, requester)) as browser:
        assert browser.get("/api/card").json()["status"] == "active"
        assert len(calls) == 1  # First request, even at monotonic zero.
        remote_status[0] = "revoked"
        ticks[0] = 1.999
        assert browser.get("/api/card").json()["status"] == "active"
        assert len(calls) == 1
        ticks[0] = 2.0
        assert browser.get("/api/card").json()["status"] == "revoked"
        assert len(calls) == 2
        assert "status revoked" in browser.get("/").text
        assert len(calls) == 2


@pytest.mark.parametrize("code", ["\u06f1\u06f2\u06f3", "\u0661\u0662\u0663", "12a", "1234", "12", "", "123\n", 123])
def test_invalid_cvv_format_is_controlled(issuer, db_path, code):
    issued, package, _ = issue_and_activate(issuer)
    response = issuer.post("/api/pay", json=payment_payload(issued, package, code))
    assert response.status_code == 422
    assert response.json()["reason_code"] == "MALFORMED_REQUEST"
    with database.transaction(db_path) as db:
        assert db.execute("SELECT failed_attempts FROM cards").fetchone()[0] == 0


@pytest.mark.parametrize("code", ["123", "001"])
def test_ascii_cvv_format_reaches_payment_decision(issuer, code):
    issued, package, _ = issue_and_activate(issuer)
    response = issuer.post("/api/pay", json=payment_payload(issued, package, code))
    assert response.status_code == 200
    assert response.json()["reason_code"] in {"APPROVED", "INVALID_DYNAMIC_CVV"}


@pytest.mark.skipif(os.name != "posix", reason="POSIX file modes only; no Windows ACL claim")
def test_database_is_private_before_sqlite_opens_it(tmp_path, monkeypatch):
    path = tmp_path / "issuer.db"
    original = database.sqlite3.connect
    observed = []

    def checked_connect(filename, **kwargs):
        observed.append(stat.S_IMODE(Path(filename).stat().st_mode))
        return original(filename, **kwargs)

    monkeypatch.setattr(database.sqlite3, "connect", checked_connect)
    previous = os.umask(0)
    try:
        database.initialize(path)
        path.chmod(0o644)
        database.connect(path).close()
    finally:
        os.umask(previous)
    assert observed == [0o600, 0o600]


@pytest.mark.skipif(os.name != "posix", reason="POSIX file modes only; no Windows ACL claim")
def test_state_temporary_is_private_before_writing(tmp_path, monkeypatch):
    path = tmp_path / "state.json"
    original = card_client.json.dump
    modes = []

    def checked_dump(value, stream, **kwargs):
        modes.append(stat.S_IMODE(os.fstat(stream.fileno()).st_mode))
        return original(value, stream, **kwargs)

    monkeypatch.setattr(card_client.json, "dump", checked_dump)
    previous = os.umask(0)
    try:
        card_client.save_state({"marker": "old"}, path)
        card_client.save_state({"marker": "new"}, path)
    finally:
        os.umask(previous)
    assert modes == [0o600, 0o600]
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert card_client.load_state(path) == {"marker": "new"}
    assert list(tmp_path.iterdir()) == [path]


def test_failed_atomic_replace_preserves_previous_state(tmp_path, monkeypatch):
    path = tmp_path / "state.json"
    card_client.save_state({"marker": "old"}, path)
    previous = path.read_bytes()

    def fail_replace(self, target):
        raise OSError("simulated replacement failure")

    monkeypatch.setattr(Path, "replace", fail_replace)
    with pytest.raises(OSError, match="replacement failure"):
        card_client.save_state({"marker": "new"}, path)
    assert path.read_bytes() == previous
    assert list(tmp_path.iterdir()) == [path]
