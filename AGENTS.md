# Dynamic CVV DH Simulation

## Mission

Build a complete, local-only educational simulation of a fictional issuer,
a virtual customer card, and a payment gateway.

The system demonstrates two separate cryptographic stages:

1. X25519 Diffie-Hellman provisioning
2. HMAC-SHA256 dynamic CVV generation

The issuer creates each card and its random `card_secret`. The customer never
chooses or sees that secret. During activation, the issuer encrypts the
provisioning package using a transport key derived from X25519 ECDH. After
activation, the virtual card and issuer independently calculate the same
dynamic CVV from their copies of `card_secret`.

This is not a real payment product. Never use real card data, real bank
branding, real payment APIs, or public deployment.

## Non-negotiable product pipeline

```text
Issuer admin
    |
    | first name + last name
    v
Issuer server
    |-- creates fictional card ID
    |-- creates unique fictional card number
    |-- creates expiry
    |-- creates random 32-byte card_secret
    |-- marks balance as unlimited/demo
    |-- creates one-time activation token
    |
    v
Virtual card client
    |-- generates its own X25519 key pair
    |-- sends only client public key + activation token
    |-- receives an encrypted provisioning package
    |-- decrypts it locally with its private key
    |-- stores card data and card_secret internally
    |-- shows name, card number, expiry, and dynamic CVV
    |
    v
Fictional payment gateway
    |-- customer types card number, expiry, amount, dynamic CVV
    |-- issuer independently calculates expected CVV
    |-- constant-time comparison
    `-- approved only when card state and CVV are valid
