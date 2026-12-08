import json
import urllib.error
import urllib.request
import unittest

from openhybridai.desktop_probe import ProbeServer, ProbeState


class DesktopProbeServerTests(unittest.TestCase):
    def setUp(self):
        self.state = ProbeState()
        self.state.set_phase("baseline")
        self.server = ProbeServer(self.state, token="unit-test-token")
        self.server.start()
        self.addCleanup(self.server.close)

    def _request(self, path, *, method="GET", body=None, token="unit-test-token", origin=None):
        headers = {"X-Probe-Token": token}
        if body is not None:
            headers["Content-Type"] = "application/json"
        if origin is not None:
            headers["Origin"] = origin
        data = None if body is None else json.dumps(body).encode("utf-8")
        url = self.server.url if not path else self.server.origin + path
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        return urllib.request.urlopen(request, timeout=2)

    def test_server_binds_only_to_ipv4_loopback(self):
        self.assertEqual(self.server.address[0], "127.0.0.1")

    def test_serves_probe_page_without_exposing_api_data(self):
        with urllib.request.urlopen(self.server.url, timeout=2) as response:
            page = response.read().decode("utf-8")
        self.assertIn("requestAnimationFrame", page)
        self.assertIn("location.hash", page)

    def test_accepts_tokenized_same_origin_sample_batch(self):
        batch = {
            "phase": "baseline",
            "visible": True,
            "frame_intervals_ms": [16.7, 17.1],
            "event_delays_ms": [12.3],
            "display": {"width": 1920, "height": 1080, "device_pixel_ratio": 1.0},
        }
        with self._request(
                "/api/samples", method="POST", body=batch,
                origin=self.server.origin) as response:
            self.assertEqual(response.status, 204)
        samples = self.state.snapshot()["phases"]["baseline"]
        self.assertEqual(samples["frame_intervals_ms"], [16.7, 17.1])
        self.assertEqual(samples["event_delays_ms"], [12.3])
        self.assertEqual(self.state.snapshot()["display"], batch["display"])

    def test_state_poll_does_not_return_accumulated_measurements(self):
        batch = {"phase": "baseline", "visible": True,
                 "frame_intervals_ms": [16.7], "event_delays_ms": [8.2],
                 "display": {"width": 1920, "height": 1080,
                             "device_pixel_ratio": 1.0}}
        self.assertTrue(self.state.record_batch(batch))
        with self._request("/api/state") as response:
            raw_state = response.read().decode("utf-8")
            state = json.loads(raw_state)
        self.assertEqual(state["phase"], "baseline")
        self.assertNotIn("phases", state)
        self.assertNotIn("frame_intervals_ms", raw_state)

    def test_rejects_forged_token(self):
        with self.assertRaises(urllib.error.HTTPError) as error:
            self._request("/api/state", token="wrong-token")
        self.assertEqual(error.exception.code, 403)
        error.exception.close()

    def test_rejects_cross_origin_sample_post(self):
        batch = {"phase": "baseline", "visible": True,
                 "frame_intervals_ms": [], "event_delays_ms": []}
        with self.assertRaises(urllib.error.HTTPError) as error:
            self._request("/api/samples", method="POST", body=batch,
                          origin="https://example.invalid")
        self.assertEqual(error.exception.code, 403)
        error.exception.close()

    def test_rejects_oversized_sample_batch(self):
        request = urllib.request.Request(
            self.server.origin + "/api/samples", data=b" " * (64 * 1024 + 1),
            headers={"X-Probe-Token": "unit-test-token", "Origin": self.server.origin,
                     "Content-Type": "application/json"}, method="POST")
        with self.assertRaises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(request, timeout=2)
        self.assertEqual(error.exception.code, 413)
        error.exception.close()

    def test_counts_rejected_authenticated_sample_batches(self):
        invalid_batch = {"phase": "baseline", "visible": True,
                         "frame_intervals_ms": [float("nan")],
                         "event_delays_ms": [],
                         "display": {"width": 1920, "height": 1080,
                                     "device_pixel_ratio": 1.0}}
        with self.assertRaises(urllib.error.HTTPError) as error:
            self._request("/api/samples", method="POST", body=invalid_batch,
                          origin=self.server.origin)
        self.assertEqual(error.exception.code, 400)
        error.exception.close()
        self.assertEqual(self.state.snapshot()["rejected_batches"], 1)

    def test_discards_valid_batch_overtaken_by_phase_change_without_loss_flag(self):
        self.state.set_phase("load")
        stale_baseline = {"phase": "baseline", "visible": True,
                          "frame_intervals_ms": [16.7], "event_delays_ms": [],
                          "display": {"width": 1920, "height": 1080,
                                      "device_pixel_ratio": 1.0}}
        with self._request("/api/samples", method="POST", body=stale_baseline,
                           origin=self.server.origin) as response:
            self.assertEqual(response.status, 204)
        self.assertEqual(self.state.snapshot()["rejected_batches"], 0)
        self.assertEqual(self.state.snapshot()["phases"]["baseline"]["frame_intervals_ms"], [])

    def test_rejects_unknown_route_and_method(self):
        with self.assertRaises(urllib.error.HTTPError) as route_error:
            self._request("/private")
        self.assertEqual(route_error.exception.code, 404)
        route_error.exception.close()
        with self.assertRaises(urllib.error.HTTPError) as method_error:
            self._request("/api/state", method="DELETE")
        self.assertEqual(method_error.exception.code, 501)
        method_error.exception.close()

    def test_state_caps_samples_and_rejects_non_finite_values(self):
        state = ProbeState(max_samples=2)
        batch = {"phase": "baseline", "visible": True,
                 "frame_intervals_ms": [16.0, 17.0, 18.0], "event_delays_ms": []}
        self.assertFalse(state.record_batch(batch))
        self.assertEqual(state.snapshot()["phases"]["baseline"]["frame_intervals_ms"], [])
        self.assertEqual(state.snapshot()["rejected_batches"], 0)
        invalid = {"phase": "baseline", "visible": True,
                   "frame_intervals_ms": [float("nan")], "event_delays_ms": []}
        self.assertFalse(state.record_batch(invalid))

    def test_accepts_visible_waiting_heartbeat_before_baseline(self):
        state = ProbeState()
        heartbeat = {"phase": "waiting", "visible": True,
                     "frame_intervals_ms": [], "event_delays_ms": [],
                     "display": {"width": 1920, "height": 1080,
                                 "device_pixel_ratio": 1.0}}
        self.assertTrue(state.record_batch(heartbeat))
        snapshot = state.snapshot()
        self.assertTrue(snapshot["connected"])
        self.assertTrue(snapshot["visible"])

    def test_hidden_probe_does_not_record_frame_or_event_samples(self):
        state = ProbeState()
        state.set_phase("baseline")
        hidden = {"phase": "baseline", "visible": False,
                  "frame_intervals_ms": [], "event_delays_ms": [],
                  "display": {"width": 1920, "height": 1080,
                              "device_pixel_ratio": 1.0}}
        self.assertTrue(state.record_batch(hidden))
        self.assertFalse(state.snapshot()["visible"])
        self.assertEqual(state.snapshot()["phases"]["baseline"]["frame_intervals_ms"], [])


if __name__ == "__main__":
    unittest.main()
