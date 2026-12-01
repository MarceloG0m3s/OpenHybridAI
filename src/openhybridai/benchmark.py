"""Explicit local benchmark via the real loopback API.

Run only in a trusted exclusive reference environment with temporary config
and state. No forced unload, retries, cloud fallback or host configuration.
"""

import argparse
import http.client
import json
import math
import socket
import statistics
import subprocess
import threading
import time

from .api import make_server
from .config import load_config
from .desktop_guard import _valid
from .resources import collect_resources
from .runtime import create_runtime, local_model_name
from .storage import StoragePaths

PROMPTS = (
    "Em aproximadamente 50 palavras, explique as vantagens da inteligencia artificial local. Responda em portugues.",
    "Em aproximadamente 50 palavras, explique como uma GPU acelera modelos de linguagem. Responda em portugues.",
    "Em aproximadamente 50 palavras, explique a diferenca entre RAM e VRAM. Responda em portugues.",
)


def trial_order(names, rounds):
    """Rotate runtime order across matched prompt rounds."""
    return [(index, names[(index + offset) % len(names)])
            for index in range(rounds) for offset in range(len(names))]


def summarize(records):
    """Report measured medians; missing data remains missing."""
    summary = {}
    for name in dict.fromkeys(row["runtime"] for row in records):
        rows = [row for row in records if row["runtime"] == name]
        result = {"samples": len(rows),
                  "latency_median_ms": statistics.median(row["latency_ms"] for row in rows),
                  "latency_min_ms": min(row["latency_ms"] for row in rows),
                  "latency_max_ms": max(row["latency_ms"] for row in rows)}
        for key in ("prompt_tokens_per_second", "generated_tokens_per_second",
                    "prompt_eval_ms", "generation_ms", "load_ms"):
            values = [value for row in rows
                      if (value := (row["metrics"].get("backend") or {}).get(key)) is not None]
            result[key + "_median"] = statistics.median(values) if values else None
            result[key + "_samples"] = len(values)
        summary[name] = result
    return summary


def _containers():
    return sorted(subprocess.check_output(
        ["podman", "--remote=false", "ps", "-a", "--no-trunc",
         "--format", "{{.ID}} {{.Names}}"], text=True, timeout=5).splitlines())


def _managed_clear():
    return not subprocess.check_output(
        ["podman", "--remote=false", "ps", "-a", "--filter",
         "label=io.openhybridai.lifecycle", "--format", "{{.Names}}"],
        text=True, timeout=5).strip()


def _wait_empty(config, timeout=120):
    deadline = time.monotonic() + timeout
    while True:
        empty = True
        for settings in config["runtimes"].values():
            report = create_runtime(**settings).residency()
            if report["state"] != "available" or report["omitted_model_count"] != 0:
                raise RuntimeError("Incomplete Ollama residency inventory.")
            if (report["models"] != [] or report["reported_model_count"] != 0
                    or report["total_reported_vram_bytes"] != 0):
                empty = False
        if empty:
            return
        if time.monotonic() >= deadline:
            raise RuntimeError("Ollama did not naturally release residency.")
        time.sleep(1)


def _request(port, route, payload=None):
    conn = http.client.HTTPConnection("127.0.0.1", port,
                                      timeout=900 if payload is not None else 15)
    try:
        conn.request("POST" if payload is not None else "GET", route,
                     None if payload is None else json.dumps(payload),
                     {"Content-Type": "application/json"})
        with conn.getresponse() as response:
            body = json.loads(response.read(2 * 1024 * 1024 + 1))
            if response.status != 200:
                raise RuntimeError("Benchmark request refused: HTTP "
                                   + str(response.status) + " " + str(body.get("reasons", [])))
            return body
    finally:
        conn.close()


def _resources(pci):
    report = collect_resources()
    gpu = next(g for g in report["gpus"] if g["pci_address"] == pci)
    return {"available_ram_bytes": report["memory"]["available_bytes"],
            "target_gpu": gpu}


