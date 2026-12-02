# Threat Model

## Protected assets

- per-card `card_secret`
- client X25519 private key
- activation token before consumption
- integrity of the provisioning package
- integrity of card status and payment decisions

## Adversaries considered

- passive observer of activation traffic
- user who opens browser developer tools
- user who views issuer dashboard
- attacker guessing three-digit CVVs through the payment endpoint
- attacker replaying an activation token
- attacker modifying an encrypted provisioning envelope
- accidental secret commits to Git

## Security properties expected

- public X25519 values do not reveal the transport key
- card secret is encrypted during activation transport
- modified provisioning ciphertext is rejected
- activation tokens expire and work once
- browser UI never receives private keys or card secret
- transaction logs do not contain submitted CVVs
- repeated wrong guesses trigger temporary lockout
- revoked cards cannot pay

## Explicit limitations

- both services run on one local computer
- HTTP loopback is not equivalent to authenticated TLS
- local files are not secure elements
- encryption protects provisioning transport, not JSON/SQLite at rest; Base64
  does not protect stored keys. POSIX sensitive files use 0600 from creation;
  Windows ACL hardening is not implemented or claimed
- malware with user-level file access may clone the virtual card
- a three-digit CVV has only 1000 possible values
- a captured current CVV can be replayed during its active time slot
- a lost activation response or local save failure can leave a consumed token
  without usable client state; acknowledgment/recovery needs a separate design
- the demo does not bind CVV to merchant, amount, or order
- unlimited balance is fictional
- no real settlement, authorization network, PCI scope, EMV, CVV2, Shetab,
  Shaparak, Visa, or Mastercard compatibility
- X25519 is not post-quantum

## Required mitigations

- loopback-only bind
- loopback remains a deployment requirement, not caller authentication; the
  local admin has no login/CSRF boundary and configurable client URLs must stay
  local. The command/source hooks are guardrails, not a network sandbox
- one-time, short-lived activation tokens
- X25519 + HKDF + authenticated encryption
- current-slot-only CVV verification
- five-attempt lockout
- revocation
- controlled errors
- no secret logging
- runtime files ignored by Git
- tests scanning HTML, JSON, database schemas, and tracked files for exposure

## Review questions

Before marking work complete, answer:

1. Can any API response expose the raw card secret?
2. Can any HTML or JavaScript receive the client private key?
3. Can an activation token be used twice?
4. Can a modified ciphertext be accepted?
5. Does the server use a fresh ephemeral X25519 key for every activation?
6. Is raw ECDH output passed through HKDF?
7. Is the AEAD nonce fresh?
8. Is the dynamic CVV calculated independently on both sides?
9. Is any CVV stored in transactions?
10. Can either service bind beyond `127.0.0.1`?
