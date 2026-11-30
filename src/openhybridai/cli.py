"""Command-line entry point for the OpenHybridAI development preview."""

import argparse
import json
import sys
import time

from . import __version__
from .api import serve
from .capabilities import CapabilityRegistry
from .config import load_config, select_runtime, probe_runtimes
from .discovery import discover_system
from .resources import collect_resources
from .router import route_local, RoutingError
from .runtime import create_runtime
from .runtime_contract import RuntimeAdapterError
from .policy import PolicyEngine
from .state import StateStore
from .storage import StoragePaths


def _print_json(value):
    print(json.dumps(value, indent=2, ensure_ascii=False))


def build_parser():
    parser = argparse.ArgumentParser(
        prog="openhybridai",
        description="Local-first AI workstation diagnostics and orchestration.",
    )
    parser.add_argument("--version", action="version", version=f"OpenHybridAI {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="Run read-only workstation diagnostics.")
    resources = commands.add_parser("resources", help="Read hardware telemetry without changing the host.")
    resource_commands = resources.add_subparsers(dest="resource_command", required=True)
    resource_commands.add_parser("status", help="Print a fresh resource snapshot.")
    watch = resource_commands.add_parser("watch", help="Print a bounded sequence of JSON snapshots.")
    watch.add_argument("--samples", type=int, default=10)
    watch.add_argument("--interval", type=float, default=1.0)
    storage = commands.add_parser("storage", help="Inspect storage configuration.")
    storage.add_subparsers(dest="storage_command", required=True).add_parser(
        "status", help="Show configured paths without changing disks."
    )
    ollama = commands.add_parser("ollama", help="Manage the local Ollama adapter.")
    ollama_commands = ollama.add_subparsers(dest="ollama_command", required=True)
    status = ollama_commands.add_parser("status", help="Check local Ollama API availability.")
    models = ollama_commands.add_parser("models", help="List locally available Ollama models.")
    ollama_commands.add_parser("runtimes", help="List and probe all configured local runtimes.")
    run = ollama_commands.add_parser("run", help="Run one local inference request.")
    for command in (status, models, run):
        command.add_argument("--runtime", help="Select a configured local runtime by name.")
    run.add_argument("--auto-route", action="store_true", help="Opt in to automatic local runtime selection.")
    run.add_argument("--model", required=True)
    prompt = run.add_mutually_exclusive_group(required=True)
    prompt.add_argument("--prompt", help="Non-sensitive text only; visible in process arguments.")
    prompt.add_argument("--prompt-stdin", action="store_true", help="Read prompt from standard input.")
    server = commands.add_parser("serve", help="Start the loopback-only local API.")
    server.add_argument("--port", type=int, default=8765)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.command == "resources":
            if args.resource_command == "status":
                _print_json(collect_resources())
            else:
                if not 1 <= args.samples <= 300 or not 0.5 <= args.interval <= 60:
                    raise ValueError("Watch requires 1-300 samples and a 0.5-60 second interval.")
                for index in range(args.samples):
                    print(json.dumps(collect_resources(), ensure_ascii=False), flush=True)
                    if index + 1 < args.samples:
                        time.sleep(args.interval)
            return 0
        paths = StoragePaths.from_environment()
        if args.command == "storage":
            status = paths.status()
            _print_json(status)
            return 0 if status["ready"] else 1
        if args.command == "doctor":
            status = paths.status()
            if not status["ready"]:
                _print_json({"version": __version__, "system": discover_system().to_dict(),
                             "storage": status, "execution": {"mode": "local-only", "cloud_enabled": False}})
                return 1
        paths.require_ready()
        config = load_config(paths)
        if args.command == "doctor":
            system = discover_system()
            statuses = probe_runtimes(config)
            ollama = statuses[config["default_runtime"]]
            database = paths.state_dir / "openhybridai.sqlite3"
            validated = (
                StateStore(database, guard=lambda: paths.require_ready("state"),
                           read_only=True).validated_backends() if database.exists() else set()
            )
            registry = CapabilityRegistry.from_discovery(
                system, ollama, validated,
                runtime_statuses=None if config["legacy_ollama"] else statuses)
            _print_json({
                "version": __version__,
                "system": system.to_dict(),
                "ollama": ollama,
                "runtimes": statuses,
                "default_runtime": config["default_runtime"],
                "capability_registry": registry.to_dict(),
                "storage": paths.status(),
                "execution": {"mode": "local-only", "cloud_enabled": False},
            })
            return 0
        if args.command == "ollama":
            if args.ollama_command == "runtimes":
                _print_json({"default_runtime": config["default_runtime"],
                             "runtimes": probe_runtimes(config)})
                return 0
            if args.ollama_command == "run" and config["managed_execution"]["enabled"]:
                raise ValueError("Use the sequential API for inference while managed execution is enabled.")
            selected = args.runtime
            if args.ollama_command == "run" and args.auto_route:
                if selected is not None:
                    raise ValueError("Automatic and explicit runtime selection are mutually exclusive.")
                if not PolicyEngine().evaluate("local", "text-generation").allowed:
                    raise ValueError("Local inference denied by policy.")
                database = paths.state_dir / "openhybridai.sqlite3"
                validated = (StateStore(database, guard=lambda: paths.require_ready("state"),
                                        read_only=True).validated_backends()
                             if database.exists() else set())
                selected = route_local(config, args.model, validated)
                print(f"Selected local runtime: {selected}", file=sys.stderr)
            name, settings = select_runtime(config, selected)
            client = create_runtime(**settings)
            if args.ollama_command == "status":
                _print_json({**client.status(), "runtime": name, "base_url": client.base_url})
                return 0
            if args.ollama_command == "models":
                _print_json(client.status()["models"])
                return 0
            if args.ollama_command == "run":
                if not PolicyEngine().evaluate("local", "text-generation").allowed:
                    raise ValueError("Local inference denied by policy.")
                prompt = sys.stdin.read(1024 * 1024 + 1) if args.prompt_stdin else args.prompt
                paths.require_ready()
                answer = client.generate(args.model, prompt)
                paths.require_ready()
                StateStore(paths.state_dir / "openhybridai.sqlite3",
                           guard=lambda: paths.require_ready("state")).record_event(
                    "backend_validation", "completed",
                    details={
                        "backend": client.validation_key,
                        "runtime": name,
                        "evidence": "completed local inference response",
                    },
                )
                print(answer)
                return 0
        if args.command == "serve":
            serve(args.port)
            return 0
    except KeyboardInterrupt:
        return 130
    except (RuntimeAdapterError, RoutingError, ValueError, OSError) as exc:
        print(f"OpenHybridAI: {exc}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
