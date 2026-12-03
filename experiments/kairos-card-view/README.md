# Kairos card presentation on OLED

This separate presentation variant is designed to draw a simple card on the existing 128×64 OLED, displaying the experimental firmware's code and countdown. The diagram hides the ESP32, RTC and wires while leaving the SHOW button visible. It does not simulate a physical card body. The [complete circuit](../kairos-wokwi/) is preserved separately.

Copy `sketch.ino`, `diagram.json` and `libraries.txt` into a new Wokwi project. The intended behavior is to display the card for 15 seconds after pressing SHOW. The public synthetic key and fixed Tehran clock adjustment retain the [original prototype's limitations](../kairos-wokwi/README.md). Simulation slowdown can cause drift from the separate validator.

**Test status:** This variant has not been run and verified in Wokwi, including the behavior of hidden components. A prior screenshot showed only the OLED and button layout, not a successful firmware run. Passing Python tests does not verify this view.
