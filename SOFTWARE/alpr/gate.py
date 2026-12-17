"""
gate.py - sends OCR results (plate + confidence) to ThingsBoard over MQTT.

The open/don't-open decision is made in ThingsBoard (rule chain), which then
tells the ESP32 to move the ramp. The Jetson only reports what it read.

Messages (ThingsBoard telemetry), two per car:
    {"plate": "ZG1234AB", "conf": 0.93}    # car arrived, plate read
    {"left": "ZG1234AB"}                   # that car is out of frame again
("left" is its own key, so a rule that reacts to "plate" never fires on it.)

Use from main.py's OCR worker:
    gate = Gate()                          # once, at startup
    gate.handle(det.camera, text, conf)    # after every successful read_plate()
    gate.left(det.camera, text)            # when that car's plate is out of frame
    gate.close()                           # on shutdown

Quick manual test (no camera needed):
    python gate.py entry ZG1234AB 0.95     # arrival
    python gate.py entry ZG1234AB left     # left

Env vars (put them in tb.env, read by run.sh):
    TB_ENABLED    1 = publish to ThingsBoard, 0 = only log              (default 1)
    TB_HOST       ThingsBoard host (use the name the TLS cert is for)  (default localhost)
    TB_PORT       MQTT port: 1883 plain, 8883 TLS                      (default 1883)
    TB_TOKEN      device access token (keep it out of git!)            (needed unless X.509 auth)
    TB_TLS        1 = MQTT over TLS                                    (default: 1 if port is 8883)
    TB_CA_CERT    CA file that signed the server cert (empty = system CAs)
    TB_CLIENT_CERT / TB_CLIENT_KEY   only for X.509 device auth instead of a token
    COOLDOWN_S    don't resend the same plate from the same camera for N s (default 10)
"""
import json
import logging
import os
import re
import threading
import time

import paho.mqtt.client as mqtt

log = logging.getLogger("gate")

# ============================================================ config
TB_ENABLED = os.environ.get("TB_ENABLED", "1") == "1"
TB_HOST = os.environ.get("TB_HOST", "localhost")
TB_PORT = int(os.environ.get("TB_PORT", "1883"))
TB_TOKEN = os.environ.get("TB_TOKEN", "")
TB_TLS = os.environ.get("TB_TLS", "1" if TB_PORT == 8883 else "0") == "1"
TB_CA_CERT = os.environ.get("TB_CA_CERT") or None          # None -> system CA store
TB_CLIENT_CERT = os.environ.get("TB_CLIENT_CERT") or None  # X.509 device auth only
TB_CLIENT_KEY = os.environ.get("TB_CLIENT_KEY") or None
COOLDOWN_S = float(os.environ.get("COOLDOWN_S", "10"))

TOPIC_TELEMETRY = "v1/devices/me/telemetry"


def normalize(text):
    """Uppercase and keep only letters/digits (Croatian letters included)."""
    return re.sub(r"[^0-9A-ZČĆŽŠĐ]", "", (text or "").upper())


# ============================================================ ThingsBoard MQTT client
class ThingsBoard:
    def __init__(self):
        if not TB_TOKEN and not TB_CLIENT_CERT:
            raise RuntimeError("TB_TOKEN is not set (or run with TB_ENABLED=0)")

        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="jetson-alpr")
        if TB_TOKEN:
            c.username_pw_set(TB_TOKEN)       # ThingsBoard: token = username, no password
        if TB_TLS:
            # verifies the server certificate and that it was issued for TB_HOST
            c.tls_set(ca_certs=TB_CA_CERT, certfile=TB_CLIENT_CERT, keyfile=TB_CLIENT_KEY)
        c.reconnect_delay_set(1, 30)          # automatic reconnect, 1 s .. 30 s backoff
        c.on_connect = self._on_connect
        c.on_disconnect = self._on_disconnect
        c.connect_async(TB_HOST, TB_PORT, keepalive=30)
        c.loop_start()                        # network runs in paho's own thread
        self.c = c

    def _on_connect(self, c, userdata, flags, rc, props):
        if rc.is_failure:
            log.error("ThingsBoard refused the connection: %s (wrong token?)", rc)
            return
        log.info("connected to ThingsBoard %s:%d%s", TB_HOST, TB_PORT, " (TLS)" if TB_TLS else "")

    def _on_disconnect(self, c, userdata, flags, rc, props):
        log.warning("disconnected from ThingsBoard (%s), reconnecting...", rc)

    def wait_connected(self, timeout=5.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self.c.is_connected():
                return True
            time.sleep(0.1)
        return False

    def send(self, values):
        """Publish one telemetry message. Returns False if not connected: nothing is queued
        while offline, otherwise an old read could open the ramp minutes later."""
        if not self.c.is_connected():
            return False
        info = self.c.publish(TOPIC_TELEMETRY, json.dumps(values), qos=1)
        return info.rc == mqtt.MQTT_ERR_SUCCESS

    def close(self):
        self.c.disconnect()
        self.c.loop_stop()


# ============================================================ gate (dedupe + send)
class Gate:
    def __init__(self):
        self._lock = threading.Lock()
        self._last = {}               # (camera, plate) -> monotonic time of last send
        self.tb = ThingsBoard() if TB_ENABLED else None
        log.info("ready, ThingsBoard %s", f"{TB_HOST}:{TB_PORT}" if self.tb else "disabled (dry run)")

    def handle(self, camera, text, conf):
        """Send one OCR result. Returns 'sent', 'skipped' (duplicate), 'offline' or 'dry_run'."""
        plate = normalize(text)
        if not plate:
            return "skipped"
        with self._lock:
            key = (camera, plate)
            now = time.monotonic()
            if now - self._last.get(key, -1e9) < COOLDOWN_S:
                return "skipped"      # same car still at the ramp: don't send it twice

            msg = {"plate": plate, "conf": round(float(conf), 3)}
            if self.tb is None:
                status = "dry_run"
            elif self.tb.send(msg):
                status = "sent"
            else:
                log.warning("[%s] %s: ThingsBoard offline, not sent (ramp won't open)", camera, plate)
                return "offline"      # no cooldown, so the next read can retry
            self._last[key] = now

        log.info("[%s] %s (conf %.2f) -> %s", camera, plate, conf, status)
        return status

    def left(self, camera, text):
        """Report that the car with this plate is out of frame.
        Returns 'sent', 'offline' or 'dry_run'."""
        plate = normalize(text)
        if not plate:
            return "skipped"
        with self._lock:
            # the car is gone, so if it comes back it must be reported again
            self._last.pop((camera, plate), None)
            if self.tb is None:
                status = "dry_run"
            elif self.tb.send({"left": plate}):
                status = "sent"
            else:
                log.warning("[%s] %s left, but ThingsBoard is offline: not sent", camera, plate)
                return "offline"
        log.info("[%s] %s left -> %s", camera, plate, status)
        return status

    def close(self):
        if self.tb:
            self.tb.close()


# ============================================================ manual test
if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO, format="[%(name)s] %(message)s")
    if len(sys.argv) != 4:
        print("usage: python gate.py <entry|exit> <plate> <conf|left>")
        sys.exit(1)
    g = Gate()
    if g.tb and not g.tb.wait_connected(5):
        print("could not connect to ThingsBoard within 5 s")
    if sys.argv[3] == "left":
        print(g.left(sys.argv[1], sys.argv[2]))
    else:
        print(g.handle(sys.argv[1], sys.argv[2], float(sys.argv[3])))
    time.sleep(1)                     # let the message go out
    g.close()