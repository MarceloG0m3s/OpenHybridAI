const ERROR_COPY = "Não foi possível consultar a API local. Confira se o OpenHybridAI está em execução.";
const HARDWARE_ERROR_COPY = "Não foi possível consultar esta seção. Atualize o status ou confira a API local.";
const UNKNOWN_CATALOG = [{
  name: "Catálogo local",
  kind: "catalog",
  state: "unknown",
  models: [],
}];

function isRecord(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function stringAliases(value) {
  if (!Array.isArray(value) || value.some((alias) => typeof alias !== "string" || !alias.trim())) {
    return null;
  }
  return [...new Set(value)];
}

function normalizeRuntimeCatalog(payload) {
  if (!isRecord(payload) || !isRecord(payload.runtimes)) {
    return UNKNOWN_CATALOG;
  }

  const rows = [];
  for (const [name, runtime] of Object.entries(payload.runtimes)) {
    if (!isRecord(runtime)) {
      rows.push({ name, kind: "ollama", state: "unknown", models: [] });
    } else if (runtime.state === "unavailable") {
      rows.push({ name, kind: "ollama", state: "unavailable", models: [] });
    } else if (runtime.state === "available") {
      const models = stringAliases(runtime.authorized_models);
      rows.push({ name, kind: "ollama", state: models === null ? "unknown" : "available",
        models: models ?? [] });
    } else {
      rows.push({ name, kind: "ollama", state: "unknown", models: [] });
    }
  }

  if (payload.managed_runtimes !== undefined && !isRecord(payload.managed_runtimes)) {
    rows.push({ name: "Catálogo gerenciado", kind: "managed", state: "unknown", models: [] });
  } else if (isRecord(payload.managed_runtimes)) {
    for (const [name, runtime] of Object.entries(payload.managed_runtimes)) {
      if (!isRecord(runtime) || runtime.state !== "configured") {
        rows.push({ name, kind: "managed", state: "unknown", models: [] });
        continue;
      }
      const models = stringAliases(runtime.allowed_models);
      rows.push({ name, kind: "managed", state: models === null ? "unknown" : "configured",
        models: models ?? [] });
    }
  }

  return rows.sort((left, right) => left.name.localeCompare(right.name));
}

async function getJson(path) {
  const response = await fetch(path, { method: "GET", cache: "no-store" });
  if (!response.ok) throw new Error("Local API request failed.");
  return response.json();
}

async function fetchStatus() {
  const [health, runtimePayload] = await Promise.all([
    getJson("/health"),
    getJson("/v1/runtimes"),
  ]);
  return {
    apiAvailable: isRecord(health) && health.status === "ok"
      && health.execution === "local-only",
    runtimes: normalizeRuntimeCatalog(runtimePayload),
    checkedAt: new Date(),
  };
}

function nullableString(value) {
  return typeof value === "string" && value.trim() ? value : null;
}

function nullableNumber(value, maximum = Number.MAX_SAFE_INTEGER) {
  return typeof value === "number" && Number.isFinite(value) && value >= 0 && value <= maximum
    ? value : null;
}

function normalizeHardware(payload) {
  if (!isRecord(payload)) return null;
  const gpus = Array.isArray(payload.gpus) ? payload.gpus.filter(isRecord).map((gpu) => ({
    pciAddress: nullableString(gpu.pci_address),
    vendor: nullableString(gpu.vendor),
    description: nullableString(gpu.description),
    driver: nullableString(gpu.driver),
  })) : null;
  return {
    operatingSystem: nullableString(payload.operating_system),
    osRelease: nullableString(payload.os_release),
    architecture: nullableString(payload.architecture),
    cpuModel: nullableString(payload.cpu_model),
    logicalCores: nullableNumber(payload.logical_cores),
    memoryTotalBytes: nullableNumber(payload.memory_total_bytes),
    gpus,
  };
}

function normalizeResources(payload) {
  if (!isRecord(payload)) return null;
  const cpu = isRecord(payload.cpu) ? payload.cpu : {};
  const memory = isRecord(payload.memory) ? payload.memory : {};
  const gpus = Array.isArray(payload.gpus) ? payload.gpus.filter(isRecord).map((gpu) => ({
    pciAddress: nullableString(gpu.pci_address),
    vendor: nullableString(gpu.vendor),
    source: nullableString(gpu.source),
    status: ["available", "partial", "unavailable"].includes(gpu.status) ? gpu.status : "unknown",
    powerSource: nullableString(gpu.power_source),
    utilizationPercent: nullableNumber(gpu.utilization_percent, 100),
    vramTotalBytes: nullableNumber(gpu.vram_total_bytes),
    vramUsedBytes: nullableNumber(gpu.vram_used_bytes),
    temperatureC: nullableNumber(gpu.temperature_c, 150),
    hotspotC: nullableNumber(gpu.hotspot_c, 150),
    memoryTemperatureC: nullableNumber(gpu.memory_temperature_c, 150),
    powerW: nullableNumber(gpu.power_w),
  })) : null;
  return {
    cpuPercent: nullableNumber(cpu.utilization_percent, 100),
    memoryAvailableBytes: nullableNumber(memory.available_bytes),
    memoryUsedBytes: nullableNumber(memory.used_bytes),
    gpus,
  };
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function stateLabel(row) {
  if (row.kind === "managed" && row.state === "configured") {
    if (row.models.length === 0) return "Configurado — nenhum alias informado; inferência não testada";
    return "Configurado — inferência não testada";
  }
  switch (row.state) {
    case "available":
      return row.models.length === 0
        ? "Inventário acessível — nenhum alias autorizado informado"
        : "Disponível — inventário acessível; inferência não testada";
    case "unavailable": return "Indisponível";
    default: return "Estado desconhecido";
  }
}

function renderRuntimeRows(rows, list) {
  list.replaceChildren();
  if (rows.length === 0) {
    list.append(element("p", "empty-state", "Nenhum runtime local foi informado pela API."));
    return;
  }

  for (const row of rows) {
    const card = element("article", "runtime-card");
    const heading = element("h3", "", row.name);
    const state = element("p", "runtime-state", stateLabel(row));
    state.dataset.state = row.state;
    card.append(heading, state);

    if (row.models.length > 0) {
      const modelList = element("ul", "model-list");
      for (const alias of row.models) modelList.append(element("li", "", alias));
      card.append(modelList);
    } else {
      const empty = row.kind === "managed" && row.state === "configured"
        ? "Nenhum alias configurado."
        : "Nenhum modelo autorizado e disponível informado.";
      card.append(element("p", "empty-state", empty));
    }
    list.append(card);
  }
}

function renderStatus(data, root) {
  const status = root.querySelector("#api-status");
  const summary = root.querySelector("#runtime-summary");
  const detail = root.querySelector("#overview-detail");
  const checkedAt = root.querySelector("#checked-at");
  const list = root.querySelector("#runtime-list");
  const knownRuntimes = data.runtimes.filter((row) => row.kind !== "catalog");
  const modelCount = data.runtimes.reduce((total, row) => total + row.models.length, 0);

  status.textContent = data.apiAvailable ? "API local disponível" : "Estado da API desconhecido";
  summary.textContent = `${knownRuntimes.length} runtime(s) · ${modelCount} alias(es)`;
  detail.textContent = "A disponibilidade indica inventário acessível, não uma inferência validada.";
  checkedAt.dateTime = data.checkedAt.toISOString();
  checkedAt.textContent = data.checkedAt.toLocaleString("pt-BR");
  renderRuntimeRows(data.runtimes, list);
}

function renderError(root) {
  root.querySelector("#api-status").textContent = "API local indisponível";
  root.querySelector("#runtime-summary").textContent = "Status não atualizado";
  root.querySelector("#overview-detail").textContent = ERROR_COPY;
  root.querySelector("#checked-at").textContent = new Date().toLocaleString("pt-BR");
  renderRuntimeRows(UNKNOWN_CATALOG, root.querySelector("#runtime-list"));
}

function formatBytes(value) {
  if (value === null) return "Desconhecido";
  const gib = value / (1024 ** 3);
  return `${new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 }).format(gib)} GiB`;
}

function formatMetric(value, suffix = "") {
  if (value === null) return "Desconhecido";
  return `${new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 }).format(value)}${suffix}`;
}

function addHardwareValue(container, label, value) {
  const item = element("div", "hardware-value");
  item.append(element("span", "", label), element("strong", "", value));
  container.append(item);
}

function renderHardwareInventory(data, container) {
  container.replaceChildren();
  if (!data) {
    container.append(element("p", "empty-state", HARDWARE_ERROR_COPY));
    return;
  }
  const summary = element("article", "runtime-card hardware-card");
  summary.append(element("h4", "", "Sistema"));
  const systemName = [data.operatingSystem, data.osRelease].filter(Boolean).join(" ") || "Desconhecido";
  addHardwareValue(summary, "Sistema operacional", systemName);
  addHardwareValue(summary, "Arquitetura", data.architecture ?? "Desconhecido");
  addHardwareValue(summary, "Processador", data.cpuModel ?? "Desconhecido");
  addHardwareValue(summary, "Núcleos lógicos", data.logicalCores === null ? "Desconhecido" : String(data.logicalCores));
  addHardwareValue(summary, "Memória total", formatBytes(data.memoryTotalBytes));
  container.append(summary);

  if (data.gpus === null) {
    container.append(element("p", "empty-state", "Inventário de GPUs desconhecido."));
  } else if (data.gpus.length === 0) {
    container.append(element("p", "empty-state", "Nenhuma GPU foi informada pelo inventário."));
  } else {
    for (const gpu of data.gpus) {
      const card = element("article", "runtime-card hardware-card");
      const title = [gpu.vendor, gpu.description].filter(Boolean).join(" · ") || "GPU desconhecida";
      card.append(element("h4", "", title));
      addHardwareValue(card, "Endereço PCI", gpu.pciAddress ?? "Desconhecido");
      addHardwareValue(card, "Driver", gpu.driver ?? "Desconhecido");
      container.append(card);
    }
  }
}

function renderHardwareTelemetry(data, inventory, container) {
  container.replaceChildren();
  if (!data) {
    container.append(element("p", "empty-state", HARDWARE_ERROR_COPY));
    return;
  }
  const system = element("article", "runtime-card hardware-card");
  system.append(element("h4", "", "Processador e memória"));
  addHardwareValue(system, "Uso de CPU", formatMetric(data.cpuPercent, "%"));
  addHardwareValue(system, "Memória em uso", formatBytes(data.memoryUsedBytes));
  addHardwareValue(system, "Memória disponível", formatBytes(data.memoryAvailableBytes));
  container.append(system);

  const readings = new Map((data.gpus ?? []).filter((gpu) => gpu.pciAddress)
    .map((gpu) => [gpu.pciAddress, gpu]));
  const devices = inventory?.gpus ?? data.gpus ?? [];
  if (devices.length === 0) {
    container.append(element("p", "empty-state", "Nenhuma leitura de GPU disponível."));
    return;
  }
  for (const device of devices) {
    const reading = device.pciAddress ? readings.get(device.pciAddress) : null;
    const card = element("article", "runtime-card hardware-card");
    card.append(element("h4", "", device.description || device.vendor || "GPU"));
    if (!reading) {
      card.append(element("p", "telemetry-state", "Telemetria indisponível para este dispositivo."));
    } else {
      addHardwareValue(card, "Uso", formatMetric(reading.utilizationPercent, "%"));
      addHardwareValue(card, "VRAM usada", formatBytes(reading.vramUsedBytes));
      addHardwareValue(card, "VRAM total", formatBytes(reading.vramTotalBytes));
      addHardwareValue(card, "Temperatura", formatMetric(reading.temperatureC, " °C"));
      addHardwareValue(card, "Hotspot", formatMetric(reading.hotspotC, " °C"));
      addHardwareValue(card, "Temperatura da memória", formatMetric(reading.memoryTemperatureC, " °C"));
      addHardwareValue(card, "Potência", formatMetric(reading.powerW, " W"));
      if (reading.powerSource) addHardwareValue(card, "Fonte de potência", reading.powerSource);
      const state = reading.status === "partial" ? "Leitura parcial"
        : reading.status === "available" ? "Leitura disponível" : "Leitura indisponível";
      card.append(element("p", "telemetry-state", `${state}${reading.source ? ` · Fonte: ${reading.source}` : ""}`));
    }
    container.append(card);
  }
}

function renderHardware(data, root) {
  renderHardwareInventory(data.inventory, root.querySelector("#hardware-inventory"));
  renderHardwareTelemetry(data.resources, data.inventory,
    root.querySelector("#hardware-telemetry"));
  const checkedAt = root.querySelector("#hardware-checked-at");
  checkedAt.dateTime = data.checkedAt.toISOString();
  checkedAt.textContent = data.checkedAt.toLocaleString("pt-BR");
}

async function fetchHardware() {
  const [system, resources] = await Promise.allSettled([
    getJson("/v1/system"),
    getJson("/v1/resources"),
  ]);
  return {
    inventory: system.status === "fulfilled" ? normalizeHardware(system.value) : null,
    resources: resources.status === "fulfilled" ? normalizeResources(resources.value) : null,
    checkedAt: new Date(),
  };
}

function selectView() {
  const selected = ["models", "hardware"].includes(window.location.hash.slice(1))
    ? window.location.hash.slice(1) : "overview";
  const root = document.getElementById("app");
  root.querySelector("#overview").hidden = selected !== "overview";
  root.querySelector("#models").hidden = selected !== "models";
  root.querySelector("#hardware").hidden = selected !== "hardware";
  for (const link of document.querySelectorAll(".navigation a")) {
    if (link.hash === `#${selected}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
}

async function refresh() {
  const root = document.getElementById("app");
  const button = document.getElementById("refresh");
  button.disabled = true;
  root.querySelector("#api-status").textContent = "Consultando…";
  const hardwareRequest = fetchHardware();
  try {
    renderStatus(await fetchStatus(), root);
  } catch (_error) {
    renderError(root);
  }
  try {
    renderHardware(await hardwareRequest, root);
  } finally {
    button.disabled = false;
  }
}

document.getElementById("refresh").addEventListener("click", refresh);
window.addEventListener("hashchange", selectView);
selectView();
refresh();
