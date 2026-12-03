<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/kairos-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/kairos.svg">
  <img alt="Kairos logo" src="assets/kairos.svg" width="150">
</picture>

# Kairos

**An embedded authentication architecture integrating applied cryptography, secure communication protocols, and time-based one-time password generation.**

Research and engineering at the intersection of embedded systems, cryptography, and dynamic authentication.

[Overview](#overview) · [Architecture](#architecture) · [Protocol](#protocol) · [Hardware](#hardware) · [Simulation](#simulation) · [Documentation](#documentation)

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![ESP32](https://img.shields.io/badge/ESP32-Prototype-E7352C?logo=espressif&logoColor=white)
![Simulation](https://img.shields.io/badge/Simulation-Wokwi-5B6770)
![Cryptography](https://img.shields.io/badge/Cryptography-X25519%20%2B%20HMAC--SHA256-455A64)

</div>

---

## Overview

Kairos explores how embedded devices and software systems can provision key material, generate time-dependent codes, and verify those codes independently. The broader research direction includes embedded authenticators and secure device communication; the current implementations are **local educational prototypes**, not a complete general-purpose authenticator.

The current work includes a local software simulation and a separate ESP32/Wokwi experiment. Dynamic card security is one potential application of the wider direction. The existing three-digit, time-based codes are **OTP-style demonstrations, not standard TOTP implementations**.

> **Scope:** Use synthetic data only. Kairos is not a real payment system, a certified security product, or an implementation of EMV, IDEMIA Motion Code, or Visa dCVV2. Do not deploy the applications publicly or use real cardholder data or authenticator keys.

### Research objectives

- Study the boundary between key provisioning, local code generation, and independent verification.
- Explore hardware–software integration, clock behavior, and constrained-device interfaces.
- Evaluate authentication lifecycle and communication designs using documented assumptions and reproducible tests.
- Investigate wireless authenticator provisioning and standard TOTP interoperability as **future research**, not existing functionality.

---

## Architecture

Two prototypes share a research theme but **do not share a protocol or keys**:

```mermaid
flowchart LR
    subgraph software["Local software simulation · 60-second slots"]
        issuer["Fictional issuer"] -->|"X25519 + HKDF + AEAD provisioning"| card["Virtual card client"]
        card -->|"User enters displayed code"| gateway["Fictional gateway"]
        gateway -->|"Issuer verifies independently"| issuer
    end
    subgraph embedded["Independent Wokwi experiment · 30-second slots"]
        rtc["DS1307 RTC"] --> esp["ESP32"]
        esp --> oled["SSD1306 OLED"]
        oled -. "Manual code entry" .-> validator["Separate local validator"]
    end
```

The software issuer manages fictional card records, activation, payment decisions, lockout, and revocation. The Wokwi firmware uses a **public synthetic test key**; it does not provision from or communicate with the software issuer. The separate Wokwi validator is an experiment with in-memory state. The software is in this branch; the embedded experiment is maintained on [its prototype branch](https://github.com/AmiraliRanj/Kairos/tree/esp32-prototype/experiments/kairos-wokwi).

---

## Protocol

### Software provisioning

The issuer creates a random per-card secret and a short-lived, one-time activation token. The client generates an X25519 key pair locally; the issuer uses a fresh ephemeral X25519 key pair for activation. Both derive a transport key with HKDF-SHA256, and the issuer encrypts the provisioning package using ChaCha20-Poly1305 with context-bound authenticated data. The client decrypts it locally.

X25519 establishes key agreement; it does not authenticate a peer by itself. This local simulation is not an authenticated remote enrollment protocol or a replacement for TLS. See the [wire-format specification](CRYPTO_PROTOCOL.md) and [threat model](THREAT_MODEL.md).

### Time-dependent code generation

In the software prototype, the issuer and virtual card use separate copies of the issuer-generated secret with HMAC-SHA256, the card identifier, and a 60-second time slot. HOTP-style truncation produces a zero-padded three-digit code; verification uses constant-time comparison and accepts only the current slot. The Wokwi experiment has its own versioned message and 30-second slot, so its outputs are **not interchangeable** with the software prototype.

The software code may be replayed within its current slot. The separate Wokwi validator accepts a slot once, but its replay and lockout state is lost when the process restarts. A three-digit code has only 1,000 possible values; rate limiting and other controls remain essential even in an experiment.

---

## Hardware

The simulated embedded prototype uses an ESP32 DevKit C v4, a DS1307 real-time clock, an SSD1306 OLED, and a button. It generates a code locally, displays a countdown, and includes a fixed-vector self-test. Its public synthetic key and fixed Tehran clock adjustment are **laboratory choices**, not device provisioning or a general clock-synchronization design.

| Artifact | Status |
| --- | --- |
| [Wokwi circuit and firmware](https://github.com/AmiraliRanj/Kairos/blob/esp32-prototype/experiments/kairos-wokwi/README.md) | Simulated prototype; self-test and display previously observed |
| [Local experiment validator](https://github.com/AmiraliRanj/Kairos/blob/esp32-prototype/experiments/kairos-validator/README.md) | Separate validator for the Wokwi contract and public key |
| [OLED card presentation](https://github.com/AmiraliRanj/Kairos/blob/codex/kairos-card-view/experiments/kairos-card-view/README.md) | Presentation variant; execution and hidden components have not been verified in Wokwi |
| [Hardware compatibility reference](https://github.com/AmiraliRanj/Kairos/blob/esp32-prototype/docs/ESP32_PROTOTYPE_REFERENCE.md) | Proposed DS3231-based device for the software contract; not an implemented device |

No physical card, secure element, hardware key provisioning, Wi-Fi or BLE provisioning, or authenticated clock synchronization is implemented. An ESP32 or simulator should not be treated as secure hardware.

---

## Simulation

The local Python application includes issuer administration, a virtual-card client, a fictional payment gateway, and a transaction dashboard. It is designed to bind to loopback addresses only; it has no connection to real banks, payment providers, or settlement networks.

The independent Wokwi experiment uses a simulated ESP32 and peripherals. Its validator records no submitted codes, accepts one code per slot in memory, and temporarily locks after repeated failures. Manual observations and their limits are recorded in [test results](https://github.com/AmiraliRanj/Kairos/blob/esp32-prototype/experiments/kairos-validator/TEST_RESULTS.md); they do not verify the separate OLED presentation variant.

### Security and operational boundaries

- Provisioning encrypts the package in transit, but local SQLite and JSON state are **not encrypted at rest**. Base64 is encoding, not encryption.
- Local file permissions and access matter; local file access can expose or clone a card. Windows ACL hardening is not implemented.
- The local admin has no login or CSRF boundary. Loopback HTTP is not authenticated TLS.
- A captured software code can be replayed in its current slot. It is not bound to a merchant, amount, or order.
- The Wokwi clock adjustment depends on the observed local environment; simulation slowdown or a different timezone can cause drift.

See [THREAT_MODEL.md](THREAT_MODEL.md) for the full limitations and assumptions.

---

## Getting started

**Requirements:** Python 3.11 or later. Run only on a trusted local machine using fictional names and demo data.

### macOS / Linux

From the repository root, create an environment and start the issuer:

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

Open `http://127.0.0.1:8000/admin/cards`, issue a fictional card, and copy the one-time activation token. In a **second terminal**, activate the same environment and run:

```text
python client.py activate ACTIVATION_TOKEN
python client.py web
```

| Local interface | Address |
| --- | --- |
| Virtual card | `http://127.0.0.1:8001` |
| Fictional checkout | `http://127.0.0.1:8000/pay` |
| Issuer dashboard | `http://127.0.0.1:8000/admin` |
| Card administration | `http://127.0.0.1:8000/admin/cards` |

An existing active local card is replaced only when `--replace` is explicitly added to activation. The prior state is retained if activation or decryption fails. `python client.py show` displays the live code in the terminal.

To run the automated tests from the activated environment:

```bash
python -m pytest -q -p no:cacheprovider
```

For the separate ESP32 simulator and validator, follow the [Wokwi setup](https://github.com/AmiraliRanj/Kairos/blob/esp32-prototype/experiments/kairos-wokwi/README.md) and [validator instructions](https://github.com/AmiraliRanj/Kairos/blob/esp32-prototype/experiments/kairos-validator/README.md).

---

## Repository structure

```text
├── server.py, client.py       Local issuer and virtual-card client
├── crypto_protocol.py          X25519 provisioning and authenticated encryption
├── dynamic_code.py             Software dynamic-code calculation
├── database.py                 Local SQLite persistence
├── templates/, static/         Fictional local interfaces
└── tests/                      Cryptographic and application tests
```

The [ESP32 prototype branch](https://github.com/AmiraliRanj/Kairos/tree/esp32-prototype) contains `experiments/` and `docs/` for the separate embedded work.

---

## Documentation

| Document | Purpose |
| --- | --- |
| [Cryptographic protocol](CRYPTO_PROTOCOL.md) | Authoritative software provisioning and code format |
| [Threat model](THREAT_MODEL.md) | Assets, assumptions, threats, and explicit limitations |
| [Compatibility contract and vectors](https://github.com/AmiraliRanj/Kairos/blob/esp32-prototype/docs/EMBEDDED_COMPATIBILITY.md) | Portable software-code contract and public synthetic fixtures |
| [Kairos specification draft](https://github.com/AmiraliRanj/Kairos/blob/codex/kairos-card-view/docs/KAIROS_SPEC_V1_FA.md) | Proposed scope, open decisions, and acceptance criteria |
| [Project history](https://github.com/AmiraliRanj/Kairos/blob/esp32-prototype/docs/PROJECT_HISTORY_FA.md) | Implemented stages and recorded observations |
| [Wireless authenticator research](https://github.com/AmiraliRanj/Kairos/blob/esp32-prototype/docs/WIRELESS_AUTHENTICATOR_FA.md) | Proposed provisioning and interception research; not implemented |

---

## Roadmap

The following are research directions, not completed features:

- Define authenticated device provisioning, lifecycle, recovery, and key-storage boundaries.
- Investigate clock synchronization and failure handling across embedded and software components.
- Assess standard TOTP interoperability against published test vectors in a separate implementation.
- Design controlled Wi-Fi/BLE provisioning experiments with synthetic keys and documented threat assumptions.
- Evaluate compatibility between the existing software and embedded prototypes before integrating their distinct contracts.

Potential applications include educational authentication research, embedded OTP prototypes, and fictional dynamic card-security demonstrations. None is presented as production-ready or independently security-certified.
