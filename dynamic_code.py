from __future__ import annotations

import hashlib
import hmac
import struct
import time


CVV_VERSION = b"dcvv-v1"
DEFAULT_INTERVAL_SECONDS = 60
DEFAULT_DIGITS = 3


def time_slot(timestamp: int | float | None = None, interval_seconds: int = DEFAULT_INTERVAL_SECONDS) -> int:
    if interval_seconds <= 0:
        raise ValueError("interval_seconds must be positive")
    current = time.time() if timestamp is None else timestamp
    slot = int(current) // interval_seconds
    if slot < 0 or slot > 0xFFFFFFFFFFFFFFFF:
        raise ValueError("time slot is outside uint64 range")
    return slot


def build_message(card_id: str, slot: int) -> bytes:
    if not card_id or "\x00" in card_id:
        raise ValueError("card_id must be non-empty and contain no NUL")
    if slot < 0 or slot > 0xFFFFFFFFFFFFFFFF:
        raise ValueError("slot is outside uint64 range")
    return CVV_VERSION + b"\x00" + card_id.encode("utf-8") + b"\x00" + struct.pack(">Q", slot)


def generate_dynamic_cvv(
    card_secret: bytes,
    card_id: str,
    *,
    timestamp: int | float | None = None,
    interval_seconds: int = DEFAULT_INTERVAL_SECONDS,
    digits: int = DEFAULT_DIGITS,
) -> str:
    if len(card_secret) != 32:
        raise ValueError("card_secret must be exactly 32 bytes")
    if digits < 1 or digits > 10:
        raise ValueError("digits must be between 1 and 10")
    slot = time_slot(timestamp, interval_seconds)
    digest = hmac.new(card_secret, build_message(card_id, slot), hashlib.sha256).digest()
    offset = digest[-1] & 0x0F
    truncated = int.from_bytes(digest[offset : offset + 4], "big") & 0x7FFFFFFF
    return str(truncated % (10**digits)).zfill(digits)


def verify_dynamic_cvv(
    submitted_cvv: str,
    card_secret: bytes,
    card_id: str,
    *,
    timestamp: int | float | None = None,
    interval_seconds: int = DEFAULT_INTERVAL_SECONDS,
    digits: int = DEFAULT_DIGITS,
) -> bool:
    if not isinstance(submitted_cvv, str):
        return False
    expected = generate_dynamic_cvv(
        card_secret,
        card_id,
        timestamp=timestamp,
        interval_seconds=interval_seconds,
        digits=digits,
    )
    return hmac.compare_digest(submitted_cvv, expected)


def seconds_remaining(timestamp: int | float | None = None, interval_seconds: int = DEFAULT_INTERVAL_SECONDS) -> int:
    if interval_seconds <= 0:
        raise ValueError("interval_seconds must be positive")
    current = int(time.time() if timestamp is None else timestamp)
    return interval_seconds - (current % interval_seconds)
