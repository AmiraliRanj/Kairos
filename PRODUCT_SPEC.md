# Product Specification

## Experience

The project has three browser experiences and one cryptographic activation
flow.

```text
Issuer admin          Virtual customer card         Payment gateway
:8000/admin/cards     :8001                         :8000/pay
      |                    |                              |
      | issue card         | activate card                | enter data
      |                    | calculate CVV locally         |
      `--------------------|------------------------------'
                           |
                     issuer validates independently
```

## User story 1: issuer creates a card

The issuer opens `/admin/cards`, enters:

- first name
- last name
- validity period, optional

The server creates:

- fictional card number
- expiry
- card ID
- random card secret
- one-time activation token
- unlimited demo balance

The issuer sees the activation token only on the creation result screen.

## User story 2: customer activates the virtual card

Before activation, the customer UI shows an activation screen.

The local client:

1. generates an X25519 key pair
2. sends the activation token and public key
3. receives an encrypted provisioning envelope
4. decrypts it locally
5. stores internal state
6. opens the virtual card

The customer never sees a secret, private key, shared secret, HKDF output, AEAD
key, or raw provisioning package.

## User story 3: customer sees a dynamic CVV

The virtual card shows:

- full name
- fictional card number
- expiry
- three-digit dynamic CVV
- countdown to next code
- status
- `LOCAL CRYPTO LAB`

The CVV changes every 60 seconds.

## User story 4: customer pays

The customer opens `/pay` and enters:

- fictional card number
- expiry
- amount
- current dynamic CVV

The gateway submits to the issuer.

Approved result shows:

- approved status
- reference ID
- amount
- timestamp
- reason code `APPROVED`

Declined result shows a controlled message and reason code without revealing
whether a guessed card secret was close or exposing internal calculations.

## User story 5: issuer monitors the demo

The issuer dashboard shows:

- cards by status
- issued and activated timestamps
- masked card numbers
- failed-attempt counts
- approved and declined payments
- payment amount
- decision reason
- revoke action

## Visual direction

- English, left-to-right
- polished, restrained, fictional visual identity
- no real bank logos or copied payment-gateway trade dress
- dark premium virtual card
- neutral light/dark compatible payment page
- accessible labels
- responsive from 320px
- keyboard usable
- obvious local-simulation badges

## Fictional data rules

Use the reserved lab prefix:

```text
9999
```

Example display only:

```text
9999 0000 0000 0042
```

Do not describe it as valid outside this project.

## Unlimited balance

Unlimited balance is a product-state shortcut, not a stored financial amount.

- never decrease a balance
- never connect to an account ledger
- never simulate settlement
- record payment amount only as demo metadata
- any active card with correct data and CVV can be approved

## Error states

- activation token invalid
- activation token expired
- activation token consumed
- malformed public key
- encrypted package authentication failure
- card pending activation
- invalid card
- invalid expiry
- invalid dynamic CVV
- temporary lock
- revoked card
- malformed payment request

Every error must use a controlled user-facing message and a stable internal
reason code.
