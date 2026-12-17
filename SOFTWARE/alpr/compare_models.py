"""Compare the PyTorch model (plate.pt) with the TensorRT engine (plate.engine).

Runs both models on the same frames and reports:
  - whether they find the same plates (box overlap, confidence difference)
  - how fast each one is, for batch 1 and batch 2

Usage (from the alpr/ folder; stop main.py first, only one program can use the camera):
    sudo ./run.sh python3 compare_models.py                    # 50 frames from the entry camera
    sudo ./run.sh python3 compare_models.py --frames 100
    sudo ./run.sh python3 compare_models.py --images frames/   # or a folder of full frames
While frames are captured, hold the plate in view and move it around.
"""
import argparse
import time
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

BASE_DIR = Path(__file__).resolve().parent
CONF = 0.4         # same as main.py
IMG_SIZE = 640
MATCH_IOU = 0.5    # boxes overlapping at least this much count as the same plate


def iou(a, b):
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter == 0:
        return 0.0
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return inter / (area_a + area_b - inter)


def grab_frames(device, n, interval=0.2):
    cap = cv2.VideoCapture(device, cv2.CAP_V4L2)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    if not cap.isOpened():
        raise SystemExit(f"Could not open {device} (is main.py still running?)")
    print(f"Capturing {n} frames from {device}, hold the plate in view and move it...")
    frames, next_t = [], 0.0
    while len(frames) < n:
        ok, frame = cap.read()
        if ok and time.time() >= next_t:
            frames.append(frame)
            next_t = time.time() + interval
    cap.release()
    return frames


def load_images(folder):
    files = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in (".jpg", ".png"))
    if not files:
        raise SystemExit(f"No .jpg/.png images in {folder}")
    return [cv2.imread(str(p)) for p in files]


def detect(model, frame):
    r = model.predict(frame, conf=CONF, imgsz=IMG_SIZE, verbose=False)[0]
    return r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy()


def time_model(model, frames, batch, reps=30):
    """Average milliseconds per predict() call with `batch` frames per call."""
    batches = [[frames[(i * batch + j) % len(frames)] for j in range(batch)] for i in range(reps)]
    for b in batches[:3]:                                   # warmup
        model.predict(b, conf=CONF, imgsz=IMG_SIZE, verbose=False)
    t0 = time.time()
    for b in batches:
        model.predict(b, conf=CONF, imgsz=IMG_SIZE, verbose=False)
    return (time.time() - t0) / reps * 1000


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--pt", default=str(BASE_DIR / "models" / "plate.pt"))
    ap.add_argument("--engine", default=str(BASE_DIR / "models" / "plate.engine"))
    ap.add_argument("--images", help="folder of full camera frames instead of capturing")
    ap.add_argument("--camera", default="/dev/video-entry")
    ap.add_argument("--frames", type=int, default=50)
    args = ap.parse_args()

    frames = load_images(args.images) if args.images else grab_frames(args.camera, args.frames)
    print(f"{len(frames)} frames\n")

    pt = YOLO(args.pt, task="detect")
    engine = YOLO(args.engine, task="detect")

    # --- detections ---
    n_pt = n_engine = matched = missed = extra = 0
    ious, conf_diffs = [], []
    for frame in frames:
        boxes_pt, conf_pt = detect(pt, frame)
        boxes_en, conf_en = detect(engine, frame)
        n_pt += len(boxes_pt)
        n_engine += len(boxes_en)
        used = set()
        for bp, cp in zip(boxes_pt, conf_pt):
            best, best_j = 0.0, None
            for j, be in enumerate(boxes_en):
                if j not in used and iou(bp, be) > best:
                    best, best_j = iou(bp, be), j
            if best_j is not None and best >= MATCH_IOU:
                used.add(best_j)
                matched += 1
                ious.append(best)
                conf_diffs.append(abs(cp - conf_en[best_j]))
            else:
                missed += 1                   # plate found by .pt but not by the engine
        extra += len(boxes_en) - len(used)    # plates found only by the engine

    print("Detections")
    print(f"  plates found:      pt {n_pt}, engine {n_engine}")
    print(f"  matched:           {matched}")
    print(f"  only in pt:        {missed}")
    print(f"  only in engine:    {extra}")
    if matched:
        print(f"  box overlap (IoU): mean {np.mean(ious):.3f}, min {np.min(ious):.3f}")
        print(f"  confidence diff:   mean {np.mean(conf_diffs):.3f}, max {np.max(conf_diffs):.3f}")

    # --- speed ---
    print("\nSpeed (ms per predict call, incl. pre/post-processing)")
    for batch in (1, 2):
        ms_pt = time_model(pt, frames, batch)
        ms_en = time_model(engine, frames, batch)
        print(f"  batch {batch}:  pt {ms_pt:6.1f} ms ({1000 / ms_pt:5.1f} FPS)   "
              f"engine {ms_en:6.1f} ms ({1000 / ms_en:5.1f} FPS)   x{ms_pt / ms_en:.1f}")


if __name__ == "__main__":
    main()