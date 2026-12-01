"""Bounded backend-reported inference metrics, never prompts or responses.

Missing/invalid timing data is not a generation failure or zero throughput.
Counts refer to backend-evaluated tokens, not necessarily full prompt usage.
"""

import math

_MAX_TOKENS = 2**31 - 1
_MAX_MS = 86400000


def _count(value):
    return value if type(value) is int and 0 <= value <= _MAX_TOKENS else None


def _duration(value, scale=1):
    if type(value) not in (int, float) or not 0 <= value <= _MAX_MS / scale:
        return None
    result = value * scale
    return result if math.isfinite(result) else None


def _rate(count, duration):
    if count is None or duration is None or duration <= 0:
        return None
    # Guard against extremely small, malformed durations and absurd rates.
    if duration < 0.000001:
        return None
    result = count / duration * 1000
    return result if math.isfinite(result) and result <= 1e9 else None


def _report(engine, prompt, generated, prefill, decode, load=None, total=None):
    return {
        "source": engine,
        "prompt_eval_tokens": prompt,
        "generated_tokens": generated,
        "prompt_eval_ms": prefill,
        "generation_ms": decode,
        "load_ms": load,
        "backend_total_ms": total,
        "prompt_tokens_per_second": _rate(prompt, prefill),
        "generated_tokens_per_second": _rate(generated, decode),
    }


def ollama_metrics(result):
    """Ollama's documented durations are nanoseconds."""
    return _report(
        "ollama", _count(result.get("prompt_eval_count")),
        _count(result.get("eval_count")),
        _duration(result.get("prompt_eval_duration"), 1e-6),
        _duration(result.get("eval_duration"), 1e-6),
        _duration(result.get("load_duration"), 1e-6),
        _duration(result.get("total_duration"), 1e-6),
    )


def llama_metrics(result):
    """llama.cpp native timing fields are milliseconds, not OpenAI usage."""
    timings = result.get("timings")
    if not isinstance(timings, dict):
        timings = {}
    return _report(
        "llama.cpp", _count(timings.get("prompt_n")),
        _count(timings.get("predicted_n")),
        _duration(timings.get("prompt_ms")),
        _duration(timings.get("predicted_ms")),
    )
