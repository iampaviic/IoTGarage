"""ALPR pipeline: cameras -> plate detection -> tracking -> OCR -> MJPEG stream.

Supports several cameras (garage entrance / exit). Each camera is listed in
CAMERAS below; frames from all cameras are run through YOLO together as one batch.
Each camera has its own tracker, which follows plates across frames and emits
ONE event per car (the best crop) to OCRWorker.on_plate().

The OCR itself lives in ocr.py (load() + read_plate(crop)); this file only
queues the crops, runs read_plate in a worker thread and handles the result.

Run from the alpr/ folder (inside the container):
    python3 main.py
Options via env vars, e.g.:
    SAVE_CROPS=1 PLATE_CONF=0.5 python3 main.py
    SAVE_CROPS=1 SAVE_ALL_CROPS=1 python3 main.py     # also save raw crops for tuning
    PLATE_LABEL=ZG1234AB python3 main.py              # labelled test crops -> testdata/crops/

Sections:
    1. Config        5. Stream
    2. Camera        6. Drawing & crops
    3. Detector      7. OCR hand-off
    4. Tracker       8. Main loop
"""
import os
import queue
import signal
import sys
import threading
import time
from dataclasses import dataclass, replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
import torch
from ultralytics import YOLO

import ocr                                   # ocr.py next to this file: load(), read_plate(crop)


# ============================================================================
# 1. CONFIG
# ============================================================================
BASE_DIR = Path(__file__).resolve().parent   # the alpr/ folder


def _env(name, default, cast=str):
    value = os.environ.get(name)
    return cast(value) if value is not None else default


# Cameras: name -> device path INSIDE the container.
# run.sh maps each physical camera (stable /dev/v4l/by-id/... path) to these names.
CAMERAS = {
    "entry": "/dev/video-entry",
    # "exit": "/dev/video-exit",     # uncomment when the second camera is connected
}
FRAME_WIDTH = 1280
FRAME_HEIGHT = 720
# No new frame from a camera for this long (unplugged, USB glitch) -> exit with an error,
# so the systemd service (deploy/garage-alpr.service) starts ALPR again with the camera.
CAMERA_TIMEOUT = 10.0

# Detector
# Uses the TensorRT engine if it has been built (see README), otherwise the PyTorch model.
_ENGINE = BASE_DIR / "models" / "plate.engine"
_DEFAULT_MODEL = _ENGINE if _ENGINE.exists() else BASE_DIR / "models" / "plate.pt"
MODEL_PATH = Path(_env("PLATE_MODEL", str(_DEFAULT_MODEL)))
CONF = _env("PLATE_CONF", 0.4, float)    # minimum detection confidence
IMG_SIZE = 640                           # YOLO input size
PAD = 0.10                               # padding around each plate box (10%)
MIN_W = 40                               # ignore plates narrower than this (px)

# Tracking (one tracker per camera). Times are in seconds, not frames,
# because the camera FPS changes with lighting.
IOU_MATCH = 0.3          # min overlap to match a detection to an existing track
MIN_HITS = 3             # detections before a track counts as a real plate
MAX_AGE = 1.3            # drop a track after this long without a detection
SETTLE_TIME = 0.5        # emit when the best crop hasn't clearly improved for this long...
MAX_WAIT = 1.5           # ...or at the latest this long after the plate first appeared
IMPROVE_RATIO = 1.05     # a crop must be 5% better to count as "clearly improved"
REEMIT_WINDOW = 5.0      # a new track where a plate was just emitted is the same car...
REEMIT_IOU = 0.5         # ...if it overlaps the old one at least this much
SHARP_REF = 100.0        # Laplacian variance at which a crop counts as "half sharp"

# OCR hand-off
OCR_QUEUE_SIZE = 8       # max cars waiting for OCR; more than that are dropped (and logged)

