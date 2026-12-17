"""PresenceWatcher: the camera replaces a vehicle sensor at the barrier.

Frames are rendered synthetically (plate_detector.synth) from a fixed camera,
so the real plate detector decides whether a vehicle is at the gate.
"""

import random

from edge_service.alpr_service import FrameSource, PresenceWatcher, SimCameraSource
from edge_service.config import EdgeConfig, GateCameraConfig
from garage_contract import validate
from plate_detector.synth import SceneParams, render_scene


class Lane(FrameSource):
    """One gate's camera: an empty lane or a car with a plate at the stop line."""

    def __init__(self):
        self.plate = None
        self.unplugged = False
        self.rng = random.Random(7)

    def frame(self, gate):
        if self.unplugged:
            raise IOError("camera unplugged")
        params = SceneParams.fixed_camera()
        if self.plate is None:
            return render_scene(rng=self.rng, params=params, with_plate=False).image
        return render_scene(plate=self.plate, rng=self.rng, params=params).image


def make(gates=None, source=None):
    cfg = EdgeConfig()
    cfg.alpr.gates = gates or {"entrance": GateCameraConfig("entrance-camera", camera="0")}
    sent = []
    lane = source or Lane()
    watcher = PresenceWatcher(cfg, lane, lambda t, p, r=False: sent.append((t, p, r)))
    return watcher, lane, sent


def steps(watcher, n, gate="entrance"):
    for _ in range(n):
        watcher.step(gate)


def test_vehicle_arrives_and_leaves():
    w, lane, sent = make()
    steps(w, 6)
    assert [p["vehiclePresent"] for _, p, _ in sent] == [False]   # empty lane decided after 6 frames
    lane.plate = "ZG1234AB"
    steps(w, 2)
    assert len(sent) == 1                                        # two frames are not enough
    steps(w, 1)
    topic, payload, retain = sent[-1]
    assert topic == "garage/alpr/entrance/presence" and retain
    assert payload["vehiclePresent"] is True and payload["detectionConfidence"] >= 0.75
    validate("vehicle_presence", payload)
    lane.plate = None
    steps(w, 5)
    assert sent[-1][1]["vehiclePresent"] is True                 # short dropout is ignored
    steps(w, 1)
    assert sent[-1][1]["vehiclePresent"] is False and len(sent) == 3


def test_camera_error_keeps_the_last_state():
    w, lane, sent = make()
    lane.plate = "ZG1234AB"
    steps(w, 3)
    lane.unplugged = True
    steps(w, 10)
    assert w.present["entrance"] is True and len(sent) == 1


def test_one_camera_for_both_gates_watches_only_one():
    w, _, _ = make(gates={"entrance": GateCameraConfig("entrance-camera"),
                          "exit": GateCameraConfig("exit-camera")})
    assert w.gates == ["entrance"]
    w, _, _ = make(gates={"entrance": GateCameraConfig("entrance-camera", presence=False),
                          "exit": GateCameraConfig("exit-camera")})
    assert w.gates == ["exit"]                                   # the moved camera is at the exit
    w, _, _ = make(gates={"entrance": GateCameraConfig("entrance-camera", camera="0"),
                          "exit": GateCameraConfig("exit-camera", camera="1")})
    assert w.gates == ["entrance", "exit"]


def test_simulated_camera_reports_the_simulated_vehicle():
    sim = SimCameraSource(seed=1)
    w, _, sent = make(source=sim)
    sim.on_sim_vehicle("garage/sim/vehicle/entrance", {"plate": "ST555B", "quality": "unreadable"})
    steps(w, 3)
    assert sent[-1][1]["vehiclePresent"] is True                 # even when the plate cannot be read
    sim.on_sim_vehicle("garage/sim/vehicle/entrance", {"plate": None})
    steps(w, 6)
    assert sent[-1][1]["vehiclePresent"] is False
