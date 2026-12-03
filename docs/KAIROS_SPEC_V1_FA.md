# Kairos v1 preliminary specification

**Status: design draft, not a claim of completion or banking compliance.**

## Scope and inspiration

An educational, local-only issuance and card-not-present payment simulation with a fictional card, dynamic security code and independent issuer verification. The display-card experience is inspired by Motion Code; its proprietary algorithm, keys and infrastructure are not reproduced. Only synthetic data may be used, with no real payment networks.

Sources: [IDEMIA Motion Code](https://www.idemia.com/motion-code/), [published transaction flow](https://www.idemia.com/wp-content/uploads/2021/07/motion-code-idemia-brochure-202107.pdf), and [Visa dCVV2](https://developer.visa.com/use-cases/enable-generation-of-dcvv2-codes), a distinct issuer-app model. [EP3077973A1](https://patents.google.com/patent/EP3077973A1/en) is a research reference; a patent description does not prove a product's implementation or grant a commercial license.

## Proposed flow

1. A local enrollment desk collects fictional identity data and displays a simulated decision. This is not real identity proofing; fields and retention policy remain undecided.
2. The issuer creates fictional card metadata, an opaque identifier and an independent random key associated with the card. Identity attributes are not the key; users should not see the key.
3. The card uses its local key and a clock to generate a displayed code. Automatic display refresh is an experience goal; the ESP32 prototype's button turns the display on.
4. A fictional checkout submits the code to a local issuer, which calculates it independently and uses constant-time comparison. Transaction records do not include submitted codes. A code match is not real settlement or network authorization.
5. Active, locked and revoked states and test results should be observable and understandable.

## Existing contracts

| Topic | Software today | Wokwi today | Future goal |
| --- | --- | --- | --- |
| Key | Random per card | Public synthetic key | Separately reviewed device personalization and storage |
| Message and interval | `dcvv-v1`, 60 seconds | `kairos-lab-v0.1`, 30 seconds | A common contract requires separate design and review |
| Activation | Local X25519, HKDF, AEAD and token | None | Device provisioning not designed |
| Verification | Issuer; replay possible within slot | Separate validator; one acceptance per slot in memory | Explicit tested policy without product-equivalence claims |
| Time | Host clock | DS1307 with fixed Tehran adjustment | UTC, drift detection and a clock-failure policy |

[CRYPTO_PROTOCOL.md](../CRYPTO_PROTOCOL.md) remains authoritative for the software; this draft does not authorize changing it. Public vectors are documented in [embedded compatibility](EMBEDDED_COMPATIBILITY.md).

## Open decisions

- Code period, clock skew and rollover policy. The reference product describes an hourly refresh; Kairos intervals remain unchanged.
- Authenticated device personalization, recovery, revocation and key protection. X25519 alone does not authenticate the peer.
- Replay and persistence policy and handling accidental three-digit collisions.
- Fictional identity attributes, data minimization and retention. Real identity data is not allowed.
- Card presentation in Wokwi and a clear separation between decoration and actual simulated behavior.

## Proposed acceptance criteria

Multiple cards and independent keys; successful activation and independent approve/decline decisions; lock and revocation; no submitted codes or keys in views and transaction records; public synthetic vectors; skew and replay scenarios; documented limitations; and reproducible tests. Each must be independently verified after implementation. No absolute security or payment-network compliance is claimed.
