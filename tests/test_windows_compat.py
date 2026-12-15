import os
import unittest
from unittest.mock import patch

from openhybridai import nvidia_api, discovery


class WindowsCompatibilityTests(unittest.TestCase):
    def test_environment_only_never_reads_or_writes_key_files(self):
        with patch.object(nvidia_api, 'WINDOWS', True), patch.dict(
                os.environ, {'NVIDIA_API_KEY': 'example'}), patch.object(
                    nvidia_api, '_key_file', side_effect=AssertionError):
            self.assertTrue(nvidia_api.configured())
            with self.assertRaises(OSError):
                nvidia_api.save_api_key('example')
            with self.assertRaises(OSError):
                nvidia_api.save_api_key('')

    def test_windows_inventory_does_not_consult_linux_paths(self):
        with patch.object(discovery, 'WINDOWS', True), patch.object(
                discovery, '_read_text', side_effect=AssertionError), patch.object(
                    discovery, 'windows_memory', return_value=(8192, 2048)):
            system = discovery.discover_system()
            self.assertEqual(system.memory_total_bytes, 8192)
            self.assertEqual(system.gpus, [])