def _wait_ready(port, config, name, pci):
    deadline = time.monotonic() + 120
    guard = config["desktop_guard"]
    budgets = config["managed_execution"]["startup_budgets"]
    managed = config["managed_runtimes"]
    budget = next(budgets[n] for n in managed if managed[n]["gpu_pci_address"] == pci)
    while True:
        status = _request(port, "/v1/desktop-guard")
        health = status["runtimes"][name]
        snapshot = _resources(pci)
        gpu = snapshot["target_gpu"]
        ram = snapshot["available_ram_bytes"]
        total, used = gpu["vram_total_bytes"], gpu["vram_used_bytes"]
        util = gpu["utilization_percent"]
        if (not status["stale"] and not health["last_pressure_reasons"]
                and health["healthy_samples"] >= status["background_recovery_samples"]
                and _valid(ram, 0) and ram >= (guard["min_available_ram_mib"] + budget["ram_mib"]) * 1024**2
                and _valid(total, 1) and _valid(used, 0, total)
                and total - used >= (guard["min_free_vram_mib"] + budget["vram_mib"]) * 1024**2
                and _valid(util, 0, 20)):
            return snapshot
        if time.monotonic() >= deadline:
            raise RuntimeError("Resources did not recover; benchmark stopped.")
        time.sleep(2)


def sampled_resources(samples):
    """Summaries of observed samples, never claims about unsampled peaks."""
    result = {"samples": len(samples)}
    for key in ("vram_used_bytes", "temperature_c", "hotspot_c",
                "memory_temperature_c", "utilization_percent", "power_w"):
        values = [v for row in samples
                  if type(v := row["target_gpu"].get(key)) in (int, float)
                  and 0 <= v <= 2**63 - 1 and math.isfinite(v)]
        result[key + "_max_observed"] = max(values) if values else None
        if key == "power_w":
            result["power_w_mean_sampled"] = statistics.mean(values) if values else None
    ram = [v for row in samples
           if type(v := row["available_ram_bytes"]) is int and 0 <= v <= 2**63 - 1]
    result["ram_available_bytes_min_observed"] = min(ram) if ram else None
    return result


def _wait_scheduler(port):
    deadline = time.monotonic() + 5
    while True:
        scheduler = _request(port, "/v1/scheduler")
        if scheduler["max_active"] != 1 or scheduler.get("execution_state_uncertain"):
            raise RuntimeError("Unexpected scheduler state.")
        if not scheduler["active"] and not scheduler["pending"]:
            return
        if time.monotonic() >= deadline:
            raise RuntimeError("Scheduler did not release slot.")
        time.sleep(0.1)


def validate_config(config, model, names):
    if not local_model_name(model):
        raise ValueError("Explicit local model alias required.")
    if (not config["managed_execution"]["enabled"] or config["concurrency"]["enabled"]
            or not config["desktop_guard"]["enabled"]
            or not config["desktop_guard"]["adaptive_enabled"]):
        raise ValueError("Benchmark requires guarded sequential managed execution.")
    ollama, managed = config["runtimes"], config["managed_runtimes"]
    if len(names) != 4 or len(set(names)) != 4 or set(names) != set(ollama) | set(managed):
        raise ValueError("Supply exactly two Ollama and two managed runtime names.")
    if len(ollama) != 2 or len(managed) != 2:
        raise ValueError("Benchmark requires two runtimes per engine.")
    mapping = config["routing"]["gpu_pci_addresses"]
    if (set(mapping) != set(ollama) or len(set(mapping.values())) != 2
            or set(mapping.values()) != {s["gpu_pci_address"] for s in managed.values()}):
        raise ValueError("Each GPU must have one runtime per engine.")
    if {s["backend"] for s in managed.values()} != {"cuda", "vulkan"}:
        raise ValueError("Managed CUDA and Vulkan definitions required.")
    for settings in ollama.values():
        if model not in settings["allowed_models"]:
            raise ValueError("Model must be authorized on all runtimes.")
    for settings in managed.values():
        if settings["model_alias"] != model:
            raise ValueError("All managed definitions must share the model alias.")
        if settings["backend"] == "cuda" and not settings.get("cuda_cache_enabled"):
            raise ValueError("Enable persistent CUDA cache for matched warmed-cache trials.")
    if len({s["model_sha256"] for s in managed.values()}) != 1:
        raise ValueError("Managed GGUF digests must match.")


