"""main.py: tracker events, OCR worker and the main loop report what contract 2.1 asks for.

No camera, GPU or OCR model: a fake camera serves frames with a white "plate" blob,
a fake YOLO finds such blobs, and a fake Gate records what would go to ThingsBoard.
"""
import threading
import time

import cv2
import numpy as np
import pytest

import main

RNG = np.random.RandomState(0)
CROP = RNG.randint(0, 255, (40, 120, 3)).astype(np.uint8)


class FakeGate:
    """Records the calls OCRWorker and main() make; handle() of OFFLINE plates fails."""
    OFFLINE = "OFFLINE1"

    def __init__(self, regions=None):
        self.regions = regions
        self.calls = []
        self.lock = threading.Lock()

    def _rec(self, *call):
        with self.lock:
            self.calls.append(call)

    def handle(self, region, text, conf):
        self._rec("handle", region, text, conf)
        return "offline" if text == self.OFFLINE else "sent"

    def present(self, region, text):
        self._rec("present", region, text)
        return "sent"

    def left(self, region, text):
        self._rec("left", region, text)
        return "sent"

    def health(self, uptime_s, version, camera_ok):
        self._rec("health", uptime_s, version, camera_ok)
        return True

    def close(self):
        pass

    def of(self, kind):
        with self.lock:
            return [c[1:] for c in self.calls if c[0] == kind]


# ---------------------------------------------------------------- tracker
def run_tracker(visible_until, end, step=0.1):
    """One car at a fixed spot, detected every frame until visible_until."""
    tracker = main.PlateTracker("entry")
    events = []
    for i in range(int(round(end / step))):
        now = i * step
        dets = []
        if now < visible_until:
            dets = [main.PlateDetection("entry", CROP, (100, 100, 220, 140), 0.9, i, now)]
        for e in tracker.update(dets, now, (1080, 960, 3)):
            events.append((e.event, now, e.track_id))
    return events


def test_tracker_emits_plate_present_and_left():
    events = run_tracker(visible_until=9.0, end=13.0)
    kinds = [k for k, _, _ in events]
    assert kinds == ["plate", "present", "present", "left"]
    times = [t for _, t, _ in events]
    assert times[0] == pytest.approx(main.SETTLE_TIME, abs=0.15)
    assert times[1] == pytest.approx(times[0] + main.PRESENT_EVERY, abs=0.15)
    assert times[2] == pytest.approx(times[1] + main.PRESENT_EVERY, abs=0.15)
    # last seen at 8.9 s; "left" after MAX_AGE + LEAVE_GRACE (+ one frame)
    assert times[3] == pytest.approx(8.9 + main.MAX_AGE + main.LEAVE_GRACE, abs=0.25)
    assert {car for _, _, car in events} == {1}


def test_no_present_for_a_car_that_drives_through():
    events = run_tracker(visible_until=0.35, end=4.0)
    assert [k for k, _, _ in events] == ["plate", "left"]


# ---------------------------------------------------------------- OCR worker
def det(camera, track_id, event="plate", marker=0):
    crop = CROP.copy()
    crop[0, 0, 0] = marker
    return main.PlateDetection(camera, crop, (0, 0, 120, 40), 0.9, 1, 0.0,
                               event=event, track_id=track_id)


def fake_read_plate(crop):
    marker = int(crop[0, 0, 0])
    if marker == 1:
        return "ČK4323T", 0.97
    if marker == 2:
        return None
    if marker == 3:
        raise RuntimeError("OCR crashed")
    if marker == 4:
        return FakeGate.OFFLINE, 0.9
    raise AssertionError(marker)


@pytest.fixture
def worker(monkeypatch):
    monkeypatch.setattr(main, "Gate", FakeGate)
    monkeypatch.setattr(main.ocr, "load", lambda: None)
    monkeypatch.setattr(main.ocr, "read_plate", fake_read_plate)
    w = main.OCRWorker(32, {"entry": None, "exit": None}).start()
    yield w
    w.stop()


def test_worker_reports_reads_unreadable_present_and_left(worker):
    for d in [det("entry", 1, marker=1),            # read
              det("entry", 1, "present"),
              det("exit", 2, marker=2),             # unreadable
              det("exit", 2, "present"),
              det("entry", 1, "left"),
              det("exit", 2, "left"),
              det("exit", 3, marker=3),             # OCR error -> unreadable
              det("entry", 9, "present"),           # never read: nothing to report
              det("entry", 9, "left"),
              det("exit", 4, marker=4),             # ThingsBoard offline for this read
              det("exit", 4, "present"),
              det("exit", 4, "left")]:
        worker.on_plate(d)
    worker.stop()
    g = worker.gate
    assert g.regions == ["entry", "exit"]
    assert g.calls == [
        ("handle", "entry", "ČK4323T", 0.97),
        ("present", "entry", "ČK4323T"),
        ("handle", "exit", "", 0.0),
        ("present", "exit", ""),
        ("left", "entry", "ČK4323T"),
        ("left", "exit", ""),
        ("handle", "exit", "", 0.0),
        ("handle", "exit", FakeGate.OFFLINE, 0.9),
    ]


