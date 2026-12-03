# Kairos — Dynamic Security Code Lab

An educational, local-only simulation of a fictional card issuer, virtual
card and payment gateway, alongside an independent ESP32/Wokwi experiment.
It explores encrypted card provisioning and time-dependent security codes.

**Lab prototype:** synthetic data only. This is not a payment system, a real
bank card, an EMV implementation, a certified security product, or an
implementation of IDEMIA Motion Code or Visa dCVV2. Do not deploy it publicly
or use real cardholder data.

[Protocol](CRYPTO_PROTOCOL.md) ·
[Threat model](THREAT_MODEL.md) · [Wokwi experiment](experiments/kairos-wokwi/README.md) ·
[Project history](docs/PROJECT_HISTORY_FA.md)

## What is implemented

| Component | Status |
| --- | --- |
| Local issuer, card administration, fictional payment gateway and dashboard | Implemented; loopback only |
| Virtual-card activation | X25519 exchange, HKDF-SHA256 and ChaCha20-Poly1305; one-time token |
| Dynamic code | Independently calculated with HMAC-SHA256 by issuer and virtual card |
| ESP32/Wokwi prototype | Separate 30-second experiment with a public synthetic key; not connected to the issuer |
| OLED card presentation | Separate experimental view; execution in Wokwi has not been verified |
| Wireless authenticator provisioning | Research proposal only; not implemented |

The software card uses a different message format and a 60-second interval;
its codes are **not interchangeable** with the Wokwi experiment. The software
accepts the current slot and can accept a replay within it. The separate
Wokwi validator records used slots in memory only, so restarting it resets its
replay and lockout state.

## Quick start

Requires Python 3.11 or later. Run from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn server:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/admin/cards`, issue a card using fictional names,
and copy its one-time activation token. In a second terminal:

```bash
source .venv/bin/activate
python client.py activate ACTIVATION_TOKEN
python client.py web
```

Open the virtual card at `http://127.0.0.1:8001`, the fictional checkout at
`http://127.0.0.1:8000/pay`, and the dashboard at
`http://127.0.0.1:8000/admin`.

For Windows PowerShell, create and activate the environment and start the issuer:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn server:app --host 127.0.0.1 --port 8000
```

In a second PowerShell terminal, activate the environment, activate the card
with the one-time token and start the client:

```powershell
.\.venv\Scripts\Activate.ps1
python client.py activate ACTIVATION_TOKEN
python client.py web
```

An existing active local card is replaced only when `--replace` is explicitly
added to the activation command. The prior state is retained if activation or
decryption fails. `python client.py show` displays the live code in a terminal.

```bash
python -m pytest -q -p no:cacheprovider
```

## Repository guide

- `server.py`, `client.py`, `database.py`: local issuer, client and storage.
- `crypto_protocol.py`, `dynamic_code.py`: provisioning and code calculation.
- `templates/`, `static/`: fictional user interfaces.
- `experiments/kairos-wokwi/`: Wokwi circuit and firmware.
- `experiments/kairos-card-view/`: unverified presentation variant.
- `experiments/kairos-validator/`: separate local validator and test notes.
- `docs/`: compatibility vectors, project history and proposed designs.
- `tests/`: automated cryptographic and application tests.

Secrets are encrypted during provisioning but **not encrypted at rest** in
the local SQLite and JSON files. Base64 is not encryption. POSIX files are
created with mode `0600`; equivalent Windows ACL protection is not
implemented. The local admin has no authentication or CSRF boundary, and a
three-digit code has only 1,000 possibilities. See the [threat model](THREAT_MODEL.md)
before interpreting the results.
