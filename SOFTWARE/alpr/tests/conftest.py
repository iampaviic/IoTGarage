"""Lets the tests import the ALPR pipeline (main.py, gate.py, ocr.py) without a Jetson.

torch, ultralytics and fast_plate_ocr are only needed on the Jetson; where they are not
installed, empty stand-ins are registered. Tests replace YOLO and the OCR model with fakes.
"""
import importlib
import sys
import types
from pathlib import Path

ALPR_DIR = Path(__file__).resolve().parents[1]
if str(ALPR_DIR) not in sys.path:
    sys.path.insert(0, str(ALPR_DIR))


class _Missing:
    """Stand-in for a class of a package that is not installed."""

    def __init__(self, *args, **kwargs):
        raise RuntimeError("not installed here: replace it with a fake in the test")


def _stub_if_missing(name, **attrs):
    try:
        importlib.import_module(name)
    except ImportError:
        sys.modules[name] = types.SimpleNamespace(**attrs)


_stub_if_missing("torch", cuda=types.SimpleNamespace(is_available=lambda: False))
_stub_if_missing("ultralytics", YOLO=_Missing)
_stub_if_missing("fast_plate_ocr", LicensePlateRecognizer=_Missing)
