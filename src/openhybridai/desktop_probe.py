"""Loopback-only browser probe server for desktop validation."""

import json
import math
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from urllib.parse import urlsplit


_MAX_BODY_BYTES = 64 * 1024
_MAX_SAMPLES = 200_000
_PHASES = {"waiting", "baseline", "load", "recovery", "complete"}
_SAMPLE_PHASES = {"baseline", "load", "recovery"}


class ProbeState:
    """Thread-safe, bounded storage for browser-side timing samples."""

    def __init__(self, *, max_samples=_MAX_SAMPLES):
        if type(max_samples) is not int or not 1 <= max_samples <= _MAX_SAMPLES:
            raise ValueError("max_samples must be between 1 and 200000.")
        self._max_samples = max_samples
        self._lock = threading.Lock()
        self._phase = "waiting"
        self._last_seen = None
        self._visible = False
        self._display = None
        self._counts = {phase: 0 for phase in _SAMPLE_PHASES}
        self._rejected_batches = 0
        self._phases = {
            phase: {"frame_intervals_ms": [], "event_delays_ms": []}
            for phase in _SAMPLE_PHASES
        }

    def set_phase(self, phase):
        if phase not in _PHASES:
            raise ValueError("Unknown probe phase.")
        with self._lock:
            self._phase = phase

    @staticmethod
    def _valid_samples(values, *, allow_zero=False):
        if not isinstance(values, list) or len(values) > _MAX_SAMPLES:
            return False
        for value in values:
            if (type(value) not in (int, float) or not math.isfinite(value)
                    or value < (0 if allow_zero else 0.01) or value > 120_000):
                return False
        return True

    @staticmethod
    def _valid_display(value):
        if not isinstance(value, dict) or set(value) != {
                "width", "height", "device_pixel_ratio"}:
            return False
        width, height, ratio = (value.get("width"), value.get("height"),
                                value.get("device_pixel_ratio"))
        return (type(width) is int and 1 <= width <= 16_384
                and type(height) is int and 1 <= height <= 16_384
                and type(ratio) in (int, float) and math.isfinite(ratio)
                and 0.25 <= ratio <= 16)

    def record_batch(self, batch):
        """Record one validated browser batch; reject it atomically on error."""
        if not isinstance(batch, dict) or set(batch) != {
                "phase", "visible", "frame_intervals_ms", "event_delays_ms", "display"}:
            return False
        phase = batch.get("phase")
        visible = batch.get("visible")
        intervals = batch.get("frame_intervals_ms")
        delays = batch.get("event_delays_ms")
        display = batch.get("display")
        if (phase not in _PHASES or type(visible) is not bool
                or not self._valid_samples(intervals)
                or not self._valid_samples(delays, allow_zero=True)
                or not self._valid_display(display)):
            return False
        if phase not in _SAMPLE_PHASES and (intervals or delays):
            return False
        if not visible and (intervals or delays):
            return False

        with self._lock:
            if phase != self._phase:
                return False
            if phase in _SAMPLE_PHASES:
                count = len(intervals) + len(delays)
                if self._counts[phase] + count > self._max_samples:
                    return False
                self._counts[phase] += count
                self._phases[phase]["frame_intervals_ms"].extend(intervals)
                self._phases[phase]["event_delays_ms"].extend(delays)
            self._visible = visible
            self._display = dict(display)
            self._last_seen = time.monotonic()
        return True

    def snapshot(self):
        with self._lock:
            last_seen = self._last_seen
            return {
                "phase": self._phase,
                "connected": last_seen is not None and time.monotonic() - last_seen <= 5,
                "visible": self._visible,
                "display": None if self._display is None else dict(self._display),
                "rejected_batches": self._rejected_batches,
                "phases": {
                    phase: {key: list(values) for key, values in data.items()}
                    for phase, data in self._phases.items()
                },
            }

    def note_rejected_batch(self):
        with self._lock:
            self._rejected_batches += 1

    def is_valid_stale_phase_batch(self, batch):
        """Identify a valid batch overtaken by a phase transition in flight."""
        if not isinstance(batch, dict) or set(batch) != {
                "phase", "visible", "frame_intervals_ms", "event_delays_ms", "display"}:
            return False
        phase, visible = batch["phase"], batch["visible"]
        intervals, delays, display = (batch["frame_intervals_ms"],
                                       batch["event_delays_ms"], batch["display"])
        if (phase not in _SAMPLE_PHASES or type(visible) is not bool
                or not self._valid_samples(intervals)
                or not self._valid_samples(delays, allow_zero=True)
                or not self._valid_display(display)
                or (not visible and (intervals or delays))):
            return False
        with self._lock:
            return phase != self._phase

    def control_state(self):
        """Return only small phase-control data to the browser poll."""
        with self._lock:
            last_seen = self._last_seen
            return {
                "phase": self._phase,
                "connected": last_seen is not None and time.monotonic() - last_seen <= 5,
                "visible": self._visible,
            }


