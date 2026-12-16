"""Gate state machine - Python twin of firmware/lib/GateLogic (keep them in sync!).

States: CLOSED -> OPENING -> OPEN -> CLOSING -> CLOSED.
Rules (same as the ESP32 firmware):
  * OPEN command: CLOSED/CLOSING -> OPENING; OPENING -> success, no-op;
    OPEN -> success and the auto-close timer starts again (the edge keeps the barrier open this way)
  * CLOSE command: OPEN/OPENING -> CLOSING; CLOSED/CLOSING -> success, no-op
  * auto-close: AUTO_CLOSE_TIMEOUT_S after the last OPEN, if nobody closed it earlier
  * the gate has no vehicle sensor: the edge computer watches the lane with the camera and
    sends CLOSE once the vehicle has passed (garage/alpr/<gate>/presence)
  * every command carries a requestId; a repeated requestId is answered again but not executed again
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Deque, Dict, List, Optional

MOVE_S = 1.0
AUTO_CLOSE_TIMEOUT_S = 10.0
REMEMBERED_IDS = 8


@dataclass
class GateEvent:
    state: str
    request_id: Optional[str]
    success: bool
    reason: Optional[str]
    source: str


@dataclass
class GateSim:
    name: str                                   # ENTRANCE | EXIT
    clock: Callable[[], float]
    state: str = "CLOSED"
    ack_commands: bool = True                   # False simulates a dead gate (alarm test)
    move_s: float = MOVE_S
    auto_close_s: float = AUTO_CLOSE_TIMEOUT_S
    _since: float = 0.0
    _opened_at: float = 0.0
    _ids: Deque[str] = field(default_factory=lambda: deque(maxlen=REMEMBERED_IDS))
    events: List[GateEvent] = field(default_factory=list)

    def _emit(self, request_id=None, success=True, reason=None, source="TIMER") -> None:
        self.events.append(GateEvent(self.state, request_id, success, reason, source))

    def _set(self, state: str, source: str, request_id: Optional[str] = None) -> None:
        self.state = state
        self._since = self.clock()
        if state == "OPEN":
            self._opened_at = self.clock()
        self._emit(request_id, True, None, source)

    # ------------------------------------------------------------- inputs
    def command(self, command: str, request_id: str, source: str = "MQTT") -> None:
        if not self.ack_commands:
            return
        if request_id in self._ids:
            self._emit(request_id, True, "DUPLICATE", source)
            return
        self._ids.append(request_id)
        cmd = command.upper()
        if cmd == "OPEN":
            if self.state in ("OPEN", "OPENING"):
                if self.state == "OPEN":
                    self._opened_at = self.clock()  # keep it open a little longer
                self._emit(request_id, True, None, source)
            else:
                self._set("OPENING", source, request_id)
        elif cmd == "CLOSE":
            if self.state in ("CLOSED", "CLOSING"):
                self._emit(request_id, True, None, source)
            else:
                self._set("CLOSING", source, request_id)
        else:
            self._emit(request_id, False, "INVALID_COMMAND", source)

    def button(self) -> None:
        """Physical manual-open button."""
        if self.state in ("CLOSED", "CLOSING"):
            self._set("OPENING", "BUTTON")

    # --------------------------------------------------------------- time
    def tick(self) -> None:
        now = self.clock()
        if self.state == "OPENING" and now - self._since >= self.move_s:
            self._set("OPEN", "TIMER")
        elif self.state == "CLOSING" and now - self._since >= self.move_s:
            self._set("CLOSED", "TIMER")
        elif self.state == "OPEN" and now - self._opened_at >= self.auto_close_s:
            self._set("CLOSING", "AUTO_CLOSE")

    def drain(self) -> List[GateEvent]:
        out, self.events = self.events, []
        return out

    def snapshot(self) -> Dict[str, object]:
        return {"state": self.state}
