# Dynamic-code compatibility contract v1

This is an implementation-neutral transcription of the existing dynamic-code
section of `CRYPTO_PROTOCOL.md`, with executable fixtures. It does not define
firmware, an RTC driver, a provisioning channel, or a new activation protocol.
`dynamic_code.py` remains the executable reference; the existing `224` vector
and the current-slot-only issuer behavior are unchanged.

## Inputs and bytes

- `card_secret`: exactly 32 bytes. Hex in the fixture file represents bytes,
  not the ASCII hex characters. All fixture keys are public synthetic data.
- `card_id`: nonempty Unicode text, with no U+0000. Encode exactly as UTF-8,
  without a BOM, normalization, case changes, or a C-string terminator.
- `timestamp_unix_seconds`: nonnegative whole POSIX/Unix seconds since
  1970-01-01 00:00:00 UTC. No local timezone offset and no leap-second counter.
  Convert any higher-resolution clock to whole Unix seconds before use.
- `slot = floor(timestamp_unix_seconds / 60)` using integer arithmetic.
  The slot must fit an unsigned 64-bit integer. Do not use a signed 32-bit
  timestamp or truncate the slot to 32 bits. This contract does not add clock
  synchronization or define how a future device obtains trusted time.

Build this exact byte string:

```text
64 63 76 76 2d 76 31 00 || UTF8(card_id) || 00 || uint64_be(slot)
```

The first seven bytes are ASCII `dcvv-v1`; each `00` separator is one byte.
The final slot is exactly eight bytes, most significant byte first, including
all leading zero bytes. It is neither decimal text nor little-endian data.

## Calculation and verification

1. Compute the 32-byte HMAC-SHA256 digest using `card_secret` and the message.
2. Set `offset = digest[31] & 0x0f` (zero-based indexing).
3. Interpret `digest[offset:offset+4]` as an unsigned big-endian 32-bit integer.
4. Clear its sign bit with `& 0x7fffffff`.
5. Compute the remainder modulo 1000.
6. Format exactly three ASCII decimal characters, left-padding with `0`.
   A C implementation may need four bytes of storage including its terminator;
   that terminator is not part of the code.

Issuer verification recomputes at the issuer's current timestamp and compares
in constant time. No previous or next slot is accepted as an extra window.
The accepted HTTP input is exactly three ASCII digits; Persian/Arabic digits
are rejected without normalization. Three-digit collisions across slots or
cards are possible; a recomputation does not guarantee different visible digits.

## Portable fixtures

`dynamic_code_vectors.json` is UTF-8 JSON. `expected_code` is a string to retain
leading zeroes; numeric timestamps/slots in these fixtures are exactly
representable as JSON integers even in a JavaScript reader. Implementations
must still support the full eight-byte slot encoding. The fixtures cover the
known `224` result, `097`, rollover, another card ID, UTF-8, another key, the
Unix epoch, and a slot larger than uint32.

From the repository root, using its activated Python environment:

```text
python -B scripts/generate_compatibility_vectors.py
python -B -m pytest -q -p no:cacheprovider tests/test_compatibility.py
```

The generator calls the existing Python implementation. Tests compare the
checked-in document against regeneration and pin the original known answers.
Changes to fixture outputs require protocol review; regeneration is not a way
to approve an algorithm change.

## Future architecture boundary

QR/bootstrap identity plus BLE local provisioning and authenticated secure key
establishment is the intended direction for a separate design milestone.
USB/serial provisioning is not an approved final design. This document neither
implements nor selects a transport, pairing protocol, or device trust mechanism.
