"""Regenerate public synthetic fixtures using the existing Python CVV implementation."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dynamic_code import build_message, generate_dynamic_cvv, time_slot


def vector_document() -> dict:
    ascending = bytes(range(32))
    cases = [
        ("known-224", ascending, "CARD-TEST", 1700000040),
        ("leading-zero", ascending, "CARD-TEST", 120),
        ("before-rollover", ascending, "CARD-TEST", 1700000039),
        ("after-rollover", ascending, "CARD-TEST", 1700000040),
        ("same-slot-last-second", ascending, "CARD-TEST", 1700000099),
        ("other-card", ascending, "CARD-OTHER", 1700000040),
        ("utf8-card", ascending, "CARD-\u0622\u0632\u0645\u0627\u06cc\u0634", 1700000040),
        ("other-key", bytes(reversed(ascending)), "CARD-TEST", 1700000040),
        ("epoch-zero", bytes(32), "CARD-EPOCH", 0),
        ("slot-over-uint32", ascending, "CARD-TEST", 4294967296 * 60),
    ]
    vectors = []
    for name, key, card_id, timestamp in cases:
        slot = time_slot(timestamp)
        vectors.append({
            "name": name,
            "card_secret_hex": key.hex(),
            "card_id": card_id,
            "timestamp_unix_seconds": timestamp,
            "expected_slot": slot,
            "expected_message_hex": build_message(card_id, slot).hex(),
            "expected_code": generate_dynamic_cvv(key, card_id, timestamp=timestamp),
        })
    return {
        "schema_version": 1,
        "purpose": "Public synthetic test keys only; never provision these fixtures as runtime cards.",
        "contract": "dcvv-v1",
        "interval_seconds": 60,
        "digits": 3,
        "vectors": vectors,
    }


if __name__ == "__main__":
    destination = ROOT / "docs" / "dynamic_code_vectors.json"
    destination.write_text(json.dumps(vector_document(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Updated docs/dynamic_code_vectors.json (public synthetic fixtures).")
