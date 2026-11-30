import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openhybridai.cli import main
from openhybridai.storage import StoragePaths
from openhybridai.state import StateStore


class CLIRuntimeTests(unittest.TestCase):
    def test_named_inference_records_selected_endpoint(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            paths = StoragePaths(root / "config", root / "state", root / "assets")
            paths.config_dir.mkdir()
            (paths.config_dir / "config.json").write_text(json.dumps({"ollama": {
                "default_runtime": "nvidia", "runtimes": {
                    "nvidia": {"base_url": "127.0.0.1:11434"},
                    "amd": {"base_url": "127.0.0.1:11435", "allowed_models": ["qwen:4b"]}}}}))
            with patch("openhybridai.cli.StoragePaths.from_environment", return_value=paths), \
                 patch("openhybridai.cli.create_runtime") as client, \
                 patch("sys.stdin", io.StringIO("sample")), \
                 contextlib.redirect_stdout(io.StringIO()) as output:
                client.return_value.generate.return_value = "answer"
                key = "runtime:ollama:http://127.0.0.1:11435:0.40.19"
                client.return_value.validation_key = key
                result = main(["ollama", "run", "--runtime", "amd", "--model", "qwen:4b", "--prompt-stdin"])
                self.assertEqual(result, 0)
                self.assertEqual(output.getvalue().strip(), "answer")
                client.assert_called_once_with(base_url="http://127.0.0.1:11435", allowed_models=["qwen:4b"])
                client.return_value.generate.assert_called_once_with("qwen:4b", "sample")
            store = StateStore(paths.state_dir / "openhybridai.sqlite3")
            self.assertEqual(store.validated_backends(), {key})
            self.assertEqual(store.recent_events()[0]["details"]["runtime"], "amd")


    def test_automatic_selection_is_opt_in_and_failure_does_not_dispatch(self):
        from openhybridai.router import RoutingError
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            paths = StoragePaths(root / "config", root / "state", root / "assets")
            paths.config_dir.mkdir()
            (paths.config_dir / "config.json").write_text(json.dumps({"ollama": {
                "default_runtime": "nvidia", "runtimes": {
                    "nvidia": {"base_url": "127.0.0.1:11434"},
                    "amd": {"base_url": "127.0.0.1:11435", "allowed_models": ["qwen:4b"]}}},
                "routing": {"gpu_pci_addresses": {"amd": "0000:2d:00.0"}}}))
            args = ["ollama", "run", "--auto-route", "--model", "qwen:4b", "--prompt", "sample"]
            with patch("openhybridai.cli.StoragePaths.from_environment", return_value=paths), \
                 patch("openhybridai.cli.route_local", return_value="amd") as route, \
                 patch("openhybridai.cli.create_runtime") as client, \
                 contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                client.return_value.generate.return_value = "answer"
                client.return_value.validation_key = "runtime:ollama:http://127.0.0.1:11435:0.40.19"
                self.assertEqual(main(args), 0)
                route.assert_called_once()
                client.assert_called_once_with(base_url="http://127.0.0.1:11435", allowed_models=["qwen:4b"])
                client.reset_mock()
                route.side_effect = RoutingError("No eligible runtime.")
                self.assertEqual(main(args), 1)
                self.assertEqual(main(args + ["--runtime", "amd"]), 1)
                client.assert_not_called()
