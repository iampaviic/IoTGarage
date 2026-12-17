"""ocr.read_plate reports the lowest character probability and applies no threshold."""
import types

import numpy as np
import pytest

import ocr

CROP = np.zeros((40, 120, 3), np.uint8)


class FakeModel:
    def __init__(self, text, probs):
        self.text, self.probs = text, probs

    def run(self, rgb, return_confidence=False):
        assert rgb.shape == CROP.shape
        if self.text is None:
            return []
        return [types.SimpleNamespace(plate=list(self.text), char_probs=self.probs)]


@pytest.fixture
def model(monkeypatch):
    def use(text, probs):
        monkeypatch.setattr(ocr, "_model", FakeModel(text, probs))
    return use


def test_confidence_is_the_weakest_character(model):
    # padding "_" is ignored; one doubtful character makes the read doubtful
    model("ZG1234AB__", [0.99] * 7 + [0.61, 0.05, 0.05])
    text, conf = ocr.read_plate(CROP)
    assert text == "ZG1234AB"
    assert conf == pytest.approx(0.61)


def test_no_threshold(model):
    model("ZG1234AB", [0.2] * 8)
    text, conf = ocr.read_plate(CROP)
    assert (text, round(conf, 2)) == ("ZG1234AB", 0.2)
    assert not hasattr(ocr, "MIN_CONFIDENCE")


@pytest.mark.parametrize("text", [None, "ZG1", "___"])
def test_unreadable(model, text):
    model(text, [0.9] * 3)
    assert ocr.read_plate(CROP) is None


def test_croatian_letters_for_display(model):
    model("CK4323T", [0.98] * 7)
    text, _ = ocr.read_plate(CROP)
    assert text == "ČK4323T"                       # shown in logs; gate.py sends CK4323T
    assert ocr.same_plate(text, "CK4323T")
    assert not ocr.same_plate("CK4323T", "CK4328T")
