import tempfile
import unittest
from pathlib import Path

from openhybridai.discovery import _discover_gpus


class DiscoveryTests(unittest.TestCase):
    def test_discovers_pci_gpu_and_driver(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            device = root / "bus/pci/devices/0000:03:00.0"
            device.mkdir(parents=True)
            (device / "vendor").write_text("0x1002", encoding="utf-8")
            (device / "device").write_text("0x73bf", encoding="utf-8")
            (device / "class").write_text("0x030000", encoding="utf-8")
            driver = root / "drivers/amdgpu"
            driver.mkdir(parents=True)
            (device / "driver").symlink_to(driver)
            found = _discover_gpus(sys_root=root, lspci_binary="")
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0].vendor, "AMD")
            self.assertEqual(found[0].driver, "amdgpu")

    def test_ignores_non_display_devices(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            device = root / "bus/pci/devices/0000:00:14.0"
            device.mkdir(parents=True)
            (device / "vendor").write_text("0x8086", encoding="utf-8")
            (device / "device").write_text("0x1234", encoding="utf-8")
            (device / "class").write_text("0x0c0330", encoding="utf-8")
            self.assertEqual(_discover_gpus(sys_root=root, lspci_binary=""), [])


if __name__ == "__main__":
    unittest.main()
