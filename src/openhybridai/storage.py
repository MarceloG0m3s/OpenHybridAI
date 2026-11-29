"""Configurable storage paths; an external disk is optional."""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class StoragePaths:
    config_dir: Path
    state_dir: Path
    assets_dir: Path

    @classmethod
    def from_environment(cls, environ=None, home=None):
        env = os.environ if environ is None else environ
        home_dir = Path.home() if home is None else Path(home)
        config_home = Path(env.get("XDG_CONFIG_HOME", home_dir / ".config"))
        state_home = Path(env.get("XDG_STATE_HOME", home_dir / ".local/state"))
        data_home = Path(env.get("XDG_DATA_HOME", home_dir / ".local/share"))
        return cls(
            Path(env.get("OPENHYBRIDAI_CONFIG_DIR", config_home / "openhybridai")).expanduser(),
            Path(env.get("OPENHYBRIDAI_STATE_DIR", state_home / "openhybridai")).expanduser(),
            Path(env.get(
                "OPENHYBRIDAI_ASSETS_DIR",
                data_home / "openhybridai" / "assets",
            )).expanduser(),
        )

    def ensure_directories(self):
        for directory in (self.config_dir, self.state_dir, self.assets_dir):
            directory.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _nearest_existing(path):
        candidate = path
        while not candidate.exists() and candidate != candidate.parent:
            candidate = candidate.parent
        return candidate if candidate.exists() else None

    @classmethod
    def _describe(cls, path):
        existing = cls._nearest_existing(path)
        writable = bool(existing and os.access(existing, os.W_OK))
        mountpoint = None
        if existing:
            for candidate in (existing, *existing.parents):
                if os.path.ismount(candidate):
                    mountpoint = str(candidate)
                    break
        return {
            "path": str(path),
            "exists": path.exists(),
            "writable": writable,
            "mountpoint": mountpoint,
        }

    def status(self):
        return {
            "config": self._describe(self.config_dir),
            "state": self._describe(self.state_dir),
            "assets": self._describe(self.assets_dir),
            "external_storage_required": False,
        }
