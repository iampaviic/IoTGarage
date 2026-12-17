"""OCR part of the ALPR pipeline: plate crop -> plate text.

main.py uses exactly two functions from this file:

    load()
        Called once at startup, in the OCR worker thread. Load the OCR model
        here (not at import time) so main.py starts quickly.

    read_plate(crop) -> (text, confidence) | None
        crop:   BGR image (numpy array, uint8, H x W x 3) of one plate, cut from
                the full-res camera frame with ~10% padding around the plate.
                It's the best crop of one car, chosen by the tracker.
        return: (text, confidence) with text e.g. "ZG1234AB" and confidence 0..1,
                or None if the plate can't be read (fewer than 4 characters).
                confidence is the LOWEST character probability, not the average: one
                doubtful character makes the whole read doubtful (contract 2.1).
                There is no threshold here; ThingsBoard's rule chain applies it.
                text may contain Croatian letters for display (ČK...); gate.py sends
                plates to ThingsBoard as ASCII.
        Runs in its own thread, so it may take a while, but must not hang forever.
        Exceptions are caught and logged by main.py.

Test on a folder of saved crops (works on the Jetson or any laptop):
    python3 ocr.py testdata/crops/
Crops whose filename starts with the true plate text (recorded with PLATE_LABEL,
e.g. ZG1234AB_entry_..._t0003_0.91.jpg) are checked against it, so the test
reports accuracy. Unlabelled crops (entry_..., exit_..., raw_...) are just read.
"""
import re
import sys
from pathlib import Path

import cv2
from fast_plate_ocr import LicensePlateRecognizer

_model = None

# Valid Croatian city codes
HR_CITY_CODES = {
    "BJ", "BM", "ČK", "CK", "DA", "ĐA", "DE", "DU", "GS", "IM", "KA",
    "KC", "KR", "KT", "KŽ", "KZ", "MA", "NA", "NG", "OG", "OS", "PU", "PŽ",
    "PZ", "RI", "SB", "SK", "SL", "ST", "ŠI", "SI", "VK", "VT", "VU", "VŽ",
    "VZ", "ZD", "ZG", "ŽU", "ZU",
}

_DIGIT_TO_LETTER_START = {"0": "O", "1": "I", "2": "Z", "5": "S", "8": "B"}
_DIGIT_TO_LETTER_END = {"0": "C", "1": "J", "2": "Z", "4": "A", "5": "S", "6": "G", "8": "B"}
_LETTER_TO_DIGIT = {
    "O": "0", "D": "0", "Q": "0",
    "I": "1", "L": "1", "J": "1", "|": "1",
    "Z": "2",
    "S": "5",
    "G": "6",
    "T": "7",
    "B": "8",
}

# special characters in HR language
_ASCII_TO_HR_CITY = {
    "CK": "ČK",
    "DA": "ĐA",
    "KZ": "KŽ",
    "SI": "ŠI",
    "VZ": "VŽ",
    "ZU": "ŽU",
}

def clean_hr_plate(text):
    """Apply Croatian license plate structural rules to fix common OCR artifacts."""
    text = normalize(text)
    if len(text) < 6:
        return text

    chars = list(text)

    # 1. First two chars must be letters (city code)
    for i in range(2):
        if chars[i] in _DIGIT_TO_LETTER_START:
            chars[i] = _DIGIT_TO_LETTER_START[chars[i]]

    city = "".join(chars[:2])
    city = _ASCII_TO_HR_CITY.get(city, city)
    rest = "".join(chars[2:])

    if city in HR_CITY_CODES:
        # 2. Remove cgrb artifact between city code and digits
        # Case 1: len(rest) == 7 (e.g., ZG11234AB or ZGI1234AB)
        # 5-digit numbers do not exist in Croatian plates -> leading '1' or 'I' is definitely the coat of arms
        if len(rest) == 7 and rest[0] in ("I", "1", "|", "L"):
            candidate = rest[1:]
            if re.match(r"^[0-9ODQILJ|ZSBGT]{4}[A-Z0-9]{2}$", candidate):
                rest = candidate

        # Case 2: len(rest) is 5 or 6, and the first character is a LETTER ('I', '|', 'L'), e.g., ZGI123A or ZGI123AB
        # The numeric section never starts with a letter -> strip the coat of arms (leaving 3 digits + 1-2 letters).
        # We do NOT strip '1' here because that would corrupt valid 4-digit plates (e.g., ZG1234A, ZG1234AB).
        elif len(rest) in (5, 6) and rest[0] in ("I", "|", "L"):
            candidate = rest[1:]
            if re.match(r"^[0-9ODQILJ|ZSBGT]{3}[A-Z0-9]{1,2}$", candidate):
                rest = candidate

        # 3. Fix trailing characters: standard HR plates end with 1 or 2 letters (for rest length 4..6)
        rest_chars = list(rest)
        if 4 <= len(rest_chars) <= 6:
            # Last char is ALWAYS a letter across all HR formats (4, 5, or 6)
            if rest_chars[-1] in _DIGIT_TO_LETTER_END:
                rest_chars[-1] = _DIGIT_TO_LETTER_END[rest_chars[-1]]

            # Second-to-last char is ALWAYS a letter when len == 6 (4 digits + 2 letters).
            # When len == 5, it can be either 3 digits + 2 letters (123AB) OR 4 digits + 1 letter (1234A),
            # so only treat rest_chars[-2] as a letter if len == 6 or it was already read as a letter.
            has_two_trailing_letters = (len(rest_chars) == 6) or (
                len(rest_chars) == 5 and rest_chars[-2].isalpha()
            )

            if has_two_trailing_letters:
                if rest_chars[-2] in _DIGIT_TO_LETTER_END:
                    rest_chars[-2] = _DIGIT_TO_LETTER_END[rest_chars[-2]]

            # 4. Middle chars (between city code and trailing letters) must be digits
            num_trailing_letters = 2 if has_two_trailing_letters else 1
            digit_end = len(rest_chars) - num_trailing_letters
            for i in range(digit_end):
                if rest_chars[i] in _LETTER_TO_DIGIT:
                    rest_chars[i] = _LETTER_TO_DIGIT[rest_chars[i]]

            rest = "".join(rest_chars)

    return city + rest

