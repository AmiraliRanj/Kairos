# Cryptographic Protocol v1

## Goals

- The server controls card issuance.
- A random per-card HMAC secret reaches the intended local client without
  appearing as plaintext in the activation API.
- The client private key never leaves the client.
- The server and client retain identical card secrets after activation.
- The dynamic CVV is deterministic for the card and issuer, but unpredictable
  to an observer without the card secret.

## Non-goals

- Replacing TLS
- Production-grade remote enrollment
- Secure-element behavior
- Protection from malware with full access to the local machine
- Real payment-network compatibility
- Post-quantum security

## Suite

```text
KEX:  X25519
KDF:  HKDF-SHA256
AEAD: ChaCha20-Poly1305
CVV:  HMAC-SHA256 with HOTP-style truncation
```

Use the Python `cryptography` package.

## Encodings

- binary fields in JSON: unpadded base64url
- X25519 public key: exactly 32 raw bytes
- card secret: exactly 32 random bytes
- HKDF salt: 32 random bytes
- ChaCha20-Poly1305 nonce: 12 random bytes
- timestamps: integer Unix seconds
- integer time slot in CVV message: unsigned 64-bit big-endian

Reject malformed lengths before invoking cryptographic operations.

## Card issuance

The server creates:

```text
card_id          = random opaque identifier
card_number      = unique fictional 9999-prefixed number
expiry           = server-selected
card_secret      = 32 random bytes
activation_token = 32 random bytes, base64url
activation_id    = random opaque identifier
```

Store:

```text
token_hash = SHA256(raw_activation_token)
```

Never store the raw token.

## Activation request

```json
{
  "protocol_version": "dcvv-provision-v1",
  "activation_token": "<base64url>",
  "client_public_key": "<base64url 32 bytes>"
}
```

## Server processing

1. Decode and validate request.
2. Hash the supplied activation token.
3. Locate an unexpired, unconsumed token using constant-time comparison where
   applicable.
4. Atomically reserve the activation record.
5. Load the issuer card record and its random card secret.
6. Generate fresh ephemeral X25519 key pair.
7. Exchange with client public key.
8. Reject all-zero shared secret.
9. Generate random HKDF salt.
10. Build context and AAD.
11. Derive transport key.
12. Serialize and encrypt provisioning package.
13. Consume token and activate card in the same transaction.
14. Return envelope.
15. Drop ephemeral private-key references.

## Context

Canonical byte encoding:

```text
context =
    "dcvv-provision-v1" || 0x00 ||
    activation_id_utf8 || 0x00 ||
    card_id_utf8 || 0x00 ||
    client_public_key_raw || 0x00 ||
    server_ephemeral_public_key_raw
```

HKDF:

```text
transport_key = HKDF-SHA256(
    ikm    = ecdh_shared_secret,
    salt   = random_32_bytes,
    info   = context,
    length = 32
)
```

Do not reuse the raw ECDH output directly.

## Provisioning plaintext

Canonical JSON, UTF-8:

```json
{
  "protocol_version": "dcvv-provision-v1",
  "activation_id": "ACT-...",
  "card_id": "CARD-...",
  "first_name": "TEST",
  "last_name": "USER",
  "card_number": "9999...",
  "expiry_month": 12,
  "expiry_year": 2030,
  "card_secret": "<base64url 32 bytes>",
  "cvv_interval_seconds": 60,
  "cvv_digits": 3,
  "unlimited_balance": true
}
```

During transport, the plaintext object exists in server memory before encryption
and client memory after decryption; it must never be an unencrypted API payload.
Version 1 also persists its secret fields locally in JSON/SQLite without at-rest
encryption. Base64 storage is not encryption. POSIX file permissions are 0600;
equivalent Windows ACL hardening is not implemented.

## Authenticated additional data

Use the same versioned context as AAD:

```text
aad = context
```

This binds ciphertext to:

- protocol version
- activation
- card
- client key
- server ephemeral key

## Activation response

```json
{
  "protocol_version": "dcvv-provision-v1",
  "activation_id": "...",
  "card_id": "...",
  "server_ephemeral_public_key": "<base64url 32 bytes>",
  "hkdf_salt": "<base64url 32 bytes>",
  "nonce": "<base64url 12 bytes>",
  "ciphertext": "<base64url>"
}
```

No plaintext card fields are required in the response except routing values
already bound in AAD. The response must never include `card_secret`.

## Client processing

1. Decode and length-check envelope fields.
2. Exchange client private key with server ephemeral public key.
3. Reject all-zero shared secret.
4. reconstruct context and AAD exactly
5. derive transport key with HKDF
6. decrypt with ChaCha20-Poly1305
7. parse JSON
8. validate version, card ID, activation ID, secret length, interval, and digits
9. persist card package internally
10. erase temporary plaintext and transport-key references where practical

## Dynamic CVV

Canonical message:

```text
message =
    "dcvv-v1" || 0x00 ||
    card_id_utf8 || 0x00 ||
    uint64_be(floor(unix_timestamp / interval_seconds))
```

Calculation:

```text
digest  = HMAC-SHA256(card_secret, message)
offset  = digest[-1] & 0x0f
binary  = uint32_be(digest[offset:offset+4]) & 0x7fffffff
code    = decimal(binary mod 10^digits), left-padded with zeroes
```

The issuer and client call the same pure function with their separately stored
copies of the secret.

## Verification

Version 1 accepts only the current time slot.

Payment input must be exactly three ASCII digits `[0-9]`; reject other scripts
and malformed values before comparison, without digit normalization. Portable
fixtures for this unchanged calculation are in `docs/dynamic_code_vectors.json`,
with byte-level interpretation in `docs/EMBEDDED_COMPATIBILITY.md`.

Use:

```python
hmac.compare_digest(submitted_code, expected_code)
```

Never log the submitted or expected CVV.

## Key lifecycle

- client X25519 private key remains client-local
- server X25519 private key is ephemeral per activation
- transport key exists only during activation
- card secret persists for card lifetime on client and issuer
- the raw activation token is never stored by the issuer; successful activation
  marks its retained hash record consumed (browser/CLI copies are not erased)
- revocation stops payment but does not attempt to remotely erase client data

## Important limitation

ECDH provides key agreement, not identity authentication by itself. This local
lab relies on loopback-only networking plus the one-time activation token.
A remote production design would also require authenticated TLS and a formal
device-attestation or server-authentication design.