```

## Application boundaries

### Issuer and payment server

Default address:

```text
http://127.0.0.1:8000
```

Responsibilities:

- issue cards
- generate fictional card metadata
- generate random card secrets
- create and consume activation tokens
- perform X25519 provisioning
- validate payments independently
- store cards and transaction outcomes
- provide issuer administration UI
- provide fictional payment gateway UI

### Virtual card client

Default address:

```text
http://127.0.0.1:8001
```

Responsibilities:

- generate and retain its X25519 private key
- activate a card using a one-time token
- decrypt the provisioning package
- retain its card secret locally
- independently generate dynamic CVVs
- display only customer-visible card information

The client must never call an issuer endpoint to fetch the current CVV.

## Cryptographic terminology

`CRYPTO_PROTOCOL.md` is the authoritative wire-format and cryptographic
specification; `docs/EMBEDDED_COMPATIBILITY.md` and its JSON fixtures describe
the unchanged dynamic-code contract for future independent implementations.

Keep these values distinct:

- `client_private_key`: X25519 private key generated and retained by client
- `client_public_key`: public key sent to issuer during activation
- `server_ephemeral_private_key`: one-use X25519 private key for one activation
- `server_ephemeral_public_key`: returned to client
- `ecdh_shared_secret`: raw X25519 exchange output
- `transport_key`: HKDF-derived AEAD key
- `card_secret`: random 32-byte issuer-generated HMAC key retained by card and issuer
- `dynamic_cvv`: three-digit, time-dependent HMAC output

Never call all of these values simply `secret`.

## Card issuance rules

The customer cannot choose:

- device/card ID
- card number
- expiry date
- card secret
- activation-token value

The issuer admin form accepts:

- first name
- last name
- optional validity period

The issuer creates:

- `card_id`, using a random opaque identifier
- unique fictional card number using the reserved lab prefix `9999`
- expiry month and year
- random `card_secret = secrets.token_bytes(32)`
- one-time activation token
- status `pending_activation`
- unlimited demo balance marker

The fictional number must not be presented as usable on any real network.
Do not add real BIN ranges, Luhn-valid production-like data, or real bank names.

## Activation-token rules

Generate activation tokens using a cryptographically secure random source.

Required properties:

- at least 32 random bytes before base64url encoding
- stored in the database only as a SHA-256 hash
- expires after 10 minutes by default
- bound to exactly one card
- one-time use
- invalidated atomically on successful activation
- never written to ordinary application logs
- shown to issuer admin only once for this local simulation

## X25519 provisioning protocol

Use the `cryptography` package. Do not implement elliptic-curve arithmetic.

1. Client generates an X25519 key pair locally.
2. Client sends activation token and raw 32-byte client public key, encoded as
   base64url.
3. Issuer validates and reserves the token in a database transaction.
4. Issuer generates a fresh ephemeral X25519 key pair.
5. Issuer calculates `ecdh_shared_secret` using its ephemeral private key and
   the client public key.
6. Reject an all-zero shared secret.
7. Issuer derives `transport_key` with HKDF-SHA256:
   - length: 32 bytes
   - random 32-byte salt
   - versioned context binding
8. Issuer serializes a provisioning package containing:
   - protocol version
   - card ID
   - first and last name
   - fictional card number
   - expiry month and year
   - card secret
   - CVV interval
   - CVV digits
9. Issuer encrypts the package with ChaCha20-Poly1305:
   - fresh random 12-byte nonce
   - authenticated additional data binding version, card ID, activation ID,
     client public key, and server ephemeral public key
10. Issuer returns only:
    - protocol version
    - server ephemeral public key
    - HKDF salt
    - AEAD nonce
    - ciphertext
    - non-secret metadata required to route the response
11. Client independently calculates the same ECDH shared secret.
12. Client derives the same transport key and decrypts the package.
13. Client validates protocol version, card ID, and authenticated context.
14. Client stores the card package internally.
15. Issuer deletes the ephemeral private key from memory and consumes the
    activation token.

The raw `card_secret` must never appear in HTTP JSON, HTML, browser JavaScript,
terminal output, exception messages, or logs. It exists only inside the
encrypted ciphertext during transport.

## Why ECDH is not the card-secret algorithm

X25519 is used only to protect provisioning.

The issuer still generates the per-card HMAC key:

```python
card_secret = secrets.token_bytes(32)
```

Do not directly use raw X25519 output as the long-term card secret. Do not use
raw X25519 output directly as an AEAD key. Always derive the transport key with
HKDF.

## Dynamic CVV algorithm

Use one shared module for deterministic logic, but keep separate client-side
and issuer-side copies of `card_secret`.

Defaults:

- HMAC: SHA-256
- interval: 60 seconds
- digits: 3
- accepted window: current slot only
- leading zeroes preserved

Message format:

```text
dcvv-v1 || 0x00 || card_id || 0x00 || uint64_be(time_slot)
```

Where:

```text
time_slot = floor(unix_timestamp / 60)
```

Algorithm:

1. HMAC-SHA256 over the versioned message
2. HOTP-style dynamic truncation
3. clear the sign bit
4. modulo `1000`
5. zero-pad to three digits

Use `hmac.compare_digest` during verification.

The current-only time window is deliberate in version 1. The card UI must show
a countdown so the customer can avoid submitting during rollover.

## Payment semantics

The payment gateway is fictional.

The customer enters:

- fictional card number
- expiry
- amount
- dynamic CVV

Unlimited balance means:

- no balance deduction
- no insufficient-funds response
- amount is recorded for display only
- successful cryptographic verification is shown as approved

Payment decision order:

1. validate request shape
2. locate card by fictional card number
3. reject pending, locked, or revoked card
4. validate expiry
5. calculate expected dynamic CVV independently
6. compare in constant time
7. record transaction without submitted CVV
8. reset failures on success
9. increment failures on invalid CVV
10. lock for 60 seconds after five consecutive invalid attempts

Reason codes:

- `APPROVED`
- `INVALID_CARD`
- `INVALID_EXPIRY`
- `INVALID_DYNAMIC_CVV`
- `CARD_PENDING_ACTIVATION`
- `CARD_LOCKED`
- `CARD_REVOKED`
- `MALFORMED_REQUEST`

## Required UI

### Issuer card administration

Route:

```text
/admin/cards
```

Must support:

- issue card from first name and last name
- display masked card number and expiry
- display pending/active/locked/revoked status
- display one-time activation token only immediately after issuance
- revoke card
- view activation timestamp
- never display card secret or client private key

### Customer virtual card

Route:

```text
http://127.0.0.1:8001
```

Must support:

- activation screen before a card is present
- fictional premium card UI after activation
- full customer name
- fictional card number
- expiry
- dynamic CVV
- live countdown
- active/locked/revoked state when known
- local security lab label

Browser JavaScript may receive the current dynamic CVV from the local client
process, but must never receive the card secret or client private key.

### Fictional payment gateway

Route:

```text
/pay
```

Must support:

- merchant and order summary
- fictional card number
- expiry
- amount
- dynamic CVV
- loading state
- approved state
- controlled decline states
- reference ID
- Persian RTL responsive design
- explicit local simulation label

### Issuer dashboard

Route:

```text
/admin
```

Must show:

- number of cards by state
- approved and declined transaction counts
- transaction table
- reason code
- masked card number
- amount
- timestamp
- no submitted CVV
- no card secret

## Persistence model

Suggested SQLite tables:

```text
cards
activation_tokens
transactions
```

`cards` should include:

- card_id
- first_name
- last_name
- card_number
- expiry_month
- expiry_year
- card_secret storage field
- status
- failed_attempts
- locked_until
- created_at
- activated_at
- client_public_key
- unlimited_balance flag

`activation_tokens` should include:

- activation_id
- card_id
- token_hash
- expires_at
- consumed_at
- created_at

`transactions` should include:

- transaction_id
- card_id
- merchant_id
- order_id
- amount
- decision
- reason_code
- created_at

Never add a submitted-CVV column.

For version 1, secrets are encrypted in transit but stored without encryption
at rest in local JSON/SQLite (Base64 is an encoding, not encryption). On POSIX,
sensitive regular files must be created with mode 0600; do not write a broader
temporary file and restrict it afterward. Windows ACL hardening is not
implemented; rely on an appropriately restricted local user directory and do
not claim equivalent protection. This is not secure hardware. Never commit
runtime databases, keys, or client state. Public synthetic compatibility vectors
are test fixtures, not runtime secrets.

## Local-only requirements

- Bind both applications to `127.0.0.1`.
- Never bind to `0.0.0.0`.
- Do not add tunnels or deployment configuration.
- Do not use ngrok, cloudflared tunnels, Vercel, Railway, Render, Fly.io, or
  similar hosting.
- Do not connect to real payment providers.
- No real customer information.
- No real card numbers.

## Technical baseline

- Python 3.11+
- FastAPI
- Uvicorn
- SQLite
- Jinja2
- vanilla JavaScript and CSS
- `cryptography`
- pytest
- HTTPX
- no React
- no Node.js build process
- no custom elliptic-curve implementation

## Code organization target

```text
dynamic-cvv/
├── server.py
├── client.py
├── crypto_protocol.py
├── dynamic_code.py
├── database.py
├── models.py
├── requirements.txt
├── templates/
│   ├── admin_cards.html
│   ├── admin_dashboard.html
│   ├── payment.html
│   └── client_card.html
├── static/
│   ├── app.css
│   ├── payment.js
│   └── client.js
├── tests/
│   ├── test_crypto_protocol.py
│   ├── test_dynamic_code.py
│   ├── test_activation.py
│   ├── test_payment.py
│   └── test_secret_exposure.py
├── docs/
│   └── generated diagrams or implementation notes
└── README.md
```

Codex may choose a slightly different coherent structure.

## Required tests

Cryptographic tests:

- client and server derive identical transport keys
- different client private keys derive different keys
- different server ephemeral keys derive different keys
- invalid public-key length is rejected
- all-zero X25519 shared secret is rejected
- modified ciphertext fails authentication
- modified AAD fails authentication
- activation token cannot be reused
- expired activation token fails
- plaintext provisioning JSON never appears in response

Dynamic CVV tests:

- deterministic fixed-vector result
- client and issuer produce identical code
- different card secrets produce different outputs
- different card IDs change output
- different slots change output
- leading zeroes are preserved
- current-slot verification works
- wrong CVV fails

Application tests:

- issuer can create many cards
- every card receives a unique random card secret
- every card receives a unique ID and fictional number
- client cannot choose server-generated card fields
- payment succeeds with valid current CVV
- payment fails with invalid CVV
- five invalid attempts lock the card
- revoked card cannot pay
- transaction data contains no submitted CVV
- HTML and JSON contain no card secret or private key
- applications bind to loopback in documented commands

## Working style

- Read repository guidance before editing.
- Inspect the current implementation and current diff.
- The legacy direct-secret provisioning flow was already replaced. This is a
  historical migration instruction; never reintroduce it for compatibility.
- Build complete vertical slices.
- Run the relevant tests after each meaningful change.
- Never claim a test ran unless it actually ran.
- Prefer small, reviewable modules.
- Do not invent cryptographic primitives.
- Explain completed work and limitations in simple Persian.
- Ask only when a decision materially changes the protocol or product.

## Definition of done for the first complete version

- Issuer creates multiple fictional cards.
- Each card has a different random card secret.
- Client activates using a one-time token and X25519 provisioning.
- Raw card secret is not returned in plaintext.
- Client UI independently generates and shows the live CVV.
- Payment server independently calculates the expected CVV.
- Valid payment is approved.
- Wrong CVV is declined and counted.
- Admin pages show cards and transactions without secrets.
- All required automated tests pass.
- README includes exact Windows PowerShell commands.
