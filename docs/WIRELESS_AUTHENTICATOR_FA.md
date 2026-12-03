# Research proposal: wireless authenticator provisioning

## Goal and boundaries

This is a future research proposal, not an implemented feature. A device could receive a synthetic key from a local experimental service over Wi-Fi or BLE and then independently generate OTPs. Never enter real Google Authenticator or other service keys into Wokwi, logs, the repository or experiments.

TOTP is an algorithm; a provisioned key belongs to a particular service account, not to a universal shared Google key. Interoperability depends on the exact hash, digits, time step and key. Kairos's existing versioned message and three-digit output are not standard TOTP. See [RFC 6238](https://www.rfc-editor.org/rfc/rfc6238) and [RFC 4226](https://www.rfc-editor.org/rfc/rfc4226).

## Research questions

1. What can a passive observer see when a synthetic key is sent in plaintext, and can it reproduce OTPs?
2. For Wi-Fi, how does an authenticated encrypted channel verify the endpoint's identity? Joining Wi-Fi or encrypting without authenticating the peer is insufficient.
3. For BLE, how do pairing and peer authentication affect passive interception and active man-in-the-middle attacks? LE Secure Connections alone should not be assumed to provide MITM protection without examining the pairing method. See the [Bluetooth specification](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core-61/out/en/host/security-manager-specification.html).
4. How might an active attacker impersonate a device or issuer, modify traffic or replay enrollment? Relay protection requires separate design.
5. How are keys stored, rotated and revoked, and what happens after power loss or theft? ESP32 and Wokwi are not secure elements.

## Proposed experiments

Use only a controlled local lab and public synthetic keys: compare a plaintext baseline with an independently reviewed, standard authenticated protected channel. First validate official TOTP vectors, rollover and leading zeroes in an independent implementation. Then design authorized passive and active traffic tests. Record methods, versions, assumptions, observations, negative results and limitations. Failure to see a key in one capture does not prove security. Compare pairing methods, identity verification, usability, key lifecycle, power and recovery before selecting an architecture. No final provisioning protocol has been chosen.

[NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html) provides guidance on authenticated protected channels. This proposal does not claim NIST compliance or real-world security.
