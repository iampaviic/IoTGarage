"""gate.py sends what communication contract 2.1 asks for, over a fake MQTT client."""
import json
import types

import pytest

import gate


class FakeClient:
    """Records what would be published; broker_accepts() plays the broker's CONNACK."""

    def __init__(self, *args, **kwargs):
        self.published = []
        self.connected = False
        self.username = None
        self.tls = None

    def username_pw_set(self, username, password=None):
        self.username = username

    def tls_set(self, **kwargs):
        self.tls = kwargs

    def reconnect_delay_set(self, *args):
        pass

    def connect_async(self, host, port, keepalive=60):
        self.address = (host, port)

    def loop_start(self):
        pass

    def loop_stop(self):
        pass

    def disconnect(self):
        self.connected = False

    def is_connected(self):
        return self.connected

    def publish(self, topic, payload, qos=0):
        self.published.append((topic, json.loads(payload), qos))
        return types.SimpleNamespace(rc=0)

    def broker_accepts(self):
        self.connected = True
        self.on_connect(self, None, None, types.SimpleNamespace(is_failure=False), None)

    def take(self):
        out, self.published = self.published, []
        return out


FAKE_MQTT = types.SimpleNamespace(Client=FakeClient, MQTT_ERR_SUCCESS=0,
                                  CallbackAPIVersion=types.SimpleNamespace(VERSION2=2))
GW = "v1/gateway/telemetry"
OWN = "v1/devices/me/telemetry"


