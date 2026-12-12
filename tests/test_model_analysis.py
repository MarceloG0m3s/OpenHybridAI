import unittest
from openhybridai.model_analysis import analyze_model

GIB = 1024 ** 3


class ModelAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.model = {'size_bytes': 2_500_000_000, 'minimum_vram_bytes': 5 * GIB}
        self.system = {'cpu_model': 'CPU', 'logical_cores': 12,
                       'gpus': [{'pci_address': '0000:01:00.0', 'driver': 'amdgpu', 'description': 'GPU'}]}
        self.resources = {'memory': {'total_bytes': 16 * GIB, 'available_bytes': 12 * GIB},
                          'gpus': [{'pci_address': '0000:01:00.0', 'status': 'available',
                                    'vram_total_bytes': 8 * GIB, 'vram_used_bytes': GIB}]}
        self.config = {'routing': {'gpu_pci_addresses': {'amd': '0000:01:00.0'}}, 'desktop_guard': {}}

    def analyze(self, runtime='amd'):
        return analyze_model(self.model, self.config, self.system, self.resources, runtime)

    def test_gpu_and_cpu_fit_are_only_estimates(self):
        result = self.analyze()
        self.assertEqual(result['gpu']['capacity'], 'estimated_fit')
        self.assertEqual(result['cpu']['capacity'], 'estimated_fit')
        self.assertFalse(result['validated'])
        self.assertNotIn('tokens_per_second', result)

    def test_current_pressure_is_distinct_from_capacity(self):
        self.resources['memory']['available_bytes'] = GIB
        result = self.analyze()
        self.assertEqual(result['cpu']['capacity'], 'estimated_fit')
        self.assertEqual(result['cpu']['current'], 'insufficient_memory')
        self.assertEqual(result['gpu']['current'], 'insufficient_memory')

    def test_no_gpu_still_produces_cpu_estimate(self):
        self.system['gpus'] = []
        self.resources['gpus'] = []
        result = self.analyze('default')
        self.assertEqual(result['gpu']['capacity'], 'unknown')
        self.assertEqual(result['cpu']['capacity'], 'estimated_fit')

    def test_mapping_mismatch_never_falls_back_to_vendor(self):
        self.config['routing']['gpu_pci_addresses']['amd'] = '0000:02:00.0'
        self.assertEqual(self.analyze()['gpu']['capacity'], 'unknown')

    def test_duplicate_gpu_identity_is_unknown(self):
        self.resources['gpus'] *= 2
        self.assertEqual(self.analyze()['gpu']['capacity'], 'unknown')

    def test_invalid_memory_and_missing_cpu_are_unknown(self):
        self.resources['memory']['total_bytes'] = True
        self.system['logical_cores'] = None
        result = self.analyze()
        self.assertEqual(result['cpu']['capacity'], 'unknown')
        self.assertEqual(result['gpu']['capacity'], 'unknown')

    def test_insufficient_total_capacity(self):
        self.resources['memory'] = {'total_bytes': 4 * GIB, 'available_bytes': 3 * GIB}
        self.assertEqual(self.analyze()['cpu']['capacity'], 'insufficient_memory')

    def test_invalid_free_vram_is_unknown_not_fit(self):
        self.resources['gpus'][0]['vram_used_bytes'] = 9 * GIB
        self.assertEqual(self.analyze()['gpu']['current'], 'unknown')

    def test_private_inventory_fields_are_not_returned(self):
        self.system['tools'] = {'private': '/secret'}
        result = str(self.analyze())
        self.assertNotIn('/secret', result)
        self.assertNotIn('0000:01', result)