# ---------------------------------------------------------------- main loop
BG = 60


class FakeYOLO:
    def __init__(self, path, task=None):
        self.names = {0: "plate"}

    def predict(self, frames, conf=0.4, imgsz=640, verbose=False):
        return [self._boxes(f) for f in frames]

    @staticmethod
    def _boxes(frame):
        mask = (np.abs(frame.astype(np.int16) - BG).max(axis=2) > 10).astype(np.uint8)
        n, _, stats, _ = cv2.connectedComponentsWithStats(mask)
        boxes = [(x, y, x + w, y + h) for x, y, w, h, area in stats[1:] if area >= 500]
        xyxy = np.asarray(boxes, np.float32).reshape(-1, 4)
        conf = np.full(len(boxes), 0.9, np.float32)
        arr = lambda a: type("A", (), {"cpu": lambda s: s, "numpy": lambda s: a})()
        return type("R", (), {"boxes": type("B", (), {"xyxy": arr(xyxy), "conf": arr(conf)})()})()


class FakeCamera:
    """Serves ~30 frames/s: a plate in the exit (right) half from 0.2 s to plate_until."""
    plate_until, duration, stale = 1.6, 3.0, False

    def __init__(self, name, device, width=1280, height=720):
        self.name, self.w, self.h = name, width, height
        self.fid, self.last, self.frame = 0, 0.0, None
        self.last_frame_time = -1e9 if self.stale else time.monotonic()

    def start(self):
        self.t0 = time.monotonic()
        return self

    def latest(self):
        t = time.monotonic() - self.t0
        if t > self.duration:
            raise KeyboardInterrupt           # ends main() the way Ctrl+C does
        if self.stale or (self.frame is not None and t - self.last < 1 / 30):
            return self.frame, self.fid
        f = np.full((self.h, self.w, 3), BG, np.uint8)
        if 0.2 <= t < self.plate_until:
            f[500:560, 1400:1600] = CROP[:1, :1].repeat(60, 0).repeat(200, 1)
            f[505:555, 1410:1590] = 255
            f[520:540, 1420:1580:8] = 0       # some "characters", so the crop is sharp
        self.frame, self.fid, self.last = f, self.fid + 1, t
        self.last_frame_time = time.monotonic()
        return f, self.fid

    def stop(self):
        pass


@pytest.fixture
def pipeline(monkeypatch):
    gates = []

    def make_gate(regions=None):
        gates.append(FakeGate(regions))
        return gates[-1]

    monkeypatch.setattr(main, "Gate", make_gate)
    monkeypatch.setattr(main, "Camera", FakeCamera)
    monkeypatch.setattr(main, "YOLO", FakeYOLO)
    monkeypatch.setattr(main.ocr, "load", lambda: None)
    monkeypatch.setattr(main.ocr, "read_plate", lambda crop: ("ZG1234AB", 0.97))
    monkeypatch.setattr(main, "HOST", "127.0.0.1")
    monkeypatch.setattr(main, "PORT", 0)
    monkeypatch.setattr(main, "SAVE_CROPS", False)
    monkeypatch.setattr(main, "SAVE_ALL_CROPS", False)
    monkeypatch.setattr(main, "PRESENT_EVERY", 0.4)
    monkeypatch.setattr(main, "MAX_AGE", 0.3)
    monkeypatch.setattr(main, "LEAVE_GRACE", 0.2)
    monkeypatch.setattr(main, "HEALTH_EVERY", 0.3)
    monkeypatch.setattr(main, "CAMERA_TIMEOUT", 0.5)

    def run(**camera):
        settings = dict(plate_until=1.6, duration=3.0, stale=False)
        settings.update(camera)
        for k, v in settings.items():
            monkeypatch.setattr(FakeCamera, k, v)
        main.main()
        return gates[-1]

    return run


def test_main_loop_reports_a_car_at_the_exit_and_health(pipeline):
    g = pipeline()
    assert g.regions == ["entry", "exit"]
    assert g.of("handle") == [("exit", "ZG1234AB", 0.97)]
    assert len(g.of("present")) >= 1
    assert set(g.of("present")) == {("exit", "ZG1234AB")}
    assert g.of("left") == [("exit", "ZG1234AB")]
    kinds = [c[0] for c in g.calls if c[0] != "health"]
    assert kinds[0] == "handle" and kinds[-1] == "left"
    health = g.of("health")
    assert len(health) >= 4
    assert all(version == main.VERSION and ok for _, version, ok in health)
    assert [u for u, _, _ in health] == sorted(u for u, _, _ in health)


def test_health_says_when_the_camera_stops(pipeline):
    g = pipeline(stale=True, duration=0.8)
    assert g.of("health")
    assert not any(ok for _, _, ok in g.of("health"))
