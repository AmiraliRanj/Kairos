# ESP32 educational hardware reference

This document describes a future device compatible with the **software** issuer's dynamic-code contract. It does not specify firmware, BLE, QR, a provisioning method, or an activation-protocol change. It is not a payment card or production design. The existing [Wokwi experiment](../experiments/kairos-wokwi/README.md) instead uses DS1307, a 30-second independent contract, and a public synthetic key.

## Proposed device

The device would obtain UTC Unix time from a DS3231 RTC, compute the existing 60-second `dcvv-v1` code locally on an ESP32 and show it on an SSD1306. A person would manually enter the displayed code at the fictional local gateway. The device would not communicate with the gateway. Future authenticated provisioning has not been designed; USB/serial is not an approved final transport.

| Component | Purpose | Notes |
| --- | --- | --- |
| ESP32 DevKit with ESP32-WROOM | Computation and I2C | Confirm the exact board and pinout. |
| DS3231 / DS3231M breakout | UTC time and battery backup | Typically more accurate than the ESP32 internal clock. |
| SSD1306 I2C 128×64 OLED | Code, countdown and status | Common addresses: 0x3c or 0x3d. |
| CR2032 compatible with the breakout | RTC backup | Connect only to the RTC backup input. |
| Stable USB 5 V / 500 mA supply | DevKit power | Radio operation can draw peak current. |
| Breadboard and short wires | Local wiring | Use common ground. |

## Reference connections

| Net | ESP32 DevKit | DS3231 | SSD1306 |
| --- | --- | --- | --- |
| 3V3 | 3V3 | VCC | VCC |
| GND | GND | GND | GND |
| I2C SDA | GPIO21 | SDA | SDA |
| I2C SCL | GPIO22 | SCL | SCL |
| RTC backup | — | VBAT to compatible battery | — |

DS3231 normally uses address 0x68. This is a breadboard reference, not a PCB-ready schematic. ESP32 GPIO is 3.3 V only: some RTC breakout boards pull SDA/SCL to their supply voltage. Supply the modules at 3.3 V only if their specific modules support it, or use an appropriate level shifter. Avoid duplicate pull-ups; if none are present, provide one suitable pair such as 4.7 kΩ to 3.3 V. Consider 100 nF decoupling near each breakout and approximately 10 µF bulk capacitance near 3V3. Disconnect USB before rewiring or replacing the battery.

## Time and code contract

The future device must follow [the existing compatibility contract](EMBEDDED_COMPATIBILITY.md) and its public synthetic vectors. The authoritative implementation remains `dynamic_code.py`:

```text
slot = floor(UTC Unix seconds / 60)
message = "dcvv-v1" || 0x00 || UTF8(card_id) || 0x00 || uint64_be(slot)
code = HMAC-SHA256(card_secret, message) → HOTP truncation → mod 1000
display = exactly three ASCII digits, including leading zeroes
```

Show the countdown to the next slot. If the RTC is absent or time invalid, show `CLOCK SET REQUIRED` and no code; if not provisioned, show `NOT PROVISIONED` and no code. A new slot may coincidentally produce the same three-digit code. Do not add a timezone offset, daylight saving, Persian digits, or adjacent acceptance windows to this contract.

## Trust and pre-power checks

ESP32 flash is not a secure element; malware or physical access may expose a key. The RTC is not a trusted time source, and clock tampering and synchronization need a separate design. BLE, QR, authenticated provisioning and device trust are not yet selected or implemented. The software X25519 protocol does not define hardware provisioning. No real payment network is involved.

Before a physical prototype: verify board and module pinouts and polarity; confirm SDA/SCL do not exceed 3.3 V; scan for I2C addresses 0x68 and 0x3c/0x3d; set the RTC to UTC and test backup behavior; test temperature and stability on a breadboard before PCB work; and pass the published synthetic vectors on-device. Follow the actual component datasheets and module specifications.
