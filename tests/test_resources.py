import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openhybridai.cli import main
from openhybridai.resources import collect_resources, _cpu_percent, _cpu_counters, _nvidia_metrics, _pci_address


class ResourceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.proc = self.root / "proc"
        self.sys = self.root / "sys"
        self.proc.mkdir()
        (self.proc / "meminfo").write_text(
            "MemTotal: 16000 kB\nMemAvailable: 12000 kB\nSwapTotal: 1000 kB\nSwapFree: 800 kB\n")

    def device(self, address, vendor, driver):
        device = self.sys / "bus/pci/devices" / address
        device.mkdir(parents=True)
        for name, value in {"vendor": vendor, "device": "0x1234", "class": "0x030000"}.items():
            (device / name).write_text(value)
        driver_path = self.sys / "drivers" / driver
        driver_path.mkdir(parents=True, exist_ok=True)
        (device / "driver").symlink_to(driver_path)
        return device

    def test_cpu_delta_and_counter_errors(self):
        self.assertEqual(_cpu_percent((100, 80), (200, 140)), 40)
        for first, last in ((None, (200, 140)), ((100, 80), (100, 80)),
                            ((100, 80), (200, 70)), ((100, 80), (200, 190))):
            self.assertIsNone(_cpu_percent(first, last))

    def test_mixed_gpu_readings_by_pci_and_units(self):
        amd = self.device("0000:2d:00.0", "0x1002", "amdgpu")
        self.device("0000:04:00.0", "0x10de", "nvidia")
        sensor = amd / "hwmon/hwmon8"
        sensor.mkdir(parents=True)
        for name, value in {"gpu_busy_percent": "90", "mem_info_vram_total": "17179869184",
                            "mem_info_vram_used": "4294967296"}.items():
            (amd / name).write_text(value)
        for name, value in {"name": "amdgpu", "temp1_label": "edge", "temp1_input": "65000",
                            "temp2_label": "junction", "temp2_input": "85000",
                            "temp3_label": "mem", "temp3_input": "76000",
                            "power1_average": "200000000", "power1_cap": "215000000"}.items():
            (sensor / name).write_text(value)
        with patch("openhybridai.resources.time.sleep"), \
             patch("openhybridai.resources._cpu_counters", side_effect=[(100, 80), (200, 140)]), \
             patch("openhybridai.resources.shutil.which", return_value="/usr/bin/nvidia-smi"), \
             patch("openhybridai.resources.subprocess.run", return_value=subprocess.CompletedProcess(
                 [], 0, "00000000:04:00.0, 97, 6144, 3143, 66, 156, 160\n", "")):
            snapshot = collect_resources(proc_root=self.proc, sys_root=self.sys)
        self.assertEqual(snapshot["cpu"]["utilization_percent"], 40)
        self.assertEqual(snapshot["memory"]["available_bytes"], 12000 * 1024)
        self.assertEqual(snapshot["memory"]["swap_used_bytes"], 200 * 1024)
        gpus = {gpu["pci_address"]: gpu for gpu in snapshot["gpus"]}
        a, n = gpus["0000:2d:00.0"], gpus["0000:04:00.0"]
        self.assertEqual((a["temperature_c"], a["hotspot_c"], a["memory_temperature_c"]), (65, 85, 76))
        self.assertEqual(a["power_w"], 200)
        self.assertEqual(a["vram_used_bytes"], 4294967296)
        self.assertEqual(a["status"], "available")
        self.assertEqual(n["vram_total_bytes"], 6144 * 1024 * 1024)
        self.assertEqual(n["utilization_percent"], 97)
        self.assertEqual(n["power_w"], 156)
        self.assertIsNone(n["hotspot_c"])
        self.assertEqual(n["status"], "partial")

    def test_missing_and_malformed_metrics_remain_unknown(self):
        amd = self.device("0000:2d:00.0", "0x1002", "amdgpu")
        (amd / "gpu_busy_percent").write_text("101")
        self.device("0000:04:00.0", "0x10de", "nvidia")
        with patch("openhybridai.resources.time.sleep"), \
             patch("openhybridai.resources.shutil.which", return_value=None):
            result = collect_resources(proc_root=self.proc, sys_root=self.sys)
        self.assertIsNone(result["cpu"]["utilization_percent"])
        for gpu in result["gpus"]:
            self.assertEqual(gpu["status"], "unavailable")
            self.assertIsNone(gpu["utilization_percent"])
            self.assertIsNone(gpu["power_w"])

    def test_nvidia_unavailable_and_non_numeric(self):
        with patch("openhybridai.resources.subprocess.run", side_effect=subprocess.TimeoutExpired("nvidia-smi", 3)):
            self.assertEqual(_nvidia_metrics("nvidia-smi")[0], {})
        with patch("openhybridai.resources.subprocess.run", return_value=subprocess.CompletedProcess(
                [], 0, "00000000:04:00.0, [N/A], 6144, 0, NaN, [N/A], 160\n", "")):
            metrics, error = _nvidia_metrics("nvidia-smi")
        self.assertIsNone(error)
        self.assertIsNone(metrics["0000:04:00.0"]["temperature_c"])
        self.assertEqual(metrics["0000:04:00.0"]["vram_used_bytes"], 0)
        self.assertIsNone(_pci_address("invalid"))

    def test_watch_is_bounded_and_does_not_access_storage(self):
        with patch("openhybridai.cli.collect_resources", return_value={"sample": True}) as collect, \
             patch("openhybridai.cli.time.sleep"), \
             patch("openhybridai.cli.StoragePaths.from_environment") as storage, \
             contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["resources", "watch", "--samples", "2"]), 0)
            self.assertEqual([json.loads(line) for line in output.getvalue().splitlines()],
                             [{"sample": True}, {"sample": True}])
            self.assertEqual(collect.call_count, 2)
            storage.assert_not_called()
        with patch("openhybridai.cli.collect_resources") as collect, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["resources", "watch", "--samples", "301"]), 1)
            collect.assert_not_called()


    def test_cpu_parser_excludes_guest_counters(self):
        (self.proc / "stat").write_text("cpu 100 10 30 200 20 3 4 5 50 2\n")
        self.assertEqual(_cpu_counters(self.proc), (372, 220))
        (self.proc / "stat").write_text("cpu 100 broken 30 200\n")
        self.assertIsNone(_cpu_counters(self.proc))

    def test_amd_power_input_fallback_and_zero_readings(self):
        amd = self.device("0000:2d:00.0", "0x1002", "amdgpu")
        (amd / "gpu_busy_percent").write_text("0")
        sensor = amd / "hwmon/hwmon1"
        sensor.mkdir(parents=True)
        (sensor / "name").write_text("amdgpu")
        (sensor / "power1_input").write_text("29000000")
        with patch("openhybridai.resources.time.sleep"):
            snapshot = collect_resources(proc_root=self.proc, sys_root=self.sys)
        gpu = snapshot["gpus"][0]
        self.assertEqual(gpu["utilization_percent"], 0)
        self.assertEqual(gpu["power_w"], 29)
        self.assertEqual(gpu["power_source"], "power1_input")
        self.assertIsNone(gpu["power_limit_w"])
