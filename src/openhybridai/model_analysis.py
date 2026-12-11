"""Pure, conservative catalog estimates; never executes models or probes hardware."""
_GIB = 1024 ** 3


def _bytes(value):
    return value if type(value) is int and 0 <= value <= 2**63 - 1 else None


def _record(value):
    return value if isinstance(value, dict) else {}


def _unique(items, pci):
    if not pci or not isinstance(items, list):
        return {}
    matches = [item for item in items if isinstance(item, dict)
               and str(item.get('pci_address', '')).lower() == pci.lower()]
    return matches[0] if len(matches) == 1 else {}


def _fit(pairs):
    if any(available is None for available, required in pairs):
        return 'unknown'
    return 'estimated_fit' if all(available >= required for available, required in pairs) else 'insufficient_memory'


def analyze_model(model, config, system, resources, runtime):
    """Return memory estimates for CPU and the explicitly mapped GPU, not eligibility proof.

    Context 4096 is a sizing reference only. Model budgets are uncalibrated
    heuristics; they never override inference authorization, runtime support,
    scheduler admission, or Desktop Guard. No cross-GPU memory is summed.
    """
    system, resources = _record(system), _record(resources)
    memory = _record(resources.get('memory'))
    total, available = _bytes(memory.get('total_bytes')) or None, _bytes(memory.get('available_bytes'))
    if total is not None and available is not None and available > total:
        available = None
    guard = _record(config.get('desktop_guard'))
    ram_reserve = max(2 * _GIB, (_bytes(guard.get('min_available_ram_mib')) or 0) * 1024**2)
    vram_reserve = max(_GIB // 2, (_bytes(guard.get('min_free_vram_mib')) or 0) * 1024**2)
    cpu_budget = max(model['minimum_vram_bytes'], model['size_bytes'] * 2)
    staging = max(2 * _GIB, model['size_bytes'])
    cores = _bytes(system.get('logical_cores'))
    cpu_known = isinstance(system.get('cpu_model'), str) and system['cpu_model'].strip().lower() not in ('', 'unknown') and cores
    cpu = {'name': system.get('cpu_model') if cpu_known else None, 'logical_cores': cores,
           'capacity': _fit([(total, cpu_budget + ram_reserve)]) if cpu_known else 'unknown',
           'current': _fit([(available, cpu_budget + ram_reserve)]) if cpu_known else 'unknown',
           'required_ram_bytes': cpu_budget + ram_reserve,
           'performance': 'CPU/RAM: tende a ter maior latência; depende do processador, largura de banda e contexto. Sem benchmark.',
           'note': 'Estimativa de memória. Backend e modo CPU precisam de validação; esta análise não força execução na CPU.'}
    pci = _record(config.get('routing', {}).get('gpu_pci_addresses')).get(runtime)
    device = _unique(system.get('gpus'), pci)
    reading = _unique(resources.get('gpus'), pci)
    known = bool(device.get('driver')) and reading.get('status') in ('available', 'partial')
    vram = (_bytes(reading.get('vram_total_bytes')) or None) if known else None
    used = _bytes(reading.get('vram_used_bytes')) if known else None
    free = vram - used if vram is not None and used is not None and used <= vram else None
    gpu = {'vram_total_bytes': vram, 'vram_available_bytes': free,
           'capacity': _fit([(total, staging + ram_reserve), (vram, model['minimum_vram_bytes'] + vram_reserve)]),
           'current': _fit([(available, staging + ram_reserve), (free, model['minimum_vram_bytes'] + vram_reserve)]),
           'required_ram_bytes': staging + ram_reserve,
           'required_vram_bytes': model['minimum_vram_bytes'] + vram_reserve,
           'name': device.get('description') if isinstance(device.get('description'), str) else None,
           'performance': 'GPU: potencial de menor latência que CPU se o backend suportar a placa e o modelo couber. Sem benchmark.',
           'note': 'Memória estimada não confirma suporte CUDA/ROCm, alocação integral na GPU ou inferência.'}
    for mode in (cpu, gpu):
        if mode['capacity'] == 'unknown':
            mode['current'] = 'unknown'
    return {'cpu': cpu, 'gpu': gpu, 'validated': False, 'reference_context_tokens': 4096,
            'ram_total_bytes': total, 'ram_available_bytes': available,
            'desktop_ram_reserve_bytes': ram_reserve, 'desktop_vram_reserve_bytes': vram_reserve}
