"""Configurable storage paths with optional filesystem identity requirements."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from .storage_guard import StorageGuardError, check_location, parse_requirements


@dataclass(frozen=True)
class StoragePaths:
    config_dir: Path
    state_dir: Path
    assets_dir: Path
    guards: dict = field(default_factory=dict)
    local_home: Path | None = None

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
            parse_requirements(env.get("OPENHYBRIDAI_STORAGE_GUARDS")),
            home_dir,
        )

    def _locations(self):
        return {"config": self.config_dir, "state": self.state_dir, "assets": self.assets_dir}

    def require_ready(self, *roles):
        locations = self._locations()
        for role in roles or tuple(locations):
            try:
                check_location(locations[role], self.guards.get(role), local_home=self.local_home)
            except StorageGuardError as exc:
                raise StorageGuardError(f"{role}: {exc}") from exc

    def ensure_directories(self):
        self.require_ready()
        for role, directory in self._locations().items():
            self.require_ready(role)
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
        result = {}
        for role, path in self._locations().items():
            try:
                self.require_ready(role)
                ready, error = True, None
            except StorageGuardError as exc:
                ready, error = False, str(exc)
            try:
                info = self._describe(path)
            except OSError:
                info = {"path": str(path), "exists": False, "writable": False, "mountpoint": None}
            requirement = self.guards.get(role)
            result[role] = {
                **info,
                "ready": ready,
                "error": error,
                "required_mountpoint": str(requirement.mountpoint) if requirement else None,
                "required_uuid": requirement.uuid if requirement else None,
            }
        result["ready"] = all(result[role]["ready"] for role in self._locations())
        # A dedicated backup disk is never required; configured data mounts are.
        result["external_storage_required"] = bool(self.guards)
        result["backup_disk_required"] = False
        return result
