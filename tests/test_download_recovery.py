import json
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from openhybridai.download_recovery import recover_downloads, RecoveryError

DIGEST = 'sha256-' + 'a' * 64

class DownloadRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.blobs = self.root / 'blobs'; self.blobs.mkdir()
        self.offline = patch('openhybridai.download_recovery.require_offline')
        self.offline.start(); self.addCleanup(self.offline.stop)

    def group(self, bad=False):
        (self.blobs / (DIGEST + '-partial')).write_bytes(b'abcdefgh')
        for n in range(2):
            value = json.dumps({'N': n, 'Offset': n * 4, 'Size': 4, 'Completed': 2})
            (self.blobs / f'{DIGEST}-partial-{n}').write_text('' if bad and n == 0 else value)

    def recover(self):
        return recover_downloads(self.root, 'http://127.0.0.1:11435')

    def test_empty_metadata_quarantines_whole_group_without_deleting(self):
        self.group(True)
        before = {p.name:p.read_bytes() for p in self.blobs.iterdir()}
        self.assertEqual(self.recover(), 1)
        self.assertEqual(list(self.blobs.iterdir()), [])
        stored = {p.name:p.read_bytes() for p in (self.root / '.openhybridai-recovery').rglob('*') if p.is_file() and p.name != 'manifest.json'}
        self.assertEqual(stored,before)
        self.assertEqual(self.recover(),0)

    def test_healthy_resume_untouched(self):
        self.group()
        before = {p.name:p.read_bytes() for p in self.blobs.iterdir()}
        self.assertEqual(self.recover(),0)
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.blobs.iterdir()})

    def test_completed_model_and_unrelated_files_untouched(self):
        self.group(True)
        (self.blobs / DIGEST).write_bytes(b'completed-model')
        (self.blobs / 'unrelated').write_bytes(b'keep')
        self.assertEqual(self.recover(),0)
        self.assertEqual((self.blobs / DIGEST).read_bytes(),b'completed-model')
        self.assertTrue((self.blobs / (DIGEST+'-partial-0')).exists())

    def test_invalid_ranges_and_missing_parts_quarantined(self):
        for value in [{'N':1,'Offset':0,'Size':8,'Completed':0},
                      {'N':0,'Offset':0,'Size':8,'Completed':9},
                      {'N':0,'Offset':0,'Size':4,'Completed':True}]:
            with self.subTest(value=value):
                self.group();(self.blobs / (DIGEST+'-partial-0')).write_text(json.dumps(value))
                self.assertEqual(self.recover(),1)

    def test_symlink_is_rejected_without_moving_group(self):
        self.group(True)
        meta=self.blobs / (DIGEST+'-partial-1');meta.unlink();meta.symlink_to(self.root / 'outside')
        with self.assertRaises(RecoveryError):self.recover()
        self.assertTrue((self.blobs / (DIGEST+'-partial')).exists())

    def test_live_runtime_refuses_recovery(self):
        self.offline.stop()
        with socket.socket() as listener:
            listener.bind(('127.0.0.1',0));listener.listen()
            self.group(True)
            with self.assertRaises(RecoveryError):
                recover_downloads(self.root,f'http://127.0.0.1:{listener.getsockname()[1]}')
        self.assertTrue((self.blobs / (DIGEST+'-partial')).exists())

    def test_unmapped_remote_runtime_is_refused(self):
        self.offline.stop()
        with self.assertRaises(RecoveryError):
            recover_downloads(self.root,'https://example.com')

    def test_missing_blob_restarts_partial_metadata_safely(self):
        self.group();(self.blobs / (DIGEST+'-partial')).unlink()
        self.assertEqual(self.recover(),1)

    def test_missing_metadata_and_truncated_json_are_restarted(self):
        self.group(); (self.blobs / (DIGEST+'-partial-1')).unlink()
        self.assertEqual(self.recover(),1)
        self.group(); (self.blobs / (DIGEST+'-partial-1')).write_text('{')
        self.assertEqual(self.recover(),1)

    def test_quarantine_symlink_refused_and_originals_preserved(self):
        self.group(True)
        (self.root / '.openhybridai-recovery').symlink_to(self.blobs, target_is_directory=True)
        with self.assertRaises(RecoveryError): self.recover()
        self.assertTrue((self.blobs / (DIGEST+'-partial')).exists())

    def test_lock_contention_prevents_mutation(self):
        import fcntl
        self.group(True)
        with (self.root / '.openhybridai-recovery.lock').open('w') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(RecoveryError): self.recover()
        self.assertTrue((self.blobs / (DIGEST+'-partial')).exists())

    def test_interrupted_quarantine_is_recoverable_on_next_start(self):
        self.group(True)
        rename=Path.rename
        def interrupted(path,target):
            if path.name.endswith('-partial-0'):raise OSError('simulated interrupted move')
            return rename(path,target)
        with patch.object(Path,'rename',interrupted):
            with self.assertRaises(OSError):self.recover()
        self.assertEqual(self.recover(),1)
        self.assertEqual(list(self.blobs.iterdir()),[])

    def test_uncertain_connectivity_does_not_assume_runtime_stopped(self):
        self.offline.stop()
        with patch('openhybridai.download_recovery.socket.create_connection',side_effect=TimeoutError):
            with self.assertRaises(RecoveryError):self.recover()
