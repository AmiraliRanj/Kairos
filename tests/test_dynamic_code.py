from __future__ import annotations

from dynamic_code import build_message, generate_dynamic_cvv, verify_dynamic_cvv


SECRET = bytes(range(32))
TIMESTAMP = 1_700_000_040


def test_fixed_vector_and_versioned_binary_message() -> None:
    assert build_message("CARD-TEST", 28_333_334).hex() == "646376762d763100434152442d54455354000000000001b05516"
    assert generate_dynamic_cvv(SECRET, "CARD-TEST", timestamp=TIMESTAMP) == "224"


def test_client_and_issuer_match_and_current_slot_verifies() -> None:
    client_code = generate_dynamic_cvv(SECRET, "CARD-TEST", timestamp=TIMESTAMP)
    issuer_code = generate_dynamic_cvv(SECRET, "CARD-TEST", timestamp=TIMESTAMP)
    assert client_code == issuer_code
    assert verify_dynamic_cvv(client_code, SECRET, "CARD-TEST", timestamp=TIMESTAMP)
    assert not verify_dynamic_cvv("999" if client_code != "999" else "998", SECRET, "CARD-TEST", timestamp=TIMESTAMP)


def test_secret_card_and_slot_each_affect_output() -> None:
    baseline = generate_dynamic_cvv(SECRET, "CARD-TEST", timestamp=TIMESTAMP, digits=8)
    assert generate_dynamic_cvv(bytes(reversed(SECRET)), "CARD-TEST", timestamp=TIMESTAMP, digits=8) != baseline
    assert generate_dynamic_cvv(SECRET, "CARD-OTHER", timestamp=TIMESTAMP, digits=8) != baseline
    assert generate_dynamic_cvv(SECRET, "CARD-TEST", timestamp=TIMESTAMP + 60, digits=8) != baseline


def test_leading_zeroes_are_preserved() -> None:
    code = generate_dynamic_cvv(SECRET, "CARD-TEST", timestamp=120)
    assert code == "097"
    assert len(code) == 3
