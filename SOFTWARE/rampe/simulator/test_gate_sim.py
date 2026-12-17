from gate_sim import AUTO_CLOSE_TIMEOUT_S, MOVE_S, GateSim


class Clock:
    t = 0.0

    def __call__(self):
        return self.t


def make():
    c = Clock()
    return GateSim("ENTRANCE", c), c


def run(g, c, seconds, step=0.1):
    end = c.t + seconds
    while c.t < end:
        c.t += step
        g.tick()


def test_open_then_close_command():
    g, c = make()
    g.command("OPEN", "r1")
    ack = g.drain()[0]
    assert (ack.state, ack.request_id, ack.success) == ("OPENING", "r1", True)
    run(g, c, MOVE_S + 0.1)
    assert g.state == "OPEN" and g.drain()[-1].source == "TIMER"
    g.command("CLOSE", "r2")                     # the edge: vehicle has passed
    assert g.drain()[0].state == "CLOSING"
    run(g, c, MOVE_S + 0.1)
    assert g.state == "CLOSED"


def test_autoclose_timeout():
    g, c = make()
    g.command("OPEN", "r1")
    run(g, c, MOVE_S + AUTO_CLOSE_TIMEOUT_S - 0.5)
    assert g.state == "OPEN"
    run(g, c, 0.7)
    assert g.state == "CLOSING" and g.drain()[-1].source == "AUTO_CLOSE"


def test_open_again_keeps_it_open():
    g, c = make()
    g.command("OPEN", "r1")
    run(g, c, MOVE_S + 0.1)
    for i in range(4):                           # the edge refreshes OPEN while the camera sees the vehicle
        run(g, c, 6)
        g.command("OPEN", "hold%d" % i)
        ev = g.drain()[-1]
        assert ev.success and ev.state == "OPEN"
    run(g, c, AUTO_CLOSE_TIMEOUT_S + 0.2)
    assert g.state in ("CLOSING", "CLOSED")


def test_button_reopens_while_closing():
    g, c = make()
    g.command("OPEN", "r1")
    run(g, c, MOVE_S + 0.1)
    g.command("CLOSE", "r2")
    run(g, c, 0.3)
    g.button()
    assert g.state == "OPENING" and g.drain()[-1].source == "BUTTON"


def test_duplicate_request_not_executed_twice():
    g, c = make()
    g.command("OPEN", "r1")
    run(g, c, MOVE_S + 0.1)
    g.drain()
    g.command("CLOSE", "r2")
    g.command("CLOSE", "r2")
    evs = g.drain()
    assert evs[-1].reason == "DUPLICATE" and evs[-1].success


def test_unknown_command_is_refused():
    g, c = make()
    g.command("RESET", "r1")
    ev = g.drain()[0]
    assert not ev.success and ev.reason == "INVALID_COMMAND" and g.state == "CLOSED"


def test_dead_gate_does_not_answer():
    g, c = make()
    g.ack_commands = False
    g.command("OPEN", "r1")
    assert g.drain() == []
