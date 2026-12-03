---
name: dynamic-cvv-dh-simulation
description: Build, test, review, debug, or document this repository's local fictional card issuer, X25519 Diffie-Hellman activation, HKDF and ChaCha20-Poly1305 provisioning, HMAC-SHA256 dynamic CVV, virtual card UI, payment gateway, issuer dashboard, lockout, and revocation. Use only for this local educational simulation, never for real payment cards or external systems.
---

# Dynamic CVV DH Simulation

## Begin every task

Read:

- `AGENTS.md`
- `PRODUCT_SPEC.md`
- `CRYPTO_PROTOCOL.md`
- `THREAT_MODEL.md`
- relevant source and tests

Then:

1. inspect repository status and current implementation
2. run existing tests
3. identify the smallest complete vertical slice
4. implement it
5. run affected tests
6. run the full suite
7. report concrete results in Persian

## Preserve the protocol boundary

The issuer creates the card and `card_secret`.

The client creates only its X25519 key pair.

During activation:

- client sends only activation token and public key
- server uses a fresh ephemeral X25519 private key
- both derive an ECDH shared secret
- both pass it through HKDF-SHA256
- server encrypts the random card secret inside a ChaCha20-Poly1305 package
- client decrypts locally
- no API returns card secret in plaintext

After activation:

- client generates CVV locally
- issuer generates expected CVV independently
- client never requests the current code from issuer

## Cryptographic review checklist

Reject implementations that:

- implement X25519 arithmetic manually
- reuse a server ephemeral private key across activations
- use raw ECDH output directly as an AEAD or HMAC key
- omit HKDF context binding
- reuse a ChaCha20-Poly1305 nonce with the same key
- omit authenticated additional data
- accept malformed public-key lengths
- accept an all-zero shared secret
- return card secret in JSON
- log private keys, card secrets, CVVs, or activation tokens
- store activation tokens in plaintext
- allow token reuse
- perform dynamic CVV generation in browser JavaScript
- fetch the current CVV from issuer

Use `cryptography` primitives, not custom crypto.

## Dynamic CVV review checklist

- versioned binary message
- card ID included
- uint64 big-endian time slot
- HMAC-SHA256
- HOTP-style truncation
- sign bit cleared
- modulo `10 ** digits`
- leading zeroes
- current slot only in version 1
- `hmac.compare_digest`
- no CVV logging or persistence

## Product review checklist

- issuer generates many cards
- first and last name input only
- fictional `9999` card-number space
- server-generated expiry
- unlimited demo balance
- activation screen
- customer card UI
- payment UI
- admin dashboard
- lockout and revocation
- English, left-to-right UI
- local-lab labels
- no real bank branding
- loopback-only services

## Required test approach

Prefer deterministic unit tests for cryptography and isolated HTTP tests for
application behavior.

Use fixed private-key bytes and fixed timestamps only in tests. Production
paths must use secure randomness.

Run:

```powershell
python -m compileall -q .
python -m pytest -q
```

Before declaring completion, inspect:

```powershell
git status --short
git diff --check
```

## Response format

After changes, report:

- what now works
- files changed
- commands run
- exact test result
- security properties preserved
- one remaining limitation

Never claim production security or payment-network compatibility.
