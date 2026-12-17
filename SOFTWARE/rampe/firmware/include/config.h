// Pin map and timing of the barrier node. Keep in sync with
// PROJEKT/maketa/shema-spajanja.md
#pragma once
#include <stdint.h>

#define FW_VERSION "0.2.0"
#define DEVICE_ID  "esp32-gates"

// No vehicle sensor and no lights at the barrier: the edge computer sees the vehicle with the
// camera (garage/alpr/<gate>/presence), sends OPEN, keeps the barrier open and sends CLOSE.
struct GatePins {
    const char* name;        // topic name: "entrance" / "exit"
    const char* payloadName; // payload name: "ENTRANCE" / "EXIT"
    uint8_t servoPin;        // SG90 signal (servo powered from the 5 V supply, NOT from the ESP32)
    uint8_t buttonPin;       // manual open button to GND (INPUT_PULLUP)
    uint8_t closedAngle;     // calibrate: arm straight across the lane
    uint8_t openAngle;       // calibrate: arm turned along the island (the printed arm swings horizontally)
};

static const GatePins GATES[2] = {
    {"entrance", "ENTRANCE", 13, 18, 0, 90},
    {"exit",     "EXIT",     14, 19, 0, 90},
};

#define BUTTON_DEBOUNCE_MS   50

#define SERVO_DEG_PER_S      120    // smooth movement, also limits current peaks
#define GATE_MOVE_MS         1000   // time the state machine allows for opening/closing
#define AUTO_CLOSE_MS        10000  // closes on its own this long after the last OPEN (edge down, nobody came)

#define BUZZER_PIN           23     // optional active buzzer, beeps when the barrier starts closing; 0 = none
#define PERIODIC_STATE_MS    30000
#define RECONNECT_MS         5000