def run(model, names, rounds=3):
    if type(rounds) is not int or not 1 <= rounds <= len(PROMPTS):
        raise ValueError("Rounds must be between 1 and 3.")
    paths = StoragePaths.from_environment()
    paths.require_ready()
    config = load_config(paths)
    validate_config(config, model, names)
    # The operator must stop all other API/backend clients, not just port 8765.
    if not _managed_clear():
        raise RuntimeError("Existing managed container; stop.")
    original = _containers()
    _wait_empty(config)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = make_server(port)
    server.daemon_threads = False
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    records = []

    def trial(name, prompt_index, warmup=False):
        paths.require_ready()
        if not _managed_clear() or _containers() != original:
            raise RuntimeError("Container inventory changed.")
        _wait_empty(config)
        managed = config["managed_runtimes"]
        pci = (managed[name]["gpu_pci_address"] if name in managed
               else config["routing"]["gpu_pci_addresses"][name])
        before = _wait_ready(port, config, name, pci)
        payload = {"runtime": name, "model": model, "prompt": PROMPTS[prompt_index],
                   "priority": "background", "include_metrics": True}
        if name not in managed:
            payload["keep_alive_seconds"] = 1
        samples = []
        sample_errors = []
        stop = threading.Event()

        def sample():
            while not stop.is_set():
                try:
                    row = _resources(pci)
                    if not stop.is_set():
                        samples.append(row)
                except Exception:
                    sample_errors.append("telemetry_unavailable")
                if stop.wait(1):
                    break

        observer = threading.Thread(target=sample, daemon=True)
        start = time.monotonic()
        observer.start()
        try:
            body = _request(port, "/v1/inference", payload)
            elapsed = (time.monotonic() - start) * 1000
        finally:
            stop.set()
            observer.join(timeout=10)
            if observer.is_alive():
                raise RuntimeError("Telemetry observer did not stop.")
        if (body.get("provider") != "local" or body.get("runtime") != name
                or body.get("model") != model or not isinstance(body.get("response"), str)
                or not body["response"].strip() or not isinstance(body.get("metrics"), dict)):
            raise RuntimeError("Unexpected benchmark response.")
        _wait_scheduler(port)
        _wait_empty(config)
        if not _managed_clear() or _containers() != original:
            raise RuntimeError("Container cleanup not confirmed.")
        row = {"runtime": name, "prompt_index": prompt_index,
               "warmup": warmup, "latency_ms": elapsed,
               "metrics": body["metrics"], "before": before,
               "observed_resources": sampled_resources(samples),
               "telemetry_error_count": len(sample_errors),
               "after_release": _resources(pci)}
        print(json.dumps(row, ensure_ascii=False), flush=True)
        if not warmup:
            records.append(row)

    try:
        # Warm every tested prompt shape on managed CUDA, because JIT kernels
        # may vary by shape. Warmups are reported separately, never in medians.
        for name in names:
            for prompt_index in range(rounds):
                trial(name, prompt_index, True)
        for prompt_index, name in trial_order(names, rounds):
            trial(name, prompt_index)
        print(json.dumps({"summary": summarize(records),
                          "condition": "model-unloaded; warmed runtime/cache; fixed prompt set"},
                         ensure_ascii=False, indent=2), flush=True)
    finally:
        server.shutdown()
        worker.join()
        server.server_close()
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--runtime", action="append", required=True)
    parser.add_argument("--rounds", type=int, choices=(1, 2, 3), default=3)
    parser.add_argument("--confirm-exclusive", action="store_true",
                        help="Confirm no other API, backend clients or GPU workloads.")
    args = parser.parse_args()
    if not args.confirm_exclusive:
        parser.error("Explicit exclusive-environment confirmation required.")
    run(args.model, args.runtime, args.rounds)


if __name__ == "__main__":
    main()
