"""Read-only, fail-closed checks of explicitly required Linux filesystems."""

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path


class StorageGuardError(OSError):
    """A required storage location cannot be used safely."""


@dataclass(frozen=True)
class MountRequirement:
    mountpoint: Path
    uuid: str


def parse_requirements(raw):
    """Parse role-specific requirements from trusted, local startup configuration."""
    if raw is None:
        return {}
    try:
        value = json.loads(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("OPENHYBRIDAI_STORAGE_GUARDS must be a JSON object.") from exc
    if not isinstance(value, dict) or not value:
        raise ValueError("Storage guards must be a nonempty JSON object.")
    result = {}
    for role, item in value.items():
        if role not in {"config", "state", "assets"}:
            raise ValueError(f"Unknown storage role: {role}")
        if not isinstance(item, dict) or set(item) != {"mountpoint", "uuid"}:
            raise ValueError(f"{role}: mountpoint and uuid are required.")
        mountpoint, uuid = item["mountpoint"], item["uuid"]
        if not isinstance(mountpoint, str) or not Path(mountpoint).is_absolute():
            raise ValueError(f"{role}: mountpoint must be an absolute path.")
        if not isinstance(uuid, str) or not uuid.strip() or uuid != uuid.strip():
            raise ValueError(f"{role}: a nonempty filesystem UUID is required.")
        result[role] = MountRequirement(Path(mountpoint), uuid)
    return result


def _find_mount(selector, path):
    """Use util-linux findmnt without a shell or elevated privileges."""
    try:
        completed = subprocess.run(
            ["findmnt", "--json", "--list", "--output", "TARGET,UUID,OPTIONS",
             selector, str(path)],
            capture_output=True, text=True, timeout=5, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise StorageGuardError("Cannot verify filesystem identity with findmnt.") from exc
    if completed.returncode:
        raise StorageGuardError(f"No verifiable mount for {path}.")
    try:
        rows = json.loads(completed.stdout)["filesystems"]
        if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
            raise ValueError("Ambiguous mount.")
        row = rows[0]
        target, uuid, options = row["target"], row["uuid"], row["options"]
        if not isinstance(target, str) or not isinstance(options, str):
            raise ValueError("Missing mount information.")
        if not isinstance(uuid, str) or not uuid:
            raise ValueError("Missing UUID.")
        return Path(target).resolve(), uuid, set(options.split(","))
    except (KeyError, TypeError, ValueError, OSError, RuntimeError) as exc:
        raise StorageGuardError(f"Invalid or incomplete mount information for {path}.") from exc


def check_location(path, requirement=None, *, local_home=None):
    """Check the existing ancestor, exact mount, identity and write permission.

    No files or directories are created by this check. A missing child directory
    is allowed only if its existing ancestor is safe and writable.
    """
    path = Path(path)
    if not path.is_absolute():
        raise StorageGuardError("Storage paths must be absolute.")
    try:
        resolved = path.resolve()
        existing = resolved
        while not existing.exists() and existing != existing.parent:
            existing = existing.parent
        if not existing.is_dir():
            raise StorageGuardError(f"Not a directory: {existing}.")
        if requirement is None:
            if local_home is not None and (
                not path.is_relative_to(local_home)
                or not resolved.is_relative_to(local_home.resolve())
            ):
                # Bazzite home aliases can resolve to /var/home; compare resolved
                # paths too, but never accept a path escaping the home directory.
                if not resolved.is_relative_to(local_home.resolve()):
                    raise StorageGuardError(
                        "Storage outside the user home requires a mountpoint and UUID."
                    )
        else:
            if os.name == "nt":
                raise StorageGuardError("Linux mount requirements are unsupported on Windows.")
            mount = requirement.mountpoint.resolve()
            if not resolved.is_relative_to(mount):
                raise StorageGuardError(f"Path is outside required mount {mount}.")
            actual_mount, actual_uuid, options = _find_mount("--mountpoint", mount)
            if actual_mount != mount or actual_uuid.lower() != requirement.uuid.lower():
                raise StorageGuardError(f"Filesystem UUID or mountpoint mismatch at {mount}.")
            if "rw" not in options or "ro" in options:
                raise StorageGuardError(f"Required mount is not read-write: {mount}.")
            # A nested mount can otherwise hide a directory on a different disk.
            target, uuid, options = _find_mount("--target", existing)
            if target != mount or uuid.lower() != requirement.uuid.lower():
                raise StorageGuardError(f"Storage path is not on required mount {mount}.")
            if "rw" not in options or "ro" in options:
                raise StorageGuardError(f"Storage path is on a read-only mount: {existing}.")
        if os.name != "nt" and os.statvfs(existing).f_flag & os.ST_RDONLY:
            raise StorageGuardError(f"Filesystem is read-only: {existing}.")
        if not os.access(existing, os.R_OK | os.W_OK | os.X_OK):
            raise StorageGuardError(f"Insufficient access permissions: {existing}.")
    except StorageGuardError:
        raise
    except (OSError, RuntimeError, ValueError) as exc:
        raise StorageGuardError(f"Cannot verify storage path {path}.") from exc
