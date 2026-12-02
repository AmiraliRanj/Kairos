# Codex Milestone Prompts

The initial software vertical slice is implemented. Software baseline
stabilization adds deterministic refresh, ASCII CVV validation, POSIX file
permissions, repaired hooks, and portable dynamic-code vectors. The milestones
below remain separate work; none authorize firmware or protocol changes.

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

Extend the existing /admin and /admin/cards pages with activation expiry
display, searchable transactions, and an educational protocol timeline.
Preserve the already implemented issuance, revoke controls, card-state counts,
and transaction table. Preserve every secret-exposure boundary and rerun all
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

## Next design milestone: educational hardware architecture

Design only after the software baseline is stable. The intended UX direction
is QR/bootstrap identity + BLE local provisioning + authenticated secure key
establishment. Define trust, pairing, recovery, time synchronization, local
issuer connectivity, and device storage before choosing implementation details.
USB/serial provisioning is not an approved final design. Use the existing JSON
compatibility fixtures; preserve the dynamic-code algorithm and current-slot
window. Firmware and any activation-protocol changes require separate approval.
