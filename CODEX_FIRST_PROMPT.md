# First Codex Task

Historical initial-build prompt: its vertical slice and legacy migration are
already implemented. Use this as acceptance context, not an instruction to
rebuild the application. For current work, follow the requested milestone and
the authoritative wire specification in `CRYPTO_PROTOCOL.md`.

Use the `$dynamic-cvv-dh-simulation` skill.

Read these files before editing:

- `AGENTS.md`
- `PRODUCT_SPEC.md`
- `CRYPTO_PROTOCOL.md`
- `THREAT_MODEL.md`
- `README.md`
- the current `server.py` and `client.py`

The original starter could return a card secret directly. That architecture
has been removed; do not reintroduce direct-secret provisioning for compatibility.

## Goal

Build one complete, runnable vertical slice:

1. issuer creates a fictional unlimited-balance card for a first and last name
2. local client activates it using a one-time token and X25519 provisioning
3. client shows a live HMAC-based dynamic CVV
4. customer enters card data and CVV in a fictional payment gateway
5. issuer independently calculates the same CVV and approves or declines
6. issuer dashboard shows cards and transaction outcomes without secrets

## Required implementation

### Modules

Create coherent modules such as:

- `crypto_protocol.py`
- `dynamic_code.py`
- `database.py`

Do not put the whole system in one file.

### Issuance

Implement `/admin/cards`:

- form fields: first name, last name, optional validity period
- server-generated card ID
- server-generated unique fictional `9999` card number
- server-generated expiry
- `secrets.token_bytes(32)` card secret
- unlimited demo balance marker
- one-time activation token displayed once
- hashed token in SQLite
- status `pending_activation`

### X25519 activation

Implement client activation and server claim endpoint exactly according to
`CRYPTO_PROTOCOL.md`.

Client command:

```powershell
python client.py activate ACTIVATION_TOKEN
```

Rules:

- client generates X25519 key pair locally
- client private key never leaves client
- server uses a fresh ephemeral X25519 key for each activation
- reject malformed public keys
- reject all-zero shared secret
- derive 32-byte transport key with HKDF-SHA256
- encrypt provisioning package with ChaCha20-Poly1305
- bind version, activation, card, and public keys in AAD
- activation token expires and works once
- API never returns raw card secret
- client never prints raw secret or private key

### Client UI

Implement:

```powershell
python client.py web
```

Run on:

```text
127.0.0.1:8001
```

Before activation, show activation instructions.

After activation, show:

- first and last name
- fictional card number
- expiry
- three-digit live CVV
- countdown
- card status
- local simulation warning

Browser endpoints must not return the card secret or client private key.

### Dynamic CVV

Implement the exact versioned HMAC algorithm in `AGENTS.md` and
`CRYPTO_PROTOCOL.md`.

- 60-second slots
- HMAC-SHA256
- HOTP-style truncation
- three digits
- leading zeroes
- current slot only
- `hmac.compare_digest`

The client and issuer may import the same pure algorithm module, but they must
use separately stored copies of the per-card secret. The client must not fetch
the current code from the issuer.

### Payment gateway

Implement `/pay` and `POST /api/pay`.

Fields:

- fictional card number
- expiry
- amount
- dynamic CVV

Unlimited balance means no balance deduction or insufficient-funds logic.

Implement:

- approval
- invalid card
- invalid expiry
- invalid CVV
- pending activation
- temporary lock
- revoked card
- five invalid attempts then 60-second lock
- transaction logging without submitted or expected CVV

### Dashboard

Implement `/admin` with:

- cards by state
- masked card details
- failed-attempt count
- transactions
- amount
- reason code
- timestamps
- revoke action
- no secrets

### Tests

Add and run deterministic tests covering at least:

- matching ECDH-derived transport keys
- changed key pairs change transport keys
- all-zero shared secret rejection
- tampered ciphertext rejection
- tampered AAD rejection
- expired activation token
- one-time token reuse rejection
- raw card secret absent from activation API response
- unique secrets for two issued cards
- unique card IDs and fictional card numbers
- deterministic HMAC vector
- leading-zero CVV
- client and issuer CVV match
- successful payment
- invalid-CVV lockout
- revoked-card rejection
- submitted CVV absent from database, logs, HTML, and responses
- client private key and card secret absent from browser JSON and HTML

## Safety constraints

- bind only to `127.0.0.1`
- no tunnels or deployment
- no real bank branding
- no real card data
- no real payment provider
- no custom elliptic-curve code
- no raw ECDH output used directly as a long-term key
- no direct plaintext secret-return endpoint
- no browser-side cryptographic secret

## Completion

Run:

```powershell
'{}' | python -B .codex/hooks/validate_on_stop.py
```

The validator selects `.venv` when present and checks syntax/tests without
repository caches.

Then manually exercise one full flow:

1. start issuer
2. issue a card
3. activate client
4. start client UI
5. read live CVV
6. pay successfully
7. submit a wrong CVV and observe decline

Report in Persian:

- changed files
- exact commands run
- exact test results
- how X25519 provisioning works
- how HMAC verification remains independent
- remaining local-lab limitations

Do not stop after creating an HTML skeleton or only writing tests.
