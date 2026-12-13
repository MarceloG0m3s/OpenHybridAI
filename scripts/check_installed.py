"""Smoke-test a wheel installed in a disposable virtual environment (Linux).

Run with that environment's Python. Never imports from the checkout, performs
inference, downloads models, or contacts cloud providers. Temporary user data
lives under the current user's home to exercise the default storage policy.
"""
import argparse
import http.client
import importlib.metadata
import importlib.resources
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def get(port, path):
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=2)
    try:
        connection.request('GET', path)
        response = connection.getresponse()
        return response.status, response.getheader('Content-Type'), response.read()
    finally:
        connection.close()


def exercise_api(env, cwd, expected):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    with tempfile.TemporaryFile() as log:
        process = subprocess.Popen([sys.executable, '-I', '-m', 'openhybridai',
                                    'serve', '--port', str(port)],
                                   cwd=cwd, env=env, stdout=log, stderr=log)
        try:
            deadline = time.monotonic() + 15
            while True:
                check(process.poll() is None, 'Installed API exited before becoming ready.')
                try:
                    status, _, body = get(port, '/health')
                    check(status == 200 and json.loads(body)['status'] == 'ok', 'Invalid health response.')
                    break
                except (OSError, http.client.HTTPException):
                    if time.monotonic() >= deadline:
                        raise RuntimeError('Installed API startup timed out.')
                    time.sleep(0.1)
            for route, (content_type, content) in expected.items():
                status, actual_type, body = get(port, route)
                check(status == 200 and actual_type.startswith(content_type), f'Invalid asset response: {route}')
                check(body == content, f'Installed asset differs: {route}')
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--upgrade-wheel', type=Path,
                        help='Reinstall this local wheel between starts to verify data preservation.')
    args = parser.parse_args()
    wheel = args.upgrade_wheel.resolve() if args.upgrade_wheel else None
    if wheel:
        check(wheel.is_file() and wheel.suffix == '.whl', 'Expected an existing local wheel.')
    check(sys.prefix != sys.base_prefix, 'Use a disposable virtual environment containing the installed wheel.')
    import openhybridai
    check(Path(openhybridai.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()),
          'Package must be imported from the virtual environment, not the checkout.')
    version = importlib.metadata.version('openhybridai')
    executable = Path(sys.executable).parent / 'openhybridai'
    expected = {}
    for route, filename, mime in [('/', 'index.html', 'text/html'),
                                  ('/assets/app.js', 'app.js', 'text/javascript'),
                                  ('/assets/app.css', 'app.css', 'text/css')]:
        body = importlib.resources.files('openhybridai').joinpath('gui', filename).read_bytes()
        check(bool(body), f'Empty asset: {filename}')
        expected[route] = (mime, body)
    check(bool(importlib.resources.files('openhybridai').joinpath('desktop_probe.html').read_bytes()),
          'Desktop probe missing from installed package.')
    with tempfile.TemporaryDirectory(prefix='.openhybridai-install-check-', dir=Path.home()) as directory:
        root = Path(directory)
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(('OPENHYBRIDAI_', 'NVIDIA_'))
               and key not in {'PYTHONPATH', 'PYTHONHOME', 'XDG_CONFIG_HOME', 'XDG_STATE_HOME', 'XDG_DATA_HOME'}}
        for variable, name in [('XDG_CONFIG_HOME', 'config'), ('XDG_STATE_HOME', 'state'),
                               ('XDG_DATA_HOME', 'data')]:
            env[variable] = str(root / name)
        config = root / 'config/openhybridai/config.json'
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({'ollama': {'base_url': 'http://127.0.0.1:11434', 'allowed_models': []}}))
        asset = root / 'data/openhybridai/assets/user-sentinel.txt'
        asset.parent.mkdir(parents=True)
        asset.write_text('preserve user assets')
        before = config.read_bytes()
        key = config.parent / 'nvidia.env'
        key.write_text('NVIDIA_API_KEY=install-check-not-a-real-key\n')
        key.chmod(0o600)
        key_before = key.read_bytes()
        result = subprocess.run([str(executable), '--version'], cwd=root, env=env,
                                check=True, capture_output=True, text=True, timeout=10)
        check(result.stdout.strip() == f'OpenHybridAI {openhybridai.__version__}',
              'CLI version does not match the installed module.')
        database = root / 'state/openhybridai/openhybridai.sqlite3'
        for iteration in range(2):
            if iteration == 1 and wheel:
                result = subprocess.run([sys.executable, '-I', '-m', 'pip', 'install',
                                         '--no-index', '--no-deps', '--force-reinstall', str(wheel)],
                                        cwd=root, env=env, capture_output=True, timeout=60)
                check(result.returncode == 0, 'Local wheel reinstall failed.')
            exercise_api(env, root, expected)
            check(key.read_bytes() == key_before and key.stat().st_mode & 0o777 == 0o600,
                  'Restart/reinstall changed the test credential or its permissions.')
            check(config.read_bytes() == before, 'API startup changed existing configuration.')
            check(asset.read_text() == 'preserve user assets', 'API startup changed user assets.')
            with sqlite3.connect(database) as connection:
                if iteration == 0:
                    connection.execute('CREATE TABLE install_check (value TEXT)')
                    connection.execute("INSERT INTO install_check VALUES ('preserved')")
                else:
                    check(connection.execute('SELECT value FROM install_check').fetchone() == ('preserved',),
                          'Restart failed to preserve existing state.')
        database = root / 'state/openhybridai/openhybridai.sqlite3'
        check(database.is_file(), 'Persistent state database was not created.')
        check(subprocess.run([sys.executable, '-I', '-m', 'pip', 'uninstall', '-y', 'openhybridai'],
                             cwd=root, env=env, capture_output=True, timeout=30).returncode == 0,
              'Uninstall failed.')
        check(key.read_bytes() == key_before and key.stat().st_mode & 0o777 == 0o600,
              'Uninstall changed the test credential or its permissions.')
        check(config.read_bytes() == before and database.is_file()
              and asset.read_text() == 'preserve user assets', 'Uninstall removed user data.')
        with sqlite3.connect(database) as connection:
            check(connection.execute('SELECT value FROM install_check').fetchone() == ('preserved',),
                  'Uninstall changed persisted state.')
        result = subprocess.run([sys.executable, '-I', '-c', 'import openhybridai'],
                                cwd=root, env=env, capture_output=True, timeout=10)
        check(result.returncode != 0, 'Package remains importable after uninstall.')
    upgrade = ', local wheel reinstall' if wheel else ''
    print(f'PASS: installed wheel {version}; CLI, packaged assets, API restart{upgrade}, credential permissions and data-preserving uninstall.')


if __name__ == '__main__':
    main()