@pytest.fixture
def clock(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(gate, "time", types.SimpleNamespace(monotonic=lambda: now[0]))
    return now


@pytest.fixture
def make_gate(monkeypatch, clock):
    monkeypatch.setattr(gate, "mqtt", FAKE_MQTT)
    monkeypatch.setattr(gate, "TB_ENABLED", True)
    monkeypatch.setattr(gate, "TB_TOKEN", "test-token")
    monkeypatch.setattr(gate, "TB_TLS", False)
    monkeypatch.setattr(gate, "TB_GATEWAY", True)
    monkeypatch.setattr(gate, "COOLDOWN_S", 10.0)

    def make(regions=("entry", "exit"), connected=True):
        g = gate.Gate(list(regions))
        if connected:
            g.tb.c.broker_accepts()
            g.tb.c.take()                     # drop the connect announcements
        return g, g.tb.c

    return make


@pytest.mark.parametrize("raw, sent", [
    ("ZG1234AB", "ZG1234AB"),
    ("zg 1234-ab", "ZG1234AB"),
    ("ČK4323T", "CK4323T"),
    ("ĐA123B", "DA123B"),
    ("KŽ55A", "KZ55A"),
    ("ŠI 12-AB", "SI12AB"),
    ("", ""),
    (None, ""),
])
def test_plates_go_out_as_ascii(raw, sent):
    assert gate.normalize(raw) == sent


def test_gateway_announces_ramp_devices_after_every_connect(make_gate):
    g, c = make_gate(connected=False)
    c.broker_accepts()
    c.broker_accepts()                        # reconnect: ThingsBoard needs them again
    announced = [(t, p, q) for t, p, q in c.published]
    assert announced == [("v1/gateway/connect", {"device": "ALPR-Entrance"}, 1),
                         ("v1/gateway/connect", {"device": "ALPR-Exit"}, 1)] * 2
    assert c.username == "test-token"


def test_read_goes_to_the_ramp_device(make_gate):
    g, c = make_gate()
    assert g.handle("entry", "ČK4323T", 0.97234) == "sent"
    assert g.handle("exit", "ZG1234AB", 0.5) == "sent"
    assert c.take() == [
        (GW, {"ALPR-Entrance": [{"plate": "CK4323T", "conf": 0.972}]}, 1),
        (GW, {"ALPR-Exit": [{"plate": "ZG1234AB", "conf": 0.5}]}, 1),
    ]


def test_no_threshold_in_the_alpr(make_gate):
    g, c = make_gate()
    assert g.handle("entry", "ZG1234AB", 0.12) == "sent"
    assert c.take()[0][1] == {"ALPR-Entrance": [{"plate": "ZG1234AB", "conf": 0.12}]}


def test_unreadable_car_is_reported_every_time(make_gate):
    g, c = make_gate()
    assert g.handle("exit", "", 0.0) == "sent"
    assert g.handle("exit", "", 0.0) == "sent"    # the tracker says it's another car
    assert c.take() == [(GW, {"ALPR-Exit": [{"plate": "", "conf": 0.0}]}, 1)] * 2


def test_same_plate_not_resent_within_cooldown_unless_it_left(make_gate, clock):
    g, c = make_gate()
    assert g.handle("entry", "ZG1234AB", 0.97) == "sent"
    clock[0] += 5
    assert g.handle("entry", "ZG1234AB", 0.98) == "skipped"
    assert g.handle("exit", "ZG1234AB", 0.98) == "sent"      # other ramp
    assert g.left("entry", "ZG1234AB") == "sent"
    assert g.handle("entry", "ZG1234AB", 0.96) == "sent"     # came back after leaving
    clock[0] += 10
    assert g.handle("exit", "ZG1234AB", 0.95) == "sent"      # cooldown over
    sent = [p for _, p, _ in c.take()]
    assert sent == [
        {"ALPR-Entrance": [{"plate": "ZG1234AB", "conf": 0.97}]},
        {"ALPR-Exit": [{"plate": "ZG1234AB", "conf": 0.98}]},
        {"ALPR-Entrance": [{"left": "ZG1234AB"}]},
        {"ALPR-Entrance": [{"plate": "ZG1234AB", "conf": 0.96}]},
        {"ALPR-Exit": [{"plate": "ZG1234AB", "conf": 0.95}]},
    ]


def test_present_and_left(make_gate):
    g, c = make_gate()
    assert g.present("entry", "ČK4323T") == "sent"
    assert g.present("exit", "") == "sent"
    assert g.left("entry", "ČK4323T") == "sent"
    assert g.left("exit", "") == "sent"
    assert c.take() == [
        (GW, {"ALPR-Entrance": [{"present": "CK4323T"}]}, 1),
        (GW, {"ALPR-Exit": [{"present": ""}]}, 1),
        (GW, {"ALPR-Entrance": [{"left": "CK4323T"}]}, 1),
        (GW, {"ALPR-Exit": [{"left": ""}]}, 1),
    ]


def test_health_is_the_gateways_own_telemetry(make_gate):
    g, c = make_gate()
    assert g.health(3600.7, "2.1.0", True) is True
    assert c.take() == [(OWN, {"uptimeS": 3600, "version": "2.1.0", "cameraOk": True}, 1)]


def test_offline_sends_nothing_and_keeps_no_cooldown(make_gate):
    g, c = make_gate(connected=False)
    assert g.handle("entry", "ZG1234AB", 0.97) == "offline"
    assert g.present("entry", "ZG1234AB") == "offline"
    assert g.left("entry", "ZG1234AB") == "offline"
    assert g.health(1, "2.1.0", True) is False
    assert c.published == []
    c.broker_accepts()
    c.take()
    assert g.handle("entry", "ZG1234AB", 0.97) == "sent"     # the next read gets through


def test_device_mode_without_gateway_api(make_gate, monkeypatch):
    monkeypatch.setattr(gate, "TB_GATEWAY", False)
    g, c = make_gate(connected=False)
    c.broker_accepts()
    g.handle("entry", "ZG1234AB", 0.97)
    g.left("entry", "ZG1234AB")
    assert c.take() == [(OWN, {"plate": "ZG1234AB", "conf": 0.97}, 1),
                        (OWN, {"left": "ZG1234AB"}, 1)]


def test_dry_run_without_thingsboard(monkeypatch, clock):
    monkeypatch.setattr(gate, "TB_ENABLED", False)
    g = gate.Gate(["entry"])
    assert g.tb is None
    assert g.handle("entry", "ZG1234AB", 0.97) == "dry_run"
    assert g.handle("entry", "ZG1234AB", 0.97) == "skipped"
    assert g.present("entry", "ZG1234AB") == "dry_run"
    assert g.left("entry", "") == "dry_run"
    assert g.health(1, "2.1.0", False) is True


def test_unknown_region_keeps_its_name(make_gate):
    g, c = make_gate(regions=("lane3",), connected=False)
    c.broker_accepts()
    g.handle("lane3", "ZG1234AB", 0.9)
    assert c.take() == [("v1/gateway/connect", {"device": "lane3"}, 1),
                        (GW, {"lane3": [{"plate": "ZG1234AB", "conf": 0.9}]}, 1)]
