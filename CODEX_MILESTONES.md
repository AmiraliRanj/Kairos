# Codex Milestone Prompts

## Milestone 2: harden local secret storage

```text
Use the $dynamic-cvv-dh-simulation skill.

Harden local at-rest storage without changing the wire protocol. Add a
server-local master key and authenticated encryption for card_secret fields,
and add client-local encrypted state with explicit documented limitations.
Never send storage keys to the browser. Add migration and tamper tests.
```

## Milestone 3: improve the issuer dashboard

```text
Use the $dynamic-cvv-dh-simulation skill.

Improve /admin and /admin/cards with card lifecycle controls, activation
expiry display, revoke controls, searchable transactions, and an educational
protocol timeline. Preserve every secret-exposure boundary and rerun all
security tests.
```

## Milestone 4: add an attack demonstration page

```text
Use the $dynamic-cvv-dh-simulation skill.

Add a clearly isolated educational lab page demonstrating failed attacks:
public-key observation, ciphertext tampering, activation-token replay,
wrong-CVV brute force and lockout, and current-slot replay limitations. Do not
create tools that target external systems. Keep all demonstrations in-process
and local-only.
```

## Milestone 5: browser automation

```text
Use the $dynamic-cvv-dh-simulation skill.

After unit and HTTP tests are stable, add a small Playwright test suite for
the full local browser flow: issue, activate, view dynamic CVV, pay, decline,
lock, and revoke. Keep the existing pytest suite as the source of truth for
cryptographic behavior.
```
