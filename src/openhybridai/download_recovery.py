"""Offline Ollama startup recovery. Never run against a shared/live model store.

Install as ExecStartPre for a single-owner Linux runtime. Valid partials and
completed blobs are preserved. Invalid partial groups are renamed into local
quarantine; no files are deleted and no model is authorized or downloaded.
"""
import argparse
import errno
import json
import os
from pathlib import Path
import re
import socket
import stat
import tempfile
from urllib.parse import urlsplit

_PART = re.compile(r'^(sha256-[a-f0-9]{64})-partial-(0|[1-9][0-9]{0,4})$')
_MAX_METADATA = 16384


class RecoveryError(RuntimeError):
    """Recovery cannot proceed safely; leave the runtime stopped."""


def require_offline(runtime_url):
    try:
        parts = urlsplit(runtime_url)
        port = parts.port
    except ValueError as exc:
        raise RecoveryError('Invalid runtime address.') from exc
    if (parts.scheme != 'http' or parts.hostname not in {'127.0.0.1', '::1'}
            or not port or parts.path not in {'', '/'} or parts.query
            or parts.fragment or parts.username or parts.password):
        raise RecoveryError('An explicit loopback runtime address and port are required.')
    try:
        with socket.create_connection((parts.hostname, port), timeout=2):
            raise RecoveryError('Runtime is reachable; stop it before recovery.')
    except OSError as exc:
        if exc.errno != errno.ECONNREFUSED:
            raise RecoveryError('Could not establish that the runtime is offline.') from exc


def _regular(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise RecoveryError('Refusing linked or non-regular recovery files.')
    return info


def _valid_group(data, metadata):
    if not data.exists():
        return False
    total = _regular(data).st_size
    offset = 0
    for expected, (index, path) in enumerate(sorted(metadata)):
        info = _regular(path)
        if index != expected or info.st_size > _MAX_METADATA:
            return False
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(descriptor, 'rb') as stream:
            raw = stream.read(_MAX_METADATA + 1)
        try:
            part = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            return False
        if (not isinstance(part, dict)
                or any(type(part.get(key)) is not int for key in ('N', 'Offset', 'Size', 'Completed'))
                or part['N'] != index or part['Offset'] != offset or part['Size'] <= 0
                or not 0 <= part['Completed'] <= part['Size']):
            return False
        offset += part['Size']
    return total > 0 and offset == total


def _sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def recover_downloads(models_dir, runtime_url):
    """Return number of quarantined groups; caller guarantees exclusive store ownership.

    A refused socket is an additional check, not proof against unrelated runtimes
    sharing storage. Startup ordering and the configured store mapping are required.
    """
    import fcntl
    root = Path(models_dir).absolute()
    if root.is_symlink() or not root.is_dir():
        raise RecoveryError('An existing, non-symlink model directory is required.')
    blobs = root / 'blobs'
    if blobs.is_symlink():
        raise RecoveryError('Refusing a linked blob directory.')
    descriptor = os.open(root / '.openhybridai-recovery.lock',
                         os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise RecoveryError('Unsafe recovery lock.')
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RecoveryError('Another recovery is already running.') from exc
        require_offline(runtime_url)
        if not blobs.exists():
            return 0
        if not blobs.is_dir():
            raise RecoveryError('Blob storage is not a directory.')
        groups = {}
        for path in blobs.iterdir():
            match = _PART.fullmatch(path.name)
            if match:
                groups.setdefault(match[1], []).append((int(match[2]), path))
        plan = []
        for digest, metadata in groups.items():
            # A completed blob is Ollama-owned. Never alter it or its companions.
            if os.path.lexists(blobs / digest):
                continue
            data = blobs / (digest + '-partial')
            files = ([data] if os.path.lexists(data) else []) + [p for _, p in metadata]
            # Validate ALL paths first, including after a corrupt first record.
            for path in files:
                _regular(path)
            if not _valid_group(data, metadata):
                plan.append((digest, files))
        if not plan:
            return 0
        quarantine = root / '.openhybridai-recovery'
        if quarantine.is_symlink():
            raise RecoveryError('Refusing a linked quarantine directory.')
        quarantine.mkdir(mode=0o700, exist_ok=True)
        require_offline(runtime_url)
        for digest, files in plan:
            destination = Path(tempfile.mkdtemp(prefix=digest + '-', dir=quarantine))
            manifest = {'digest': digest, 'reason': 'invalid_partial_metadata',
                        'files': [p.name for p in files]}
            with (destination / 'manifest.json').open('x') as record:
                json.dump(manifest, record)
                record.flush()
                os.fsync(record.fileno())
            # Data first: interrupted recovery cannot leave stale Completed counts
            # pointing at the old partial bytes when startup is retried.
            for path in files:
                _regular(path)
                path.rename(destination / path.name)
            _sync_directory(destination)
            _sync_directory(blobs)
        _sync_directory(quarantine)
        _sync_directory(root)
        return len(plan)
    finally:
        os.close(descriptor)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--models-dir', required=True)
    parser.add_argument('--runtime-url', required=True)
    args = parser.parse_args()
    try:
        count = recover_downloads(args.models_dir, args.runtime_url)
    except (RecoveryError, OSError) as exc:
        # Do not emit local paths or runtime details in a generic startup log.
        parser.exit(1, 'Download recovery refused or failed; runtime must remain stopped.\n')
    print(f'Download recovery: {count} invalid partial group(s) quarantined; no models deleted.')


if __name__ == '__main__':
    main()
