# Project history and current status

This summary uses the repository and recorded session observations; dates or results that were not recorded are not inferred.

## 1. Local software simulation

The issuer creates a fictional card and random key. A client activates with a one-time token and X25519; HKDF-SHA256 derives a transport key and ChaCha20-Poly1305 protects the package. Card and issuer independently calculate a 60-second code. A fictional gateway, card management, transaction dashboard, lockout and revocation exist. See the [protocol](../CRYPTO_PROTOCOL.md) and [threat model](../THREAT_MODEL.md).

## 2. Compatibility contract and hardware reference

Public synthetic [compatibility vectors](EMBEDDED_COMPATIBILITY.md) describe the software issuer's 60-second contract. The [hardware reference](ESP32_PROTOTYPE_REFERENCE.md) proposes a future DS3231 device for that contract; it does not describe the current Kairos firmware or real key provisioning.

## 3. Independent Wokwi experiment

An ESP32 DevKit C v4, SSD1306, button and DS1307 were simulated. Fixed example codes were replaced by experimental HMAC-SHA256 firmware using a public key, 30-second slots, button activation, countdown, timeout and self-test. A passing self-test and display were observed in Wokwi. This separate contract is not connected to the software issuer.

## 4. Validator and clock adjustment

A local validator was added for the Wokwi contract and public key, with in-memory one-use-per-slot and five-attempt lockout. In the observed Tehran environment, Wokwi RTC time was 03:30 ahead of UTC, so a fixed firmware adjustment was added; this is not a general time solution. Acceptance, replay rejection, lockout, old-code rejection and new-code acceptance were observed manually. See [test results](../experiments/kairos-validator/TEST_RESULTS.md) for limitations.

## 5. Future research, not a current feature

The idea of provisioning an authenticator's synthetic key over Wi-Fi or Bluetooth, generating standard OTPs and assessing interception is recorded in the [wireless research note](WIRELESS_AUTHENTICATOR_FA.md). Wireless provisioning, physical hardware, real-service connectivity, Google Authenticator compatibility and device security have not been implemented or verified.
