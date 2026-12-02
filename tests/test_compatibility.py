from __future__ import annotations

import json
from pathlib import Path

import pytest

from dynamic_code import build_message, generate_dynamic_cvv, seconds_remaining, time_slot, verify_dynamic_cvv
from scripts.generate_compatibility_vectors import vector_document


DOCUMENT = json.loads((Path(__file__).resolve().parents[1] / "docs" / "dynamic_code_vectors.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("vector", DOCUMENT["vectors"], ids=lambda value: value["name"])
def test_portable_vector(vector):
    key = bytes.fromhex(vector["card_secret_hex"])
    card_id = vector["card_id"]
    timestamp = vector["timestamp_unix_seconds"]
    slot = time_slot(timestamp)
    assert slot == vector["expected_slot"]
    assert build_message(card_id, slot).hex() == vector["expected_message_hex"]
    assert generate_dynamic_cvv(key, card_id, timestamp=timestamp) == vector["expected_code"]
    assert verify_dynamic_cvv(vector["expected_code"], key, card_id, timestamp=timestamp)


def test_vectors_are_reproducible_and_preserve_known_answers():
    assert DOCUMENT == vector_document()
    indexed = {vector["name"]: vector for vector in DOCUMENT["vectors"]}
    assert indexed["known-224"]["expected_code"] == "224"
    assert indexed["leading-zero"]["expected_code"] == "097"


def test_rollover_preserves_current_slot_only():
    key = bytes(range(32))
    before, after = 1700000039, 1700000040
    old = generate_dynamic_cvv(key, "CARD-TEST", timestamp=before)
    new = generate_dynamic_cvv(key, "CARD-TEST", timestamp=after)
    assert old != new  # This selected fixture has no three-digit collision.
    assert not verify_dynamic_cvv(old, key, "CARD-TEST", timestamp=after)
    assert not verify_dynamic_cvv(new, key, "CARD-TEST", timestamp=before)
    assert seconds_remaining(before) == 1
    assert seconds_remaining(after) == 60
