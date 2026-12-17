// Barrier gate state machine - C++ twin of simulator/gate_sim.py (keep in sync!).
// Pure C++, no Arduino: unit-tested on the PC with `pio test -e native`.
//
//   CLOSED -> OPENING -> OPEN -> CLOSING -> CLOSED
//   * OPEN in CLOSED/CLOSING -> OPENING; in OPENING -> success, nothing to do;
//     in OPEN -> success and the auto-close timer starts again (this is how the edge keeps it open)
//   * CLOSE in OPEN/OPENING -> CLOSING; in CLOSED/CLOSING -> success, nothing to do
//   * auto close: autoCloseMs after the last OPEN, if nobody closed it earlier
//   * the gate has no vehicle sensor: the edge computer watches the lane with the camera and
//     sends CLOSE once the vehicle has passed (garage/alpr/<gate>/presence)
//   * a repeated requestId is acknowledged but not executed twice
#pragma once
#include <stdint.h>
#include <string.h>

enum class GateState : uint8_t { Closed, Opening, Open, Closing };

struct GateTiming {
    uint32_t moveMs = 1000;
    uint32_t autoCloseMs = 10000;
};

struct GateEvent {
    GateState state;
    char requestId[41];   // empty = not an answer to a command
    bool success;
    const char* reason;   // nullptr, INVALID_COMMAND or DUPLICATE
    const char* source;   // MQTT, BUTTON, AUTO_CLOSE, TIMER, SERIAL
};

class GateController {
public:
    static const uint8_t QUEUE = 8;
    static const uint8_t REMEMBERED_IDS = 8;

    explicit GateController(const GateTiming& t = GateTiming());

    void command(const char* cmd, const char* requestId, const char* source, uint32_t nowMs);
    void button(uint32_t nowMs);
    void tick(uint32_t nowMs);
    void setAckEnabled(bool on) { ack_ = on; }      // testing aid: false simulates a dead gate

    bool popEvent(GateEvent& out);                  // events to publish, oldest first
    GateState state() const { return state_; }
    bool targetOpen() const;                         // where the servo should move to
    static const char* stateName(GateState s);

private:
    void set(GateState s, const char* source, const char* requestId, uint32_t nowMs);
    void emit(const char* requestId, bool success, const char* reason, const char* source);
    bool seenId(const char* requestId);

    GateTiming t_;
    GateState state_ = GateState::Closed;
    bool ack_ = true;
    uint32_t since_ = 0, openedAt_ = 0;
    char ids_[REMEMBERED_IDS][41];
    uint8_t idNext_ = 0;
    GateEvent queue_[QUEUE];
    uint8_t qHead_ = 0, qLen_ = 0;
};