def load():
    """Load the OCR model once."""
    global _model
    if _model is None:
        _model = LicensePlateRecognizer("cct-s-v1-global-model")

def read_plate(crop):
    """Return (text, confidence) for one plate crop, or None if unreadable."""
    if crop is None or crop.size == 0:
        return None
    if _model is None:
        load()

    # OpenCV provides BGR (H x W x 3); convert to RGB for the OCR model
    rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)

    # run inference and retrieve per-character confidence scores
    res = _model.run(rgb, return_confidence=True)
    if not res:
        return None

    pred = res[0]
    raw_text = pred.plate    # list
    char_confs = pred.char_probs # list

    # filter out padding characters _ and keep only valid characters and scores
    valid_chars = []
    valid_confs = []
    for ch, conf in zip(raw_text, char_confs):
        if ch != "_":
            valid_chars.append(ch)
            valid_confs.append(float(conf))

    # normalizing the text
    text = clean_hr_plate("".join(valid_chars))
    if len(text) < 4:  # too short to be a valid license plate
        return None

    # the weakest character decides: an average hides one misread character
    # (e.g. VK1308J instead of VK308J: average 0.987, lowest character 0.927)
    min_confidence = float(min(valid_confs)) if valid_confs else 0.0
    return text, min_confidence

# --- test mode -------------------------------------------------------------
_UNLABELLED_PREFIXES = {"entry", "exit", "raw"}   # filenames saved without PLATE_LABEL


def normalize(text):
    """Plate text in the form used for labels: uppercase, no spaces or hyphens."""
    return text.strip().upper().replace(" ", "").replace("-", "")


_TO_ASCII = str.maketrans("ČĆŠŽĐ", "CCSZD")


def same_plate(text, label):
    """Read text matches the label; Croatian letters count as their ASCII form (ČK = CK)."""
    return normalize(text).translate(_TO_ASCII) == normalize(label).translate(_TO_ASCII)


def label_from_filename(path):
    """True plate text from a labelled crop's filename, or None if unlabelled."""
    first = path.name.split("_")[0]
    return None if first.lower() in _UNLABELLED_PREFIXES else normalize(first)


if __name__ == "__main__":
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "testdata/crops")
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in (".jpg", ".png"))
    if not files:
        sys.exit(f"No .jpg/.png crops in {folder}")
    load()

    labelled = correct = wrong = unreadable = 0
    for p in files:
        result = read_plate(cv2.imread(str(p)))
        label = label_from_filename(p)
        text = normalize(result[0]) if result else None
        if label is not None:
            labelled += 1
        if text is None:
            unreadable += 1
            mark = "✗" if label is not None else " "
            print(f"{mark} {p.name}: unreadable")
        elif label is None:
            print(f"  {p.name}: {text} ({result[1]:.2f})")
        elif same_plate(text, label):
            correct += 1
            print(f"✓ {p.name}: {text} ({result[1]:.2f})")
        else:
            wrong += 1
            print(f"✗ {p.name}: {text} ({result[1]:.2f}), expected {label}")

    print(f"\n{len(files)} crops, {len(files) - unreadable} read, {unreadable} unreadable")
    if labelled:
        print(f"labelled: {correct}/{labelled} correct ({100 * correct / labelled:.0f} %), "
              f"{wrong} read wrong")