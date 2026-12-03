// Kairos lab demonstration only. This public key provides no security.
// Message: ASCII "kairos-lab-v0.1", 00, ASCII device ID, 00, uint64 slot BE.
// Slot = UTC Unix seconds / 30; HMAC-SHA256, HOTP truncation, mod 1000.
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <RTClib.h>
#include <mbedtls/md.h>

constexpr int BUTTON = 27;
constexpr uint32_t INTERVAL = 30;
constexpr uint32_t DISPLAY_MS = 15000;
const uint8_t PUBLIC_TEST_KEY[] = "KAIROS-LAB-PUBLIC-KEY-NOT-A-SECRET-2026";
const char DOMAIN[] = "kairos-lab-v0.1";
const char DEVICE[] = "KAIROS-ESP32-DEMO";
Adafruit_SSD1306 display(128, 64, &Wire, -1);
RTC_DS1307 rtc;
bool displayOK = false, rtcOK = false, selfOK = false, active = false;
bool rawButton = HIGH, stableButton = HIGH;
uint32_t changedAt = 0, activatedAt = 0;

int codeForSlot(uint64_t slot) {
  uint8_t message[sizeof(DOMAIN) + sizeof(DEVICE) + 8];
  size_t n = 0;
  memcpy(message + n, DOMAIN, sizeof(DOMAIN)); n += sizeof(DOMAIN);
  memcpy(message + n, DEVICE, sizeof(DEVICE)); n += sizeof(DEVICE);
  for (int i = 7; i >= 0; --i) { message[n + i] = slot & 0xff; slot >>= 8; }
  n += 8;
  uint8_t digest[32];
  const mbedtls_md_info_t* md = mbedtls_md_info_from_type(MBEDTLS_MD_SHA256);
  if (!md || mbedtls_md_hmac(md, PUBLIC_TEST_KEY, sizeof(PUBLIC_TEST_KEY) - 1,
                             message, n, digest) != 0) return -1;
  int o = digest[31] & 15;
  uint32_t value = ((uint32_t)(digest[o] & 0x7f) << 24) |
                   ((uint32_t)digest[o + 1] << 16) |
                   ((uint32_t)digest[o + 2] << 8) | digest[o + 3];
  return value % 1000;
}

void setup() {
  Serial.begin(115200);
  pinMode(BUTTON, INPUT_PULLUP);
  Wire.begin(21, 22);
  displayOK = display.begin(SSD1306_SWITCHCAPVCC, 0x3c);
  rtcOK = rtc.begin();
  selfOK = codeForSlot(1) == 459;
  Serial.printf("Kairos lab self-test: %s\n", selfOK ? "PASS" : "FAIL");
  Serial.printf("OLED: %s; RTC: %s\n", displayOK ? "OK" : "FAIL", rtcOK ? "OK" : "FAIL");
  if (displayOK) { display.clearDisplay(); display.display(); }
}

void loop() {
  uint32_t nowMs = millis();
  bool reading = digitalRead(BUTTON);
  if (reading != rawButton) { rawButton = reading; changedAt = nowMs; }
  if (reading != stableButton && (uint32_t)(nowMs - changedAt) >= 30) {
    stableButton = reading;
    if (stableButton == LOW) { active = true; activatedAt = nowMs; }
  }
  if (active && (uint32_t)(nowMs - activatedAt) >= DISPLAY_MS) active = false;
  if (!displayOK) { delay(20); return; }
  display.clearDisplay();
  if (active) {
    display.setTextColor(SSD1306_WHITE);
    display.drawRoundRect(0, 0, 128, 64, 5, SSD1306_WHITE);
    display.drawLine(1, 13, 126, 13, SSD1306_WHITE);
    display.setTextSize(1); display.setCursor(7, 4); display.print("KAIROS  LAB CARD");
    if (!selfOK) { display.setCursor(0, 24); display.print("SELF-TEST FAILED"); }
    else if (!rtcOK || !rtc.isrunning()) { display.setCursor(0, 24); display.print("RTC NOT RUNNING"); }
    else {
      // Wokwi RTC starts in Tehran local time: convert UTC+03:30 to UTC.
      uint32_t rtcTime = rtc.now().unixtime();
      if (rtcTime < 12600) { display.setCursor(0, 24); display.print("RTC TIME ERROR"); display.display(); delay(40); return; }
      uint32_t timestamp = rtcTime - 12600;
      int code = codeForSlot(timestamp / INTERVAL);
      if (code < 0) { display.setCursor(0, 24); display.print("HMAC ERROR"); }
      else {
        char formatted[4]; snprintf(formatted, sizeof(formatted), "%03d", code);
        display.setTextSize(1); display.setCursor(8, 20); display.print("DEMO CODE");
        display.setTextSize(2); display.setCursor(79, 19); display.print(formatted);
        display.setTextSize(1); display.setCursor(8, 43);
        display.printf("Next: %lu s", (unsigned long)(INTERVAL - timestamp % INTERVAL));
        display.setCursor(8, 53); display.print("LOCAL ONLY");
      }
    }
  }
  display.display();
  delay(40);
}