# Saving crops (for OCR development)
# PLATE_LABEL: true text of the plate in front of the camera, for recording an OCR
# test set. When set, best crops are saved (SAVE_CROPS is implied) to testdata/crops/
# with the label at the start of the filename: ZG1234AB_entry_..._t0003_0.91.jpg
PLATE_LABEL = _env("PLATE_LABEL", "").strip().upper().replace(" ", "").replace("-", "")
SAVE_CROPS = _env("SAVE_CROPS", "0") == "1" or bool(PLATE_LABEL)  # best crop of every car
SAVE_ALL_CROPS = _env("SAVE_ALL_CROPS", "0") == "1"  # every raw detection (for tuning)
CROP_DIR = BASE_DIR / "crops"                        # unlabelled crops (gitignored)
TESTDATA_CROP_DIR = BASE_DIR / "testdata" / "crops"  # labelled crops (in git)
BEST_CROP_DIR = TESTDATA_CROP_DIR if PLATE_LABEL else CROP_DIR
SAVE_EVERY = 1.0                         # seconds between saved raw crops

# MJPEG stream
HOST = "0.0.0.0"
STREAM_WIDTH = 1280                      # total width of the combined (side-by-side) stream
PORT = _env("PORT", 8000, int)
STREAM_FPS = 30
JPEG_QUALITY = 80


# ============================================================================
# 2. CAMERA
# A background thread reads frames as fast as the camera delivers them and
# keeps only the newest one, so detection never works on stale frames.
# ============================================================================
class Camera:
    def __init__(self, name, device, width=1280, height=720):
        self.name = name
        self.cap = cv2.VideoCapture(device, cv2.CAP_V4L2)
        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        if not self.cap.isOpened():
            raise RuntimeError(f"Could not open camera '{name}' ({device})")
        print(f"[camera:{name}] opened {device}", flush=True)

        self._frame = None
        self._frame_id = 0
        self._last_frame_time = time.time()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        # daemon: a read that hangs (camera unplugged) can't keep the program from exiting
        self._thread = threading.Thread(target=self._loop, name=f"camera-{name}", daemon=True)

    def start(self):
        self._last_frame_time = time.time()
        self._thread.start()
        return self

    def seconds_since_frame(self):
        """Seconds since the last frame (or since start(), before the first one)."""
        return time.time() - self._last_frame_time

    def latest(self):
        """Return (frame, frame_id) of the newest frame (frame is None until the first one)."""
        with self._lock:
            return self._frame, self._frame_id

    def stop(self):
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=3)
        if self._thread.is_alive():        # stuck in read(): releasing now could crash or hang
            print(f"[camera:{self.name}] not responding, not released", flush=True)
            return
        self.cap.release()
        print(f"[camera:{self.name}] stopped", flush=True)

    def _loop(self):
        fails, first = 0, True
        count, t_start = 0, time.time()
        while not self._stop.is_set():
            ok, frame = self.cap.read()
            if not ok:
                fails += 1
                if fails % 30 == 1:
                    print(f"[camera:{self.name}] read failed ({fails} times)", flush=True)
                time.sleep(0.05)
                continue
            if first:
                print(f"[camera:{self.name}] first frame:", frame.shape, flush=True)
                first = False
            with self._lock:
                self._frame = frame
                self._frame_id += 1
            self._last_frame_time = time.time()

            # measure real camera FPS every 5 s
            count += 1
            elapsed = time.time() - t_start
            if elapsed >= 5:
                print(f"[camera:{self.name}] {count / elapsed:.1f} FPS", flush=True)
                count, t_start = 0, time.time()


# ============================================================================
# 3. DETECTOR
# detect_batch(items) -> one list[PlateDetection] per camera frame.
# PlateDetection is what the OCR part consumes.
# ============================================================================
@dataclass
class PlateDetection:
    camera: str           # which camera it came from, e.g. "entry" / "exit"
    crop: np.ndarray      # BGR plate image, cut from the full-res frame
    bbox: tuple           # (x1, y1, x2, y2) padded, in frame coordinates
    confidence: float     # detector confidence, 0..1
    frame_id: int         # frame number within that camera
    timestamp: float      # time.time() when detected
    # filled in by the tracker when the event is emitted:
    track_id: int = -1        # track number within that camera
    first_seen: float = 0.0   # time.time() when the plate first appeared
    num_frames: int = 1       # how many frames the plate was detected in
    score: float = 0.0        # crop quality score (see crop_score)


