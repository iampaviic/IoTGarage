"""The open-ramp rule chain opens the ramp only for a reliable plate read (contract 2.1).

Runs the filter node's script from the exported rule chain in Node.js, the way
ThingsBoard runs a JS filter: as a function body with (msg, metadata, msgType).
Skipped where Node.js is not installed.
"""
import json
import os
import shutil
import subprocess

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
CHAINS = os.path.join(HERE, "..", "rule-chains")
OPEN_CHAIN = os.path.join(CHAINS, "jetson_lpr_open_ramp.json")
NODE = shutil.which("node")

RUNNER = r"""
const fs = require('fs');
const chain = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
const node = chain.metadata.nodes[chain.metadata.firstNodeIndex];
const filter = new Function('msg', 'metadata', 'msgType', node.configuration.jsScript);
const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
console.log(JSON.stringify(cases.map(c => filter(c[0], c[1], 'POST_TELEMETRY_REQUEST'))));
"""

JETSON = {"deviceName": "Jetson-Nano"}
CASES = [
    # (name, msg, metadata, opens the ramp?)
    ("correct read", {"plate": "VU819SZ", "conf": 1.0}, JETSON, True),
    ("exactly the threshold", {"plate": "VU819SZ", "conf": 0.95}, JETSON, True),
    ("below the threshold", {"plate": "VU819SZ", "conf": 0.9}, JETSON, False),
    ("conf as a string", {"plate": "RI937KO", "conf": "0.97"}, JETSON, True),
    ("unreadable plate", {"plate": "", "conf": 0}, JETSON, False),
    ("plate null", {"plate": None, "conf": 0.99}, JETSON, False),
    ("left message", {"left": "VU819SZ"}, JETSON, False),
    ("present message", {"present": "VU819SZ"}, JETSON, False),
    ("diacritics from OCR", {"plate": "ČK4323T", "conf": 0.97}, JETSON, True),
    ("printed form", {"plate": "ZG 1234-AB", "conf": 0.97}, JETSON, True),
    ("too few digits", {"plate": "ZG12AB", "conf": 0.99}, JETSON, False),
    ("unknown city code", {"plate": "XX1234A", "conf": 0.99}, JETSON, False),
    ("digit in the letter part", {"plate": "ZG1234A1", "conf": 0.99}, JETSON, False),
    ("conf missing", {"plate": "ZG1234AB"}, JETSON, False),
    ("conf not a number", {"plate": "ZG1234AB", "conf": "abc"}, JETSON, False),
    ("other device", {"plate": "ZG1234AB", "conf": 0.99}, {"deviceName": "ParkingSpot01"}, False),
    ("gateway child ALPR-Entrance", {"plate": "ZG1234AB", "conf": 0.99}, {"deviceName": "ALPR-Entrance"}, True),
    ("gateway child ALPR-Exit", {"plate": "ZG1234AB", "conf": 0.99}, {"deviceName": "ALPR-Exit"}, True),
    ("threshold from attribute, lower", {"plate": "ZG1234AB", "conf": 0.9},
     {"deviceName": "Jetson-Nano", "ss_acceptThreshold": "0.85"}, True),
    ("threshold from attribute, higher", {"plate": "ZG1234AB", "conf": 0.97},
     {"deviceName": "Jetson-Nano", "acceptThreshold": "0.98"}, False),
]


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@pytest.mark.skipif(NODE is None, reason="Node.js not installed")
def test_open_ramp_filter():
    payload = json.dumps([[msg, md] for _, msg, md, _ in CASES])
    out = subprocess.run([NODE, "-e", RUNNER, OPEN_CHAIN], input=payload.encode("utf-8"),
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    got = json.loads(out.stdout.decode("utf-8"))
    wrong = [(name, want, g) for (name, _, _, want), g in zip(CASES, got) if g is not want]
    assert not wrong, "filter decisions (case, expected, got): %r" % wrong


def test_open_ramp_filter_feeds_the_rpc():
    """Only the filter's True output may lead to the ramp RPC."""
    meta = load(OPEN_CHAIN)["metadata"]
    nodes = meta["nodes"]
    first = meta["firstNodeIndex"]
    assert nodes[first]["type"].endswith("TbJsFilterNode")
    out_of_filter = [c for c in meta["connections"] if c["fromIndex"] == first]
    assert [c["type"] for c in out_of_filter] == ["True"]


def test_exports_are_valid_rule_chains():
    names = sorted(f for f in os.listdir(CHAINS) if f.endswith(".json"))
    assert names, "no exported rule chains"
    for name in names:
        chain = load(os.path.join(CHAINS, name))
        assert chain["ruleChain"]["type"] == "CORE", name
        n = len(chain["metadata"]["nodes"])
        for c in chain["metadata"]["connections"]:
            assert 0 <= c["fromIndex"] < n and 0 <= c["toIndex"] < n, name
