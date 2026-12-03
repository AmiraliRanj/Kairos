<div align="center">

<!-- Logo placeholder: replace with a project SVG when available. -->
<sub>Logo placeholder · future SVG</sub>

# Kairos

**An educational authentication research project exploring applied cryptography, secure provisioning, and time-dependent codes.**

[Overview](#overview) · [Architecture](#architecture) · [Protocol](#protocol) · [Getting started](#getting-started) · [Documentation](#documentation)

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Cryptography](https://img.shields.io/badge/Cryptography-X25519%20%2B%20HMAC--SHA256-455A64)

</div>

---

## Overview

This branch contains a local-only simulation of a fictional card issuer, virtual card, payment gateway and issuer dashboard. It demonstrates encrypted provisioning and independently calculated, time-dependent security codes. The broader Kairos research direction includes embedded authentication; the ESP32 experiments and later research notes are available on other branches, not in this branch.

**Laboratory prototype:** synthetic data only. This is not a real payment system, a certified security product, standard TOTP, or an implementation of any payment-network product. Do not deploy it publicly or use real cardholder data.

---

## Architecture

The issuer creates a fictional card, random per-card key and one-time activation token. The virtual-card client generates an X25519 key pair locally. The issuer uses an ephemeral key pair, HKDF-SHA256 and ChaCha20-Poly1305 to deliver the encrypted provisioning package. After activation, the issuer and client independently calculate a three-digit HMAC-SHA256 code from their copies of the key and a 60-second slot. The fictional gateway submits a code to the issuer for verification.

The issuer records transaction decisions without submitted codes. Five consecutive invalid attempts trigger a temporary lock; the administrator can revoke a card. See [PRODUCT_SPEC.md](PRODUCT_SPEC.md) for the application flow.

---

## Protocol

The issuer stores a hash of the activation token; the token expires after 10 minutes and is consumed on activation. X25519 establishes key agreement, HKDF derives the transport key and ChaCha20-Poly1305 authenticates the encrypted package and context. X25519 alone does not authenticate a peer; loopback HTTP is not authenticated TLS.

The code is derived from a versioned message, card ID and time slot using HMAC-SHA256 and HOTP-style truncation. The issuer uses constant-time comparison and accepts only its current time slot. This is an OTP-style demonstration, not standard TOTP. See [CRYPTO_PROTOCOL.md](CRYPTO_PROTOCOL.md) and [THREAT_MODEL.md](THREAT_MODEL.md).

### Limitations

- Local SQLite and JSON state contain key material without encryption at rest. Base64 is not encryption; local file access can expose or clone a card.
- The local administration interface has no login or CSRF boundary. Loopback is a deployment constraint, not user authentication.
- A three-digit code has 1,000 possibilities and can be replayed during its current slot. It is not bound to a merchant, amount or order.
- No real payment network, settlement, secure element or production identity verification is implemented.

---

## Getting started

Requires Python 3.11 or later. Use fictional names and demo data only.

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn server:app --host 127.0.0.1 --port 8000
```

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn server:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/admin/cards`, issue a card using fictional names and copy the one-time token. In a second terminal, activate the environment and run:

```text
python client.py activate ACTIVATION_TOKEN
python client.py web
```

Open the virtual card at `http://127.0.0.1:8001`, fictional gateway at `http://127.0.0.1:8000/pay`, and issuer dashboard at `http://127.0.0.1:8000/admin`. To intentionally replace an existing active local card, pass `--replace` to the activation command. `python client.py show` displays the live code in the terminal.

Run the automated tests from the activated environment:

```bash
python -m pytest -q -p no:cacheprovider
```

---

## Documentation

- [Product specification](PRODUCT_SPEC.md) — local experiences and fictional-data rules.
- [Cryptographic protocol](CRYPTO_PROTOCOL.md) — provisioning and code wire formats.
- [Threat model](THREAT_MODEL.md) — assumptions and limitations.

`server.py`, `client.py` and `database.py` implement the local services and persistence; `crypto_protocol.py` and `dynamic_code.py` implement the cryptographic flows. User interfaces are in `templates/` and `static/`, with automated checks in `tests/`.