class PlateDetector:
    def __init__(self, model_path, conf=0.4, imgsz=640, pad=0.10, min_w=40):
        # task must be given explicitly for exported models (.engine), otherwise YOLO guesses
        self.model = YOLO(str(model_path), task="detect")
        self.conf = conf
        self.imgsz = imgsz
        self.pad = pad
        self.min_w = min_w
        backend = "TensorRT" if Path(model_path).suffix == ".engine" else "PyTorch"
        print(f"[detector] loaded {model_path} ({backend}), classes: {self.model.names}",
              flush=True)

    def warmup(self, max_batch=1, width=1280, height=720):
        """Dummy inferences so the first real frames aren't slow.

        Warms up every batch size from 1 to max_batch, because detect_batch gets
        1 or 2 frames depending on which cameras have a new frame, and the first
        call of each batch size is slow (CUDA init / TensorRT shape setup).
        """
        for batch in range(1, max_batch + 1):
            dummy = [np.zeros((height, width, 3), np.uint8)] * batch
            self.model.predict(dummy, imgsz=self.imgsz, verbose=False)
        print(f"[detector] warmed up (batch 1..{max_batch})", flush=True)

    def detect_batch(self, items) -> list[list[PlateDetection]]:
        """items: list of (camera_name, frame, frame_id).

        Runs YOLO on all frames in one call (more efficient on the GPU than one
        call per camera) and returns one list of detections per item, same order.
        """
        if not items:
            return []
        frames = [frame for _, frame, _ in items]
        results = self.model.predict(frames, conf=self.conf, imgsz=self.imgsz, verbose=False)
        ts = time.time()
        return [self._to_detections(res, cam, frame, fid, ts)
                for res, (cam, frame, fid) in zip(results, items)]

    def detect_plates(self, frame, frame_id=0, camera="entry") -> list[PlateDetection]:
        """Single-frame convenience wrapper (e.g. for testing on images)."""
        return self.detect_batch([(camera, frame, frame_id)])[0]

    def _to_detections(self, res, camera, frame, frame_id, ts):
        h, w = frame.shape[:2]
        out = []
        boxes = res.boxes.xyxy.cpu().numpy()   # already in original frame coordinates
        confs = res.boxes.conf.cpu().numpy()
        for (x1, y1, x2, y2), c in zip(boxes, confs):
            bw, bh = x2 - x1, y2 - y1
            if bw < self.min_w:
                continue
            px, py = bw * self.pad, bh * self.pad
            x1, y1 = int(max(0, x1 - px)), int(max(0, y1 - py))
            x2, y2 = int(min(w, x2 + px)), int(min(h, y2 + py))
            crop = frame[y1:y2, x1:x2].copy()  # copy so later drawing doesn't affect it
            out.append(PlateDetection(camera, crop, (x1, y1, x2, y2), float(c), frame_id, ts))
        return out


# ============================================================================
# 4. TRACKER
# One PlateTracker per camera. Matches detections to tracks by box overlap
# (IoU), keeps the best crop of each track and emits it ONCE per car:
#   - when the crop stops improving (car has stopped at the barrier), or
#   - after MAX_WAIT at the latest, or
#   - when the track is lost before that (car drove through quickly).
# A new track at the spot where a car was just emitted (e.g. after the plate
# was briefly covered) is treated as the same car and not emitted again.
# ============================================================================
def iou(a, b):
    """Intersection over union of two (x1, y1, x2, y2) boxes."""
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    if inter == 0:
        return 0.0
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return inter / (area_a + area_b - inter)


