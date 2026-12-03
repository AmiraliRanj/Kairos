# Kairos card view update

- Added a separate presentation firmware and diagram; the [complete circuit](../kairos-wokwi/) remains unchanged.
- Defined a small card graphic on the OLED with a three-digit code, countdown and lab label, activated by the SHOW button.
- Hid the ESP32, DS1307 and wires in the presentation diagram while leaving the OLED and button visible.
- Added the [draft Kairos specification](../../docs/KAIROS_SPEC_V1_FA.md), including inspiration, proposed flows and protocol differences.

This view has **not** been verified in Wokwi. It is an OLED graphic, not a full-size physical card simulation. It retains the public synthetic key, Tehran-specific time adjustment and separation from the software issuer. Earlier manual results for the original circuit and validator are in [test results](../kairos-validator/TEST_RESULTS.md); they do not establish that this variant works.
