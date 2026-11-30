import http.server
import json
import os
import socket
import socketserver
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from openhybridai.runtime import create_runtime
from openhybridai.runtime_contract import DispatchRefused, RuntimeAdapterError

MODEL = "qwen:4b"
MODEL_PATH = "/models/qwen.gguf"
BUILD = "b1234-abcdef1"
OPTIONS = {"engine": "llama.cpp", "allowed_models": [MODEL],
           "model_path": MODEL_PATH}
REPLIES = {
    "/health": {"status": "ok"},
    "/props": {"build_info": BUILD, "model_path": MODEL_PATH,
               "total_slots": 1, "is_sleeping": False},
    "/v1/models": {"data": [{"id": MODEL, "meta": {"n_vocab": 123}}]},
    "/v1/chat/completions": {
        "object": "chat.completion", "model": MODEL,
        "choices": [{"finish_reason": "stop",
                     "message": {"role": "assistant", "content": "OK"}}],
    },
}


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length)) if length else None
        self.server.events.append((self.command, self.path, body))
        payload = json.dumps(REPLIES[self.path]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = reply
    do_POST = reply


@unittest.skipUnless(hasattr(socket, "AF_UNIX") and hasattr(os, "geteuid"),
                     "Unix filesystem sockets required")
class UnixTransportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="ohai-")
        self.addCleanup(tmp.cleanup)
        self.directory = os.path.realpath(tmp.name)
        self.path = os.path.join(self.directory, "llama.sock")
        self.client = create_runtime(**OPTIONS, socket_path=self.path)

    def start_server(self):
        server = socketserver.UnixStreamServer(self.path, Handler)
        server.events = []
        worker = threading.Thread(target=server.serve_forever,
                                  kwargs={"poll_interval": 0.05}, daemon=True)
        worker.start()

        def cleanup():
            server.shutdown()
            worker.join(timeout=5)
            server.server_close()

        self.addCleanup(cleanup)
        return server

    def test_explicit_transport_no_tcp_identity(self):
        self.assertIsNone(self.client.host)
        self.assertIsNone(self.client.port)
        self.assertEqual(self.client.socket_path, self.path)
        self.assertEqual(self.client.base_url, "unix://" + self.path)
        self.assertIsNone(self.client.validation_key)

    def test_invalid_path_or_ambiguous_transport(self):
        for path in ("", "relative.sock", "/tmp/../tmp/a.sock", "//tmp/a.sock",
                     "/tmp//a.sock", "/tmp/a", "/tmp/a\x00.sock",
                     "/tmp/" + "a" * 108 + ".sock", True):
            with self.subTest(path=path), self.assertRaises(ValueError):
                create_runtime(**OPTIONS, socket_path=path)
        with self.assertRaises(ValueError):
            create_runtime(**OPTIONS, socket_path=self.path,
                           base_url="127.0.0.1:11436")
        with self.assertRaises(ValueError):
            create_runtime(socket_path=self.path)

    def test_key_separates_endpoints_and_transport_without_raw_path(self):
        key = self.client._key(BUILD)
        other = create_runtime(**OPTIONS, socket_path=self.path + ".sock")
        tcp = create_runtime(**OPTIONS, base_url="127.0.0.1:11436")
        self.assertTrue(key.startswith("runtime:llama.cpp:unix:sha256:"))
        self.assertNotIn(self.path, key)
        self.assertNotEqual(key, other._key(BUILD))
        self.assertNotEqual(key, tcp._key(BUILD))

    def test_real_socket_status_and_generation_without_tcp(self):
        server = self.start_server()
        with patch("socket.create_connection", side_effect=AssertionError("TCP forbidden")):
            status = self.client.status()
            self.assertIsNone(self.client.validation_key)
            self.assertEqual(status["authorized_models"], [MODEL])

            def authorize():
                server.events.append(("authorize", None, None))

            text = self.client.generate(MODEL, "hello", before_send=authorize)
        self.assertEqual(text, "OK")
        self.assertEqual(self.client.validation_key, status["validation_key"])
        self.assertEqual([event[:2] for event in server.events],
                         [("GET", "/health"), ("GET", "/props"),
                          ("GET", "/v1/models"), ("GET", "/health"),
                          ("GET", "/props"), ("GET", "/v1/models"),
                          ("authorize", None), ("POST", "/v1/chat/completions")])
        self.assertEqual(server.events[-1][2], {
            "model": MODEL, "messages": [{"role": "user", "content": "hello"}],
            "stream": False, "max_tokens": 256})

    def test_real_socket_refusal_has_no_post(self):
        server = self.start_server()
        hook = Mock(side_effect=DispatchRefused(["test_refusal"]))
        self.client.validation_key = "old"
        with self.assertRaises(DispatchRefused):
            self.client.generate(MODEL, "hello", before_send=hook)
        hook.assert_called_once_with()
        self.assertEqual([event[0] for event in server.events], ["GET"] * 3)
        self.assertIsNone(self.client.validation_key)

    def test_missing_or_regular_file_never_falls_back(self):
        with patch("socket.create_connection", side_effect=AssertionError("TCP forbidden")):
            with self.assertRaises(RuntimeAdapterError):
                self.client.status()
            with open(self.path, "w", encoding="utf-8") as file:
                file.write("not a socket")
            with self.assertRaises(RuntimeAdapterError):
                self.client.status()

    def test_symlink_endpoint_rejected(self):
        server = self.start_server()
        link = os.path.join(self.directory, "link.sock")
        os.symlink(self.path, link)
        client = create_runtime(**OPTIONS, socket_path=link)
        with self.assertRaises(RuntimeAdapterError):
            client.status()
        self.assertEqual(server.events, [])

    def test_non_private_parent_rejected(self):
        server = self.start_server()
        os.chmod(self.directory, 0o755)
        try:
            with self.assertRaises(RuntimeAdapterError):
                self.client.status()
            self.assertEqual(server.events, [])
        finally:
            os.chmod(self.directory, 0o700)