def crop_score(det, frame_shape):
    """Higher = better crop for OCR: confident, big, sharp and not cut off."""
    x1, y1, x2, y2 = det.bbox
    h, w = frame_shape[:2]
    gray = cv2.cvtColor(det.crop, cv2.COLOR_BGR2GRAY)
    sharp = cv2.Laplacian(gray, cv2.CV_64F).var()
    sharp_factor = sharp / (sharp + SHARP_REF)           # 0..1, saturates for sharp crops
    score = det.confidence * np.sqrt((x2 - x1) * (y2 - y1)) * sharp_factor
    if x1 <= 0 or y1 <= 0 or x2 >= w or y2 >= h:         # touches the frame edge -> maybe cut off
        score *= 0.5
    return float(score)


@dataclass
class Track:
    track_id: int
    bbox: tuple
    first_seen: float
    last_seen: float
    hits: int = 0                              # frames with a matching detection
    missed: int = 0                            # frames since the last detection (0 = seen now)
    conf: float = 0.0                          # confidence of the latest detection
    best: Optional[PlateDetection] = None      # best crop so far
    best_score: float = -1.0
    best_time: float = 0.0                     # when the best crop last clearly improved
    emitted: bool = False                      # already sent to on_plate (or a duplicate)
    duplicate: bool = False                    # same car as an earlier track -> never sent

    @property
    def confirmed(self):
        return self.hits >= MIN_HITS

    @property
    def state(self):
        if self.duplicate:
            return "dup"
        if self.emitted:
            return "sent"
        return "track" if self.confirmed else "new"


class PlateTracker:
    """Follows plates across frames for ONE camera and emits each car once.

    update() is called once per new frame with that frame's detections and
    returns a (usually empty) list of PlateDetection events, each the best crop
    of one car, ready for on_plate().
    """

    def __init__(self, camera):
        self.camera = camera
        self.tracks: list[Track] = []
        self._recent = []         # (bbox, last_seen) of removed tracks that were emitted
        self._next_id = 1

    def update(self, detections, now, frame_shape) -> list[PlateDetection]:
        self._match(detections, now, frame_shape)

        events, alive = [], []
        for t in self.tracks:
            if t.confirmed and not t.emitted and self._is_repeat(t, now):
                t.emitted = t.duplicate = True
                print(f"[track:{self.camera}] #{t.track_id} same car as a recent track, "
                      f"not sent again", flush=True)

            if now - t.last_seen > MAX_AGE:                      # track lost -> remove
                if t.confirmed and not t.emitted:
                    events.append(self._emit(t, now, "lost"))    # drove through before settling
                if t.emitted:
                    self._recent.append((t.bbox, t.last_seen))
                continue

            if t.confirmed and not t.emitted:
                if now - t.best_time >= SETTLE_TIME:
                    events.append(self._emit(t, now, "settled"))
                elif now - t.first_seen >= MAX_WAIT:
                    events.append(self._emit(t, now, "max wait"))
            alive.append(t)

        self.tracks = alive
        self._recent = [(b, ts) for b, ts in self._recent if now - ts < REEMIT_WINDOW]
        return events

    def _match(self, detections, now, frame_shape):
        """Greedy matching: highest-overlap (track, detection) pairs first."""
        pairs = sorted(((iou(t.bbox, d.bbox), ti, di)
                        for ti, t in enumerate(self.tracks)
                        for di, d in enumerate(detections)), reverse=True)
        used_t, used_d = set(), set()
        for overlap, ti, di in pairs:
            if overlap < IOU_MATCH:
                break
            if ti in used_t or di in used_d:
                continue
            used_t.add(ti)
            used_d.add(di)
            self._add_hit(self.tracks[ti], detections[di], now, frame_shape)

        for ti, t in enumerate(self.tracks):
            if ti not in used_t:
                t.missed += 1

        for di, d in enumerate(detections):                     # unmatched -> new track
            if di not in used_d:
                t = Track(self._next_id, d.bbox, first_seen=now, last_seen=now)
                self._next_id += 1
                self._add_hit(t, d, now, frame_shape)
                self.tracks.append(t)

    def _add_hit(self, t, det, now, frame_shape):
        t.bbox, t.last_seen, t.missed, t.conf = det.bbox, now, 0, det.confidence
        t.hits += 1
        score = crop_score(det, frame_shape)
        if score > t.best_score:
            if score > t.best_score * IMPROVE_RATIO:            # only clear improvements reset
                t.best_time = now                               # the "settled" timer
            t.best, t.best_score = det, score

    def _is_repeat(self, t, now):
        """True if t sits where a car was already emitted a moment ago."""
        others = self._recent + [(o.bbox, o.last_seen) for o in self.tracks
                                 if o is not t and o.emitted]
        return any(now - ts < REEMIT_WINDOW and iou(t.bbox, b) >= REEMIT_IOU
                   for b, ts in others)

    def _emit(self, t, now, reason):
        t.emitted = True
        print(f"[track:{self.camera}] #{t.track_id} emitted ({reason}): "
              f"conf {t.best.confidence:.2f}, {t.hits} frames, "
              f"{now - t.first_seen:.1f}s after first seen", flush=True)
        return replace(t.best, track_id=t.track_id, first_seen=t.first_seen,
                       num_frames=t.hits, score=t.best_score)


