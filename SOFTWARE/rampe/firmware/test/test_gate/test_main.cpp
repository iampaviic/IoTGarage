// Unit tests of the gate state machine, run on the PC:  pio test -e native
#include <stdio.h>
#include <unity.h>
#include "GateController.h"

static uint32_t now;
static GateTiming timing() { return GateTiming(); }

static void run(GateController& g, uint32_t ms) {
    for (uint32_t end = now + ms; now < end; now += 50) g.tick(now);
}

static GateEvent last(GateController& g) {
    GateEvent e{}, tmp;
    while (g.popEvent(tmp)) e = tmp;
    return e;
}

void setUp() { now = 1000; }
void tearDown() {}

void test_open_then_close_command() {
    GateController g(timing());
    g.command("OPEN", "r1", "MQTT", now);
    GateEvent ack;
    TEST_ASSERT_TRUE(g.popEvent(ack));
    TEST_ASSERT_EQUAL_STRING("r1", ack.requestId);
    TEST_ASSERT_TRUE(ack.success);
    TEST_ASSERT_EQUAL(GateState::Opening, ack.state);
    run(g, 1100);
    TEST_ASSERT_EQUAL(GateState::Open, g.state());
    TEST_ASSERT_EQUAL_STRING("TIMER", last(g).source);
    g.command("CLOSE", "r2", "MQTT", now);  // the edge: vehicle has passed
    GateEvent e = last(g);
    TEST_ASSERT_EQUAL_STRING("r2", e.requestId);
    TEST_ASSERT_EQUAL(GateState::Closing, e.state);
    run(g, 1100);
    TEST_ASSERT_EQUAL(GateState::Closed, g.state());
    TEST_ASSERT_FALSE(g.targetOpen());
}

void test_autoclose_timeout() {
    GateController g(timing());
    g.command("OPEN", "r1", "MQTT", now);
    run(g, 1000 + 9500);
    TEST_ASSERT_EQUAL(GateState::Open, g.state());
    run(g, 700);
    TEST_ASSERT_EQUAL(GateState::Closing, g.state());
    TEST_ASSERT_EQUAL_STRING("AUTO_CLOSE", last(g).source);
}

void test_open_again_keeps_it_open() {
    GateController g(timing());
    g.command("OPEN", "r1", "MQTT", now);
    run(g, 1100);
    for (int i = 0; i < 4; i++) {  // the edge refreshes OPEN while the camera still sees the vehicle
        char rid[8];
        snprintf(rid, sizeof rid, "hold%d", i);
        run(g, 6000);
        g.command("OPEN", rid, "MQTT", now);
        GateEvent e = last(g);
        TEST_ASSERT_TRUE(e.success);
        TEST_ASSERT_EQUAL(GateState::Open, e.state);
    }
    run(g, 10200);
    TEST_ASSERT_TRUE(g.state() == GateState::Closing || g.state() == GateState::Closed);
}

void test_open_while_closing_reopens() {
    GateController g(timing());
    g.command("OPEN", "r1", "MQTT", now);
    run(g, 1100);
    g.command("CLOSE", "r2", "MQTT", now);
    run(g, 300);
    g.button(now);
    TEST_ASSERT_EQUAL(GateState::Opening, g.state());
    TEST_ASSERT_TRUE(g.targetOpen());
}

void test_duplicate_request() {
    GateController g(timing());
    g.command("OPEN", "r1", "MQTT", now);
    run(g, 1100);
    last(g);
    g.command("CLOSE", "r2", "MQTT", now);
    g.command("CLOSE", "r2", "MQTT", now);
    GateEvent e = last(g);
    TEST_ASSERT_EQUAL_STRING("DUPLICATE", e.reason);
    TEST_ASSERT_TRUE(e.success);
}

void test_invalid_command_and_button() {
    GateController g(timing());
    g.command("RESET", "r1", "MQTT", now);
    GateEvent e = last(g);
    TEST_ASSERT_FALSE(e.success);
    TEST_ASSERT_EQUAL_STRING("INVALID_COMMAND", e.reason);
    g.button(now);
    e = last(g);
    TEST_ASSERT_EQUAL_STRING("BUTTON", e.source);
    TEST_ASSERT_EQUAL(GateState::Opening, e.state);
}

void test_dead_gate_does_not_answer() {
    GateController g(timing());
    g.setAckEnabled(false);
    g.command("OPEN", "r1", "MQTT", now);
    GateEvent e;
    TEST_ASSERT_FALSE(g.popEvent(e));
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_open_then_close_command);
    RUN_TEST(test_autoclose_timeout);
    RUN_TEST(test_open_again_keeps_it_open);
    RUN_TEST(test_open_while_closing_reopens);
    RUN_TEST(test_duplicate_request);
    RUN_TEST(test_invalid_command_and_button);
    RUN_TEST(test_dead_gate_does_not_answer);
    return UNITY_END();
}
