# Kairos Wokwi prototype

Place `sketch.ino`, `diagram.json`, and `libraries.txt` in a new ESP32 project on Wokwi. The circuit uses an ESP32 DevKit C v4, an SSD1306 at 0x3c, a DS1307 RTC, and a button on GPIO27. SDA and SCL use GPIO21 and GPIO22. The [tested Wokwi project](https://wokwi.com/projects/482313363015062529) may differ from these files.

After startup the serial monitor should report `Kairos lab self-test: PASS` and OLED and RTC status. Press the button to display the code and countdown; the display turns off after 15 seconds. The key is explicitly public and synthetic.

The three-digit demo code uses HMAC-SHA256 over `kairos-lab-v0.1 || 00 || KAIROS-ESP32-DEMO || 00 || uint64_be(slot)` with a 30-second slot. It is not standard TOTP or a banking CVV. The [local validator](../kairos-validator/README.md) implements this separate contract.

## Clock limitations

For the observed test environment, the firmware subtracts a fixed 03:30 offset to convert Tehran local RTC time to UTC. This assumption is wrong if the computer timezone, RTC initialization or Wokwi behavior differs. A slow or paused simulation can also drift from the computer clock. This is not a general or secure time-synchronization method. A physical DS1307 typically uses 5 V; check I2C voltage levels and level shifting before real hardware use. These files are for simulation.