# ============================================================================
# 5. STREAM
# MJPEG over HTTP: open http://localhost:PORT in a browser (via SSH tunnel).
# ============================================================================
class MJPEGServer:
    def __init__(self, host="0.0.0.0", port=8000, fps=30):
        self._jpg = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path != "/":            # e.g. /favicon.ico
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                try:
                    while not owner._stop.is_set():
                        jpg = owner._get()
                        if jpg:
                            self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\n"
                                             b"Content-Length: " + str(len(jpg)).encode()
                                             + b"\r\n\r\n" + jpg + b"\r\n")
                        time.sleep(1 / fps)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, *args):       # keep the console quiet
                pass

        self._httpd = ThreadingHTTPServer((host, port), Handler)
        self._httpd.daemon_threads = True
        self._thread = threading.Thread(target=self._httpd.serve_forever, name="http")
        self.port = port

    def start(self):
        self._thread.start()
        print(f"[stream] serving on http://localhost:{self.port}", flush=True)
        return self

    def update(self, jpg_bytes: bytes):
        with self._lock:
            self._jpg = jpg_bytes

    def _get(self):
        with self._lock:
            return self._jpg

    def stop(self):
        self._stop.set()
        self._httpd.shutdown()        # stops serve_forever in the http thread
        self._httpd.server_close()
        self._thread.join(timeout=3)
        print("[stream] stopped", flush=True)


# ============================================================================
# 6. DRAWING & CROPS
# ============================================================================
GREEN, RED = (0, 255, 0), (0, 0, 255)
STATE_COLORS = {                 # BGR
    "new": (160, 160, 160),      # gray:   not confirmed yet
    "track": (0, 255, 255),      # yellow: confirmed, collecting the best crop
    "sent": GREEN,               # green:  emitted to on_plate
    "dup": (255, 128, 0),        # blue:   same car as an earlier track, not sent
}