class ProbeServer:
    """Serve the packaged probe page and a token-protected sample API."""

    def __init__(self, state=None, *, token=None):
        self.state = state or ProbeState()
        self.token = token or secrets.token_urlsafe(32)
        if not isinstance(self.token, str) or not self.token or len(self.token) > 256:
            raise ValueError("Probe token must be a nonempty string of at most 256 characters.")
        self._server = None
        self._thread = None

    @property
    def address(self):
        if self._server is None:
            raise RuntimeError("Probe server has not started.")
        return self._server.server_address

    @property
    def origin(self):
        host, port = self.address
        return f"http://{host}:{port}"

    @property
    def url(self):
        return self.origin + "/#" + self.token

    def start(self):
        if self._server is not None:
            return self
        state, token = self.state, self.token
        page = files("openhybridai").joinpath("desktop_probe.html").read_bytes()

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, _format, *_args):
                return

            def _send(self, status, body=b"", content_type="application/json; charset=utf-8"):
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Security-Policy",
                                 "default-src 'none'; style-src 'unsafe-inline'; "
                                 "script-src 'unsafe-inline'; connect-src 'self'; "
                                 "base-uri 'none'; form-action 'none'")
                self.send_header("Connection", "close")
                self.close_connection = True
                self.end_headers()
                if body:
                    self.wfile.write(body)

            def _trusted(self, *, require_origin=False):
                expected_host = f"127.0.0.1:{self.server.server_port}"
                origin = self.headers.get("Origin")
                if (self.client_address[0] != "127.0.0.1"
                        or self.headers.get_all("Host") != [expected_host]
                        or self.headers.get("X-Probe-Token") != token
                        or self.headers.get("Transfer-Encoding") is not None
                        or (origin is not None and origin != stateful_origin(self.server))
                        or (require_origin and origin != stateful_origin(self.server))):
                    self._send(403)
                    return False
                return True

            def do_GET(self):
                route = urlsplit(self.path).path
                if route == "/":
                    if (self.client_address[0] != "127.0.0.1"
                            or self.headers.get_all("Host") != [f"127.0.0.1:{self.server.server_port}"]):
                        self._send(403)
                        return
                    self._send(200, page, "text/html; charset=utf-8")
                elif route == "/api/state":
                    if self._trusted():
                        body = json.dumps(state.control_state(), separators=(",", ":")).encode("utf-8")
                        self._send(200, body)
                else:
                    self._send(404)

            def do_POST(self):
                if urlsplit(self.path).path != "/api/samples":
                    self._send(404)
                    return
                if not self._trusted(require_origin=True):
                    return
                if self.headers.get_content_type() != "application/json":
                    self._send(415)
                    return
                try:
                    length = int(self.headers.get("Content-Length", "-1"))
                except ValueError:
                    length = -1
                if length < 0:
                    self._send(400)
                    return
                if length > _MAX_BODY_BYTES:
                    self._send(413)
                    return
                try:
                    batch = json.loads(self.rfile.read(length))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    self._send(400)
                    return
                if not state.record_batch(batch):
                    if state.is_valid_stale_phase_batch(batch):
                        # A valid one-second batch can race a phase change; it
                        # is intentionally discarded without marking data loss.
                        self._send(204)
                        return
                    state.note_rejected_batch()
                    self._send(400)
                    return
                self._send(204)

        def stateful_origin(server):
            return f"http://127.0.0.1:{server.server_port}"

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def close(self):
        if self._server is None:
            return
        server, thread = self._server, self._thread
        self._server = self._thread = None
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
