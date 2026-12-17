// Pin map, thresholds and timing of the parking spot sensor node.
// Keep the pin table in sync with PROJEKT/maketa/shema-spajanja.md
#pragma once
#include <stdint.h>

#define FW_VERSION "0.2.0"
#define DEVICE_ID  "esp32-spots"

// ---------------------------------------------------------------- spots
// HC-SR04 mounted ABOVE each spot looking down: empty spot = distance to the
// floor (~14 cm), parked car = distance to the roof (~6-7 cm).
// ECHO is 5 V -> use a voltage divider (1 kOhm / 2 kOhm) to 3.3 V!
// GPIO 34-39 are input-only, perfect for ECHO.
#define SPOT_COUNT 6

struct SpotPins {
    const char* id;
    uint8_t trigPin;
    uint8_t echoPin;
    float occupiedBelowCm;   // filtered distance below this -> OCCUPIED
    float freeAboveCm;       // filtered distance above this -> FREE (between = hysteresis, keep state)
};

// Calibrate with tools/kalibracija.py and copy the proposed thresholds here.
static const SpotPins SPOTS[SPOT_COUNT] = {
    {"P01", 23, 36, 10.0f, 12.0f},
    {"P02", 22, 39, 10.0f, 12.0f},
    {"P03", 21, 34, 10.0f, 12.0f},
    {"P04", 19, 35, 10.0f, 12.0f},
    {"P05", 18, 32, 10.0f, 12.0f},
    {"P06",  5, 33, 10.0f, 12.0f},
};

// ---------------------------------------------------------------- filter
#define FILTER_CONFIRM_COUNT   3      // same new state 3 times in a row before switching
#define FILTER_MAX_INVALID     5      // this many failed readings in a row -> UNKNOWN
#define SENSOR_MIN_CM          2.0f   // HC-SR04 blind zone
#define SENSOR_MAX_CM          60.0f  // anything farther is impossible on the model
#define ECHO_TIMEOUT_US        6000   // ~1 m round trip; keeps one reading short

// ---------------------------------------------------------------- timing
#define SENSOR_GAP_MS          60     // pause between two sensors (no ultrasonic cross-talk)
#define HEARTBEAT_MS           30000  // republish all spots + heartbeat
#define RECONNECT_MS           5000

// ---------------------------------------------------------------- LED strip
// One WS2812B strip (60 LED/m) along the front edge of the sensor bridge, starting at the left
// edge of P01, on a single data pin. Each spot lights ONE LED of the strip, the one in the middle
// of the spot: green free, red occupied, blue unknown (sensor fault). All other LEDs stay off.
#define USE_LED_STRIP          1
#define LED_STRIP_PIN          25
#define LED_COUNT              39     // 6 spots x 108 mm = 648 mm of strip at 16.7 mm per LED
#define LED_BRIGHTNESS         40     // 0-255, keep low: the 5 V supply is shared with the sensors
// index in the strip of each spot's LED (P01..P06): middle of the spot = (i + 0.5) * 108 mm / 16.7 mm.
// Count on the mounted strip and correct if it starts somewhere else.
static const uint8_t SPOT_LED[SPOT_COUNT] = {3, 9, 16, 22, 29, 35};