def draw(frame, tracks, camera_name):
    """Return a copy of the frame with tracked plates and the camera name drawn on it."""
    vis = frame.copy()
    for t in tracks:
        if t.missed:                             # not detected in this frame
            continue
        color = STATE_COLORS[t.state]
        x1, y1, x2, y2 = t.bbox
        cv2.rectangle(vis, (x1, y1), (x2, y2), color, 2)
        cv2.putText(vis, f"#{t.track_id} {t.state} {t.conf:.2f}", (x1, max(0, y1 - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
    cv2.putText(vis, camera_name, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1.0, RED, 2)
    return vis


def combine(views, total_width, fps):
    """Place the camera views side by side, scaled to fit total_width."""
    tile_w = total_width // len(views)
    tiles = []
    for v in views:
        h, w = v.shape[:2]
        tiles.append(cv2.resize(v, (tile_w, int(h * tile_w / w))))
    tile_h = min(t.shape[0] for t in tiles)
    out = cv2.hconcat([t[:tile_h] for t in tiles])
    cv2.putText(out, f"detector {fps:.1f} FPS", (10, out.shape[0] - 15),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, RED, 2)
    return out


def save_crops(detections):
    """Raw crops of every detection (SAVE_ALL_CROPS), for tuning."""
    for i, d in enumerate(detections):
        name = f"raw_{d.camera}_{d.frame_id:06d}_{i}_{d.confidence:.2f}.jpg"
        cv2.imwrite(str(CROP_DIR / name), d.crop)


def save_best_crop(det):
    """The crop that was emitted for one car (SAVE_CROPS / PLATE_LABEL)."""
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(det.timestamp))
    name = f"{det.camera}_{stamp}_t{det.track_id:04d}_{det.confidence:.2f}.jpg"
    if PLATE_LABEL:
        name = f"{PLATE_LABEL}_{name}"
    cv2.imwrite(str(BEST_CROP_DIR / name), det.crop)


# ============================================================================
# 7. OCR HAND-OFF
# Detection -> OCR interface:
#   - the main loop calls ocr_worker.on_plate(det) once per car (best crop);
#     it only puts det into a bounded queue and returns immediately
#   - a worker thread takes items off the queue and calls ocr.read_plate(crop)
#   - the result goes to handle_result()
# A slow or crashing OCR can therefore never slow down or stop detection.
# ============================================================================
def handle_result(det: PlateDetection, result, ocr_time):
    """Called in the OCR thread for every car after read_plate.

    result: (text, confidence) from read_plate, or None if unreadable.
    This is the place to pass the plate on (barrier logic, backend, database...).
    """
    tag = f"[ocr] {det.camera} track #{det.track_id}"
    if result is None:
        print(f"{tag}: unreadable ({ocr_time * 1000:.0f} ms)", flush=True)
        return
    text, conf = result
    print(f"{tag}: {text} (conf {conf:.2f}, {ocr_time * 1000:.0f} ms)", flush=True)
    # TODO: send (det.camera, text, det.timestamp) to whatever opens the barrier / logs entries


class OCRWorker:
    _STOP = object()                   # sentinel that tells the worker to exit

    def __init__(self, maxsize=8):
        self._q = queue.Queue(maxsize=maxsize)
        # daemon: a hanging read_plate can't keep the program alive on shutdown
        self._thread = threading.Thread(target=self._loop, name="ocr", daemon=True)

    def start(self):
        self._thread.start()
        return self

    def on_plate(self, det: PlateDetection):
        """Hand one car to OCR. Never blocks."""
        try:
            self._q.put_nowait(det)
        except queue.Full:
            print(f"[ocr] queue full, dropped {det.camera} track #{det.track_id}", flush=True)

    def stop(self):
        try:
            self._q.put(self._STOP, timeout=1)
        except queue.Full:
            pass                       # worker is stuck; the daemon thread dies with the process
        self._thread.join(timeout=3)
        print("[ocr] stopped", flush=True)

    def _loop(self):
        try:
            ocr.load()                 # load the OCR model once, in this thread
            print("[ocr] ready", flush=True)
        except Exception as e:
            print(f"[ocr] load failed: {e!r} (crops will still be queued and logged)", flush=True)

        while True:
            det = self._q.get()
            if det is self._STOP:
                break
            t0 = time.time()
            try:
                result = ocr.read_plate(det.crop)
            except Exception as e:     # one bad crop must not kill the worker
                print(f"[ocr] read_plate error on {det.camera} track #{det.track_id}: {e!r}",
                      flush=True)
                continue
            try:
                handle_result(det, result, time.time() - t0)
            except Exception as e:
                print(f"[ocr] handle_result error: {e!r}", flush=True)


# ============================================================================
# 8. MAIN LOOP
# ============================================================================
def _on_sigterm(*_):          # treat `docker stop` like Ctrl+C
    raise KeyboardInterrupt


def main():
    """Returns the exit code: 0 after Ctrl+C / docker stop, 1 when a camera stopped sending frames."""
    signal.signal(signal.SIGTERM, _on_sigterm)
    print("CUDA available:", torch.cuda.is_available(), flush=True)

    detector = PlateDetector(MODEL_PATH, conf=CONF, imgsz=IMG_SIZE, pad=PAD, min_w=MIN_W)
    detector.warmup(len(CAMERAS), FRAME_WIDTH, FRAME_HEIGHT)
    if SAVE_ALL_CROPS:
        CROP_DIR.mkdir(exist_ok=True)
    if SAVE_CROPS:
        BEST_CROP_DIR.mkdir(parents=True, exist_ok=True)
        label = f", label {PLATE_LABEL}" if PLATE_LABEL else ""
        print(f"[crops] saving best crops to {BEST_CROP_DIR.relative_to(BASE_DIR)}/{label}",
              flush=True)

    cameras, server, exit_code = [], None, 0
    ocr_worker = OCRWorker(OCR_QUEUE_SIZE).start()
    try:
        for name, device in CAMERAS.items():
            cameras.append(Camera(name, device, FRAME_WIDTH, FRAME_HEIGHT).start())
        server = MJPEGServer(HOST, PORT, STREAM_FPS).start()
        print("Running. Ctrl+C to stop.", flush=True)

        trackers = {cam.name: PlateTracker(cam.name) for cam in cameras}
        last_ids = {cam.name: 0 for cam in cameras}
        views = {cam.name: None for cam in cameras}   # latest annotated frame per camera
        last_save, fps = 0.0, 0.0
        while True:
            stale = [cam.name for cam in cameras if cam.seconds_since_frame() > CAMERA_TIMEOUT]
            if stale:
                print(f"[camera:{','.join(stale)}] no frames for {CAMERA_TIMEOUT:.0f} s, "
                      f"exiting (the garage-alpr service starts ALPR again)", flush=True)
                exit_code = 1
                break

            # collect a new frame from every camera that has one
            items = []
            for cam in cameras:
                frame, fid = cam.latest()
                if frame is not None and fid != last_ids[cam.name]:
                    last_ids[cam.name] = fid
                    items.append((cam.name, frame, fid))
            if not items:                            # no new frames yet
                time.sleep(0.002)
                continue

            t0 = time.time()
            batch_detections = detector.detect_batch(items)
            dt = time.time() - t0
            fps = 0.9 * fps + 0.1 * (1 / dt) if fps else 1 / dt

            now = time.time()
            all_detections = []
            for (name, frame, _), detections in zip(items, batch_detections):
                tracker = trackers[name]
                events = tracker.update(detections, now, frame.shape)
                views[name] = draw(frame, tracker.tracks, name)
                all_detections.extend(detections)

                for event in events:                 # one event = one car
                    if SAVE_CROPS:
                        save_best_crop(event)
                    try:
                        ocr_worker.on_plate(event)
                    except Exception as e:           # OCR problems must not stop detection
                        print(f"[on_plate] error: {e!r}", flush=True)

            if SAVE_ALL_CROPS and all_detections and time.time() - last_save > SAVE_EVERY:
                save_crops(all_detections)
                last_save = time.time()

            ready = [v for v in views.values() if v is not None]
            ok, jpg = cv2.imencode(".jpg", combine(ready, STREAM_WIDTH, fps),
                                   [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
            if ok:
                server.update(jpg.tobytes())

    except KeyboardInterrupt:
        print("\nShutting down...", flush=True)
    finally:
        if server:
            server.stop()
        for cam in cameras:
            cam.stop()
        ocr_worker.stop()
        print("Stopped cleanly." if exit_code == 0 else "Stopped (camera lost).", flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())