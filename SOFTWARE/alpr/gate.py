"""
gate.py - reports what the ALPR sees to ThingsBoard over MQTT (communication contract 2.1).

The open/don't-open decision is made in ThingsBoard (rule chain), which then
tells the ESP32 to move the ramp. The Jetson only reports what it sees.

The Jetson connects as a gateway device ("alpr-service" in the contract; in ThingsBoard
a device with "Is gateway" ticked, its token in tb.env) and reports for one child device
per ramp: region "entry" as ALPR-Entrance, "exit" as ALPR-Exit (TB_DEVICES below).
ThingsBoard creates the child devices on the first v1/gateway/connect.

Messages per car (telemetry of that ramp's child device, topic v1/gateway/telemetry):
    {"plate": "ZG1234AB", "conf": 0.93}    # car arrived, plate read; conf = lowest char probability
    {"plate": "", "conf": 0.0}             # car arrived, plate unreadable
    {"present": "ZG1234AB"}                # every 4 s while the car is still in view ("" if unreadable)
    {"left": "ZG1234AB"}                   # the car is out of frame again ("" if unreadable)
Own telemetry of the gateway every 30 s (topic v1/devices/me/telemetry):
    {"uptimeS": 3600, "version": "2.1.0", "cameraOk": true}
Plates go out as ASCII (ČK4323T -> CK4323T). There is no threshold here: the rule chain
compares conf with acceptThreshold. Each key is its own message, so a rule that reacts to
"plate" never fires on "present" or "left".

TB_GATEWAY=0 sends the same messages to v1/devices/me/telemetry without the ramp name
(the token's own device), for a ThingsBoard where the device is not a gateway yet.

Use from main.py's OCR worker:
    gate = Gate(regions)                   # once, at startup (regions: names from REGIONS)
    gate.handle(region, text, conf)        # after OCR of every car; text "" = unreadable
    gate.present(region, text)             # while that car is still in view
    gate.left(region, text)                # when that car's plate is out of frame
    gate.health(uptime_s, version, camera_ok)
    gate.close()                           # on shutdown

Quick manual test (no camera needed):
    python gate.py entry ZG1234AB 0.95     # read
    python gate.py entry "" 0              # unreadable car
    python gate.py entry ZG1234AB present  # still there
    python gate.py entry ZG1234AB left     # left

Env vars (put them in tb.env, read by run.sh):
    TB_ENABLED    1 = publish to ThingsBoard, 0 = only log              (default 1)
    TB_HOST       ThingsBoard host (use the name the TLS cert is for)  (default localhost)
    TB_PORT       MQTT port: 1883 plain, 8883 TLS                      (default 1883)
    TB_TOKEN      access token of the gateway device (keep it out of git!)  (needed unless X.509)
    TB_TLS        1 = MQTT over TLS                                    (default: 1 if port is 8883)
    TB_CA_CERT    CA file that signed the server cert (empty = system CAs)
    TB_CLIENT_CERT / TB_CLIENT_KEY   only for X.509 device auth instead of a token
    TB_GATEWAY    1 = gateway API with one device per ramp, 0 = the token's own device  (default 1)
    COOLDOWN_S    don't resend the same plate at the same ramp for N s, unless it left (default 10)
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
TB_GATEWAY = os.environ.get("TB_GATEWAY", "1") == "1"
COOLDOWN_S = float(os.environ.get("COOLDOWN_S", "10"))

# region (REGIONS in main.py) -> ThingsBoard child device of the gateway
TB_DEVICES = {"entry": "ALPR-Entrance", "exit": "ALPR-Exit"}

TOPIC_TELEMETRY = "v1/devices/me/telemetry"   # the connected device's own telemetry
TOPIC_GW_CONNECT = "v1/gateway/connect"
TOPIC_GW_TELEMETRY = "v1/gateway/telemetry"

_TO_ASCII = str.maketrans("ČĆŠŽĐ", "CCSZD")


def normalize(text):
    """Plate as sent to ThingsBoard: uppercase ASCII letters and digits ("ČK 432-3T" -> "CK4323T")."""
    return re.sub(r"[^0-9A-Z]", "", (text or "").upper().translate(_TO_ASCII))


def device_name(region):
    """ThingsBoard child device of a region; a region not in TB_DEVICES keeps its own name."""
    return TB_DEVICES.get(region, region)


# ============================================================ ThingsBoard MQTT client
class ThingsBoard:
    def __init__(self, devices=()):
        if not TB_TOKEN and not TB_CLIENT_CERT:
            raise RuntimeError("TB_TOKEN is not set (or run with TB_ENABLED=0)")
        self.devices = list(devices)          # child devices, announced after every connect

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
        if TB_GATEWAY:
            # ThingsBoard keeps the gateway's child sessions per connection: announce them again
            for d in self.devices:
                c.publish(TOPIC_GW_CONNECT, json.dumps({"device": d}), qos=1)

    def _on_disconnect(self, c, userdata, flags, rc, props):
        log.warning("disconnected from ThingsBoard (%s), reconnecting...", rc)

    def wait_connected(self, timeout=5.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self.c.is_connected():
                return True
            time.sleep(0.1)
        return False

    def send(self, values, device=None):
        """Publish telemetry of a child device (device given, gateway mode) or of the
        connected device itself. Returns False if not connected: nothing is queued while
        offline, otherwise an old read could open the ramp minutes later."""
        if not self.c.is_connected():
            return False
        if device is not None and TB_GATEWAY:
            topic, payload = TOPIC_GW_TELEMETRY, {device: [values]}
        else:
            topic, payload = TOPIC_TELEMETRY, values
        info = self.c.publish(topic, json.dumps(payload), qos=1)
        return info.rc == mqtt.MQTT_ERR_SUCCESS

    def close(self):
        self.c.disconnect()
        self.c.loop_stop()


# ============================================================ gate (dedupe + send)
class Gate:
    def __init__(self, regions=None):
        self._lock = threading.Lock()
        self._last = {}               # (region, plate) -> monotonic time of last send
        devices = [device_name(r) for r in (regions or TB_DEVICES)]
        self.tb = ThingsBoard(devices) if TB_ENABLED else None
        if self.tb is None:
            log.info("ready, ThingsBoard disabled (dry run)")
        else:
            api = f"gateway for {', '.join(devices)}" if TB_GATEWAY else "own device"
            log.info("ready, ThingsBoard %s:%d, %s", TB_HOST, TB_PORT, api)

    def _send(self, region, values):
        """Telemetry of the region's ramp. Returns 'sent', 'offline' or 'dry_run'."""
        if self.tb is None:
            return "dry_run"
        return "sent" if self.tb.send(values, device_name(region)) else "offline"

    def handle(self, region, text, conf):
        """Report one car at the ramp: its plate, or "" if OCR couldn't read it.
        Returns 'sent', 'skipped' (same plate again within COOLDOWN_S), 'offline' or 'dry_run'."""
        plate = normalize(text)
        conf = round(float(conf), 3) if plate else 0.0
        shown = plate or "unreadable"
        with self._lock:
            key = (region, plate)
            now = time.monotonic()
            if plate and now - self._last.get(key, -1e9) < COOLDOWN_S:
                return "skipped"      # same car still at the ramp: don't send it twice
            status = self._send(region, {"plate": plate, "conf": conf})
            if status == "offline":
                log.warning("[%s] %s: ThingsBoard offline, not sent (ramp won't open)", region, shown)
                return status         # no cooldown, so the next read can retry
            if plate:                 # unreadable cars are told apart by the tracker, not here
                self._last[key] = now
        log.info("[%s] %s (conf %.3f) -> %s", region, shown, conf, status)
        return status

    def present(self, region, text):
        """The car is still in front of the ramp (main.py sends this every few seconds).
        Returns 'sent', 'offline' or 'dry_run'."""
        plate = normalize(text)
        with self._lock:
            status = self._send(region, {"present": plate})
        log.debug("[%s] %s present -> %s", region, plate or "unreadable", status)
        return status

    def left(self, region, text):
        """Report that the car with this plate ("" = unreadable) is out of frame.
        Returns 'sent', 'offline' or 'dry_run'."""
        plate = normalize(text)
        shown = plate or "unreadable"
        with self._lock:
            # the car is gone, so if it comes back it must be reported again
            self._last.pop((region, plate), None)
            status = self._send(region, {"left": plate})
        if status == "offline":
            log.warning("[%s] %s left, but ThingsBoard is offline: not sent", region, shown)
        else:
            log.info("[%s] %s left -> %s", region, shown, status)
        return status

    def health(self, uptime_s, version, camera_ok):
        """Own telemetry of the gateway: alive, which version, camera delivering frames.
        Returns True if sent (or dry run), False if offline."""
        values = {"uptimeS": int(uptime_s), "version": version, "cameraOk": bool(camera_ok)}
        if self.tb is None:
            log.debug("health %s -> dry_run", values)
            return True
        return self.tb.send(values)

    def close(self):
        if self.tb:
            self.tb.close()


# ============================================================ manual test
if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO, format="[%(name)s] %(message)s")
    if len(sys.argv) != 4:
        print('usage: python gate.py <entry|exit> <plate or ""> <conf|present|left>')
        sys.exit(1)
    region, text, what = sys.argv[1:]
    g = Gate([region])
    if g.tb and not g.tb.wait_connected(5):
        print("could not connect to ThingsBoard within 5 s")
    time.sleep(0.5)                   # let the gateway announce its devices first
    if what == "left":
        print(g.left(region, text))
    elif what == "present":
        print(g.present(region, text))
    else:
        print(g.handle(region, text, float(what)))
    time.sleep(1)                     # let the message go out
    g.close()
