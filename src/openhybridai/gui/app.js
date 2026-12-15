const ERROR_COPY = "Não foi possível consultar a API local. Confira se o OpenHybridAI está em execução.";
const HARDWARE_ERROR_COPY = "Não foi possível consultar esta seção. Atualize o status ou confira a API local.";
const UNKNOWN_CATALOG = [{
  name: "Catálogo local",
  kind: "catalog",
  state: "unknown",
  models: [],
}];
const BOLT_MODEL = "nemotron-3.5-bolt:e4b-q4_K_M";
const QWEN_MODEL = "qwen3:4b-instruct-2507-q4_K_M";
const PRIORITY_STORAGE_KEY = "openhybridai.chat.local-priority.v1";
const MAX_MODEL_DOWNLOAD_POLLS = 900;
const MODEL_DOWNLOAD_POLL_MS = 1000;
let LOCAL_CHAT_ROUTES = [];
let chatMode = null;
const SKIP_SETUP_KEY = "openhybridai.setup.skipped";
let setupSkipped = false;
try { setupSkipped = window.localStorage.getItem(SKIP_SETUP_KEY) === "yes"; }
catch { /* Storage may be unavailable in private browsing. */ }

function skipSetup() {
  setupSkipped = true;
  try { window.localStorage.setItem(SKIP_SETUP_KEY, "yes"); } catch { /* Session only. */ }
  document.getElementById("first-setup").hidden = true;
  document.getElementById("chat-prompt").focus?.();
}

function cancelPicker() {
  if (chatInFlight) return;
  chatMode = null;
  document.getElementById("chat-picker").hidden = true;
  document.getElementById("chat-model").value = "";
  document.getElementById("chat-error").hidden = true;
  renderChatOptions();
  document.getElementById("chat-prompt").focus?.();
}
let chatOnlineReady = false;
let chatInFlight = false;
let modelAnalysisController = null;
let modelCatalogRevision = 0;
let lastModelCatalog = null;

function routeValue(runtime, model) {
  if (runtime === "amd" && model === BOLT_MODEL) return "bolt-amd";
  if (runtime === "amd" && model === QWEN_MODEL) return "qwen-amd";
  if (runtime === "nvidia" && model === QWEN_MODEL) return "qwen-nvidia";
  return `local:${runtime}:${model}`;
}

function routeLabel(runtime, model) {
  if (runtime === "amd" && model === BOLT_MODEL) return "Nemotron Bolt E4B · AMD";
  const accelerator = runtime === "amd" ? "AMD/ROCm" : runtime === "nvidia" ? "NVIDIA/CUDA" : runtime;
  if (model === QWEN_MODEL) return `Qwen3 4B · ${accelerator}`;
  const qwen = model.match(/^qwen3:(\d+(?:\.\d+)?b)(.*)$/i);
  const display = qwen ? `Qwen3 ${qwen[1]}${qwen[2].replaceAll("-", " ")}` : model;
  return `${display} — local ${accelerator}`;
}

function buildLocalChatRoutes(payload, status) {
  const runtimes = isRecord(payload?.runtimes) ? payload.runtimes : {};
  const routes = [];
  for (const [runtime, info] of Object.entries(runtimes)) {
    if (!isRecord(info) || info.state !== "available" || !Array.isArray(info.authorized_models)) continue;
    for (const model of info.authorized_models) {
      if (typeof model !== "string" || !model.trim()
          || (model === BOLT_MODEL
            && (runtime !== "amd" || status?.bolt?.authorized !== true))) continue;
      routes.push({ value: routeValue(runtime, model), runtime, model, label: routeLabel(runtime, model) });
    }
  }
  return routes.sort((left, right) => left.runtime.localeCompare(right.runtime)
    || left.model.localeCompare(right.model));
}

function chatPriority() {
  const automaticRoutes = LOCAL_CHAT_ROUTES.filter((route) => route.model !== BOLT_MODEL);
  let saved = [];
  try {
    const value = JSON.parse(window.localStorage.getItem(PRIORITY_STORAGE_KEY) ?? "[]");
    if (Array.isArray(value)) saved = value.filter((item) => automaticRoutes.some((route) => route.value === item));
  } catch (_error) {
    saved = [];
  }
  return [...new Set(saved), ...automaticRoutes.map((route) => route.value)
    .filter((value) => !saved.includes(value))];
}

function runtimeHasModel(payload, route) {
  const runtime = payload?.runtimes?.[route.runtime];
  return isRecord(runtime) && runtime.state === "available"
    && Array.isArray(runtime.authorized_models) && runtime.authorized_models.includes(route.model);
}

function renderChatPriority() {
  const list = document.getElementById("chat-priority-list");
  if (!list) return;
  const order = chatPriority();
  list.replaceChildren();
  order.forEach((value, index) => {
    const route = LOCAL_CHAT_ROUTES.find((item) => item.value === value);
    if (!route) return;
    const item = element("li", "", route.label);
    const controls = element("span", "priority-controls");
    for (const [direction, label, disabled] of [
      ["up", "↑", index === 0], ["down", "↓", index === order.length - 1],
    ]) {
      const button = element("button", "", label);
      button.type = "button";
      button.disabled = disabled;
      button.setAttribute("aria-label", `${direction === "up" ? "Subir" : "Descer"} ${route.label} na prioridade`);
      button.addEventListener("click", () => {
        const next = [...chatPriority()];
        const target = direction === "up" ? index - 1 : index + 1;
        [next[index], next[target]] = [next[target], next[index]];
        try { window.localStorage.setItem(PRIORITY_STORAGE_KEY, JSON.stringify(next)); } catch (_error) {}
        renderChatPriority();
      });
      controls.append(button);
    }
    item.append(controls);
    list.append(item);
  });
}

function updateChatDestination() {
  const value = document.getElementById("chat-model").value;
  const destination = document.getElementById("chat-destination");
  const priority = document.getElementById("chat-priority");
  const route = LOCAL_CHAT_ROUTES.find((item) => item.value === value);
  priority.hidden = chatMode !== "local" || value !== "auto";
  if (route) {
    destination.textContent = `Executa localmente no runtime ${route.runtime.toUpperCase()} (${route.model}).`;
  } else if (value === "ultra") {
    destination.textContent = "Envia a mensagem à API gratuita hospedada da NVIDIA após confirmação.";
  } else if (value === "auto") {
    destination.textContent = "Usa a primeira rota local disponível na prioridade escolhida, sem fallback após iniciar a inferência.";
  } else {
    destination.textContent = chatMode ? "Selecione um modelo disponível para continuar." : "Primeiro, escolha Neste computador ou Online.";
  }
}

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

function normalizeModelAnalysis(value) {
  if (!isRecord(value)) return null;
  const mode = (item) => {
    item = isRecord(item) ? item : {};
    const state = (value) => ["estimated_fit", "insufficient_memory"].includes(value) ? value : "unknown";
    return { name: nullableString(item.name), capacity: state(item.capacity), current: state(item.current),
      ram: nullableNumber(item.required_ram_bytes), vram: nullableNumber(item.required_vram_bytes) };
  };
  return { cpu: mode(value.cpu), gpu: mode(value.gpu),
    ramTotal: nullableNumber(value.ram_total_bytes), ramAvailable: nullableNumber(value.ram_available_bytes) };
}

function normalizeModelCatalog(payload) {
  if (!isRecord(payload) || !Array.isArray(payload.models)) return null;
  const models = payload.models.filter(isRecord).map((model) => ({
    alias: nullableString(model.alias),
    name: nullableString(model.name),
    sizeBytes: nullableNumber(model.size_bytes),
    minimumVramGib: nullableNumber(model.minimum_vram_gib),
    runtimes: Array.isArray(model.runtimes) ? model.runtimes.filter(isRecord).map((runtime) => ({
      runtime: nullableString(runtime.runtime),
      state: ["available", "unavailable"].includes(runtime.state) ? runtime.state : "unknown",
      installed: runtime.installed === true,
      authorized: runtime.authorized === true,
      analysis: normalizeModelAnalysis(runtime.analysis),
    })).filter((runtime) => runtime.runtime) : [],
  })).filter((model) => model.alias && model.name);
  return { models, compatibilityNote: nullableString(payload.compatibility_note),
    analyzedAt: payload.analysis_performed === true && typeof payload.analyzed_at === "string"
      && Number.isFinite(Date.parse(payload.analyzed_at)) ? payload.analyzed_at : null };
}

function modelSizeLabel(bytes) {
  if (bytes === null) return "Tamanho não informado";
  return `${new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 }).format(bytes / 1_000_000_000)} GB para baixar`;
}

function appendModelAnalysis(runtime, container) {
  if (!runtime.analysis) {
    container.append(element("p", "muted", "Computador ainda não analisado."));
    return;
  }
  container.append(element("p", "muted", `RAM total: ${formatBytes(runtime.analysis.ramTotal)}; disponível na consulta: ${formatBytes(runtime.analysis.ramAvailable)}.`));
  const status = { estimated_fit: "memória estimada suficiente", insufficient_memory: "memória insuficiente para a estimativa", unknown: "desconhecido" };
  for (const [key, label, performance] of [
    ["gpu", "GPU", "Potencial de menor latência, se o backend suportar a GPU e o modelo couber."],
    ["cpu", "CPU/RAM", "Tende a responder mais lentamente; depende do processador e da largura de banda da RAM."],
  ]) {
    const mode = runtime.analysis[key];
    const box = element("div", "model-estimate");
    box.append(element("strong", "", mode.name ? `${label} · ${mode.name}` : label));
    box.append(element("p", "muted", `Capacidade: ${status[mode.capacity]}. Agora: ${status[mode.current]}.`));
    box.append(element("p", "muted", `RAM necessária estimada (com reserva): ${formatBytes(mode.ram)}${key === "gpu" ? `; VRAM: ${formatBytes(mode.vram)}` : ""}.`));
    box.append(element("p", "muted", `Desempenho estimado: ${performance} Sem medição de tokens/s.`));
    container.append(box);
  }
  container.append(element("p", "muted", "Inferência não validada por esta análise. CPU/GPU são estimativas; o runtime decide a execução. A análise não altera o modo de execução."));
}

function renderModelCatalog(data, root = document) {
  const list = root.querySelector("#model-catalog-list");
  if (!list) return;
  lastModelCatalog = data;
  list.replaceChildren();
  if (!data || data.models.length === 0) {
    list.append(element("p", "empty-state", "Não foi possível carregar modelos gratuitos agora."));
    return;
  }
  for (const model of data.models) {
    const card = element("article", "model-catalog-card");
    card.append(element("h4", "", model.name));
    card.append(element("code", "model-alias", model.alias));
    const details = [modelSizeLabel(model.sizeBytes),
      model.minimumVramGib === null ? "VRAM mínima estimada: desconhecida"
        : `VRAM mínima estimada: ${formatMetric(model.minimumVramGib, " GiB")}`];
    card.append(element("p", "muted", details.join(" · ")));
    for (const runtime of model.runtimes) {
      const row = element("div", "model-runtime-option");
      const description = element("div", "");
      description.append(element("strong", "", runtime.runtime.toUpperCase()));
      description.append(element("p", "muted", runtime.state === "available"
        ? "Runtime acessível; backend e execução exigem validação."
        : "Runtime indisponível ou desconhecido. Inicie o serviço local para baixar ou executar modelos."));
      appendModelAnalysis(runtime, description);
      row.append(description);
      if (runtime.installed && runtime.authorized) {
        row.append(element("span", "model-installed", "Instalado e autorizado"));
      } else {
        const label = runtime.installed ? "Autorizar modelo instalado" : `Baixar para ${runtime.runtime.toUpperCase()}`;
        const button = element("button", "", label);
        button.type = "button";
        button.disabled = runtime.state !== "available";
        button.addEventListener("click", () => startModelDownload(
          runtime.runtime, model.alias, button, runtime.installed));
        row.append(button);
      }
      card.append(row);
    }
    list.append(card);
  }
  const note = root.querySelector("#model-download-status");
  if (note && data.compatibilityNote) note.textContent = data.compatibilityNote;
  const analysisStatus = root.querySelector("#model-analysis-status");
  if (analysisStatus) analysisStatus.textContent = data.analyzedAt
    ? `Análise pontual de ${new Date(data.analyzedAt).toLocaleString("pt-BR")}. A memória livre pode mudar; analise novamente antes de decidir. Referência: contexto de 4096 tokens; valores não calibrados por benchmark.`
    : "Analise seu computador para ver opções com placa de vídeo ou processador e memória.";
  const clear = root.querySelector("#model-analysis-clear");
  if (clear) clear.hidden = !data.analyzedAt;
}

function delay(milliseconds) {
  return new Promise((resolve) => window.setTimeout(resolve, milliseconds));
}

async function startModelDownload(runtime, alias, button, installed = false) {
  const action = installed ? "Concluir a autorização" : "Baixar";
  const sizeNote = installed ? "O modelo já está armazenado nesse runtime." : "O download pode ocupar vários gigabytes.";
  if (!window.confirm(`${action} de ${alias} para o runtime ${runtime.toUpperCase()}? ${sizeNote}`)) return;
  const status = document.getElementById("model-download-status");
  button.disabled = true;
  status.textContent = `Preparando download de ${alias}…`;
  try {
    const response = await fetch("/v1/models/download", {
      method: "POST", headers: { "Content-Type": "application/json" }, cache: "no-store",
      body: JSON.stringify({ runtime, model: alias, confirmed: true }),
    });
    const job = await response.json();
    if (!response.ok || typeof job.id !== "string" || !/^[a-f0-9]{32}$/.test(job.id)) {
      throw new Error("Download não iniciado.");
    }
    let finished = false;
    for (let attempt = 0; attempt < MAX_MODEL_DOWNLOAD_POLLS; attempt += 1) {
      const current = await getJson(`/v1/models/download/${job.id}`);
      const percent = Number.isFinite(current.percent) ? ` (${current.percent}%)` : "";
      status.textContent = `${typeof current.message === "string" ? current.message : "Download em andamento…"}${percent}`;
      if (["completed", "failed"].includes(current.state)) {
        finished = true;
        if (current.state === "completed") {
          status.textContent = "Download concluído. Atualizando o catálogo…";
          await refreshModelCatalog();
        } else {
          status.textContent = "Não foi possível concluir o download ou autorizar o modelo.";
        }
        break;
      }
      await delay(MODEL_DOWNLOAD_POLL_MS);
    }
    if (!finished) status.textContent = "A consulta de progresso atingiu o limite. O download pode continuar no runtime; atualize o catálogo depois.";
  } catch (_error) {
    status.textContent = "Não foi possível iniciar ou acompanhar o download. Confira o runtime e tente atualizar o catálogo.";
  } finally {
    button.disabled = false;
  }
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

function normalizeExecutionStatus(schedulerPayload, runtimePayload) {
  const source = isRecord(schedulerPayload) ? schedulerPayload : {};
  const count = (value) => Number.isSafeInteger(value) && value >= 0 ? value : null;
  const waitSeconds = nullableNumber(source.wait_seconds);
  const scheduler = {
    state: "unknown",
    active: count(source.active),
    pending: count(source.pending),
    maxActive: count(source.max_active),
    maxPending: count(source.max_pending),
    waitSeconds,
    uncertain: typeof source.execution_state_uncertain === "boolean"
      ? source.execution_state_uncertain : null,
    activeRuntimes: Array.isArray(source.active_runtimes)
      ? source.active_runtimes.filter((item) => typeof item === "string" && item.trim()) : [],
    residentRuntimes: Array.isArray(source.resident_runtimes)
      ? source.resident_runtimes.filter((item) => typeof item === "string" && item.trim()) : [],
  };
  if ([scheduler.active, scheduler.pending, scheduler.maxActive, scheduler.maxPending, waitSeconds]
    .every((value) => value !== null)) scheduler.state = "available";
  return { scheduler, runtimes: normalizeRuntimeCatalog(runtimePayload) };
}

async function fetchExecutionStatus() {
  const [scheduler, runtimes] = await Promise.allSettled([
    getJson("/v1/scheduler"), getJson("/v1/runtimes"),
  ]);
  const result = normalizeExecutionStatus(
    scheduler.status === "fulfilled" ? scheduler.value : null,
    runtimes.status === "fulfilled" ? runtimes.value : null,
  );
  return { ...result, checkedAt: new Date() };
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

function executionValue(value, suffix = "") {
  return value === null ? "Desconhecido"
    : `${new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 }).format(value)}${suffix}`;
}

function renderExecutionStatus(data, root) {
  const scheduler = data.scheduler;
  const status = root.querySelector("#execution-status");
  const queue = root.querySelector("#execution-queue");
  const uncertainty = root.querySelector("#execution-uncertainty");
  const runtimeNames = root.querySelector("#execution-runtime-names");
  const checkedAt = root.querySelector("#execution-checked-at");
  const runtimeList = root.querySelector("#execution-runtimes");
  const metrics = [
    ["Inferências ativas", scheduler.active], ["Na fila", scheduler.pending],
    ["Limite ativo", scheduler.maxActive], ["Limite da fila", scheduler.maxPending],
    ["Espera máxima", scheduler.waitSeconds === null ? null : scheduler.waitSeconds],
  ];
  status.textContent = scheduler.state === "available"
    ? "Estado da fila consultado." : "Estado da fila desconhecido; verifique a API local.";
  queue.replaceChildren();
  for (const [label, value] of metrics) {
    const item = element("div", "hardware-value");
    const suffix = label === "Espera máxima" && value !== null ? " s" : "";
    item.append(element("span", "", label), element("strong", "", executionValue(value, suffix)));
    queue.append(item);
  }
  uncertainty.textContent = scheduler.uncertain === true
    ? "Incerto: a API não consegue confirmar o estado de execução."
    : scheduler.uncertain === false ? "Estado de execução sem incerteza informada."
      : "Incerteza do estado de execução: desconhecida.";
  uncertainty.className = scheduler.uncertain === true ? "empty-state execution-uncertain" : "empty-state";
  const active = scheduler.activeRuntimes.length ? scheduler.activeRuntimes.join(", ") : "Não informado";
  const resident = scheduler.residentRuntimes.length ? scheduler.residentRuntimes.join(", ") : "Não informado";
  runtimeNames.textContent = `Runtimes ativos informados: ${active}. Residentes: ${resident}.`;
  checkedAt.dateTime = data.checkedAt.toISOString();
  checkedAt.textContent = data.checkedAt.toLocaleString("pt-BR");

  runtimeList.replaceChildren();
  if (data.runtimes.length === 0) {
    runtimeList.append(element("p", "empty-state", "Nenhum runtime informado."));
    return;
  }
  for (const runtime of data.runtimes) {
    const card = element("article", "runtime-card");
    card.append(element("h4", "", runtime.name));
    const availability = runtime.state === "available" ? "Disponível — inventário acessível"
      : runtime.state === "unavailable" ? "Indisponível"
        : runtime.state === "configured" ? "Configurado — isso não confirma processo ativo"
          : "Estado desconhecido";
    const state = element("p", "execution-runtime-state", availability);
    state.dataset.state = runtime.state;
    card.append(state);
    const processState = scheduler.activeRuntimes.includes(runtime.name) ? "Processo informado como ativo"
      : scheduler.residentRuntimes.includes(runtime.name) ? "Processo informado como residente"
        : "Processo ativo não informado";
    card.append(element("p", "muted", processState));
    runtimeList.append(card);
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

  status.textContent = data.apiAvailable ? "Serviço local conectado" : "Não foi possível confirmar o serviço local";
  summary.textContent = `${knownRuntimes.length} serviço(s) de IA · ${modelCount} modelo(s) listado(s)`;
  detail.textContent = "Confira abaixo quais modelos estão disponíveis. Abra Conversa para testar uma resposta da IA.";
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
  const selected = ["overview", "models", "chat", "execution", "hardware", "integrations", "diagnostics"].includes(window.location.hash.slice(1))
    ? window.location.hash.slice(1) : "chat";
  const root = document.getElementById("app");
  root.querySelector("#overview").hidden = selected !== "overview";
  root.querySelector("#models").hidden = selected !== "models";
  root.querySelector("#chat").hidden = selected !== "chat";
  root.querySelector("#execution").hidden = selected !== "execution";
  root.querySelector("#hardware").hidden = selected !== "hardware";
  root.querySelector("#diagnostics").hidden = selected !== "diagnostics";
  root.querySelector("#integrations").hidden = selected !== "integrations";
  for (const link of document.querySelectorAll(".navigation a")) {
    if (link.hash === `#${selected}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
}

function updateNvidiaSettings(status) {
  const configured = status?.configured === true;
  const badge = document.getElementById("nvidia-api-status");
  const message = document.getElementById("nvidia-api-message");
  const remove = document.getElementById("nvidia-api-remove");
  const environmentOnly = status?.environment_only === true;
  document.getElementById("nvidia-api-form").hidden = environmentOnly || !status;
  document.getElementById("nvidia-description").hidden = environmentOnly || !status;
  if (environmentOnly) {
    badge.textContent = configured ? "Configurada" : "Não configurada";
    badge.dataset.state = configured ? "available" : "unknown";
    message.textContent = "No Windows, a chave opcional vem da variável NVIDIA_API_KEY ao iniciar o aplicativo. Cada envio online exige confirmação.";
    return;
  }
  badge.textContent = configured ? "Chave salva" : "Não configurada";
  badge.dataset.state = configured ? "available" : "unknown";
  remove.hidden = !configured;
  if (configured) {
    message.textContent = "Chave salva com proteção local. Ela só será usada depois da confirmação de cada envio pelo Nemotron 3 Ultra.";
  } else if (status) {
    message.textContent = "Adicione a chave do endpoint gratuito. Salvar não envia prompts para a NVIDIA.";
  } else {
    message.textContent = ERROR_COPY;
  }
}

async function postNvidiaSettings(apiKey) {
  const response = await fetch("/v1/settings/nvidia", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    cache: "no-store",
    body: JSON.stringify({ api_key: apiKey }),
  });
  const result = await response.json();
  if (!response.ok || typeof result.configured !== "boolean") {
    throw new Error("Não foi possível salvar a chave.");
  }
  return result;
}

async function saveNvidiaSettings(event) {
  event.preventDefault();
  const input = document.getElementById("nvidia-api-key");
  const button = document.getElementById("nvidia-api-save");
  const message = document.getElementById("nvidia-api-message");
  const key = input.value;
  if (!key.trim()) {
    message.textContent = "Cole a chave NVIDIA antes de salvar.";
    return;
  }
  button.disabled = true;
  message.textContent = "Salvando no servidor local…";
  try {
    updateNvidiaSettings(await postNvidiaSettings(key));
    input.value = "";
    void refresh();
  } catch (_error) {
    message.textContent = "Não foi possível salvar a chave. Confira a API local e tente novamente.";
  } finally {
    button.disabled = false;
  }
}

async function removeNvidiaSettings() {
  if (!window.confirm("Remover a chave NVIDIA salva neste computador?")) return;
  const button = document.getElementById("nvidia-api-remove");
  button.disabled = true;
  try {
    updateNvidiaSettings(await postNvidiaSettings(""));
    document.getElementById("nvidia-api-key").value = "";
    void refresh();
  } catch (_error) {
    document.getElementById("nvidia-api-message").textContent =
      "Não foi possível remover a chave. Confira a API local e tente novamente.";
  } finally {
    button.disabled = false;
  }
}

function chatSelectionReady() {
  const value = document.getElementById("chat-model").value;
  if (chatMode === "online") return value === "ultra" && chatOnlineReady;
  if (chatMode !== "local") return false;
  return value === "auto" ? chatPriority().length > 0
    : LOCAL_CHAT_ROUTES.some((route) => route.value === value);
}

function updateChatControls() {
  const select = document.getElementById("chat-model");
  const help = document.getElementById("chat-mode-help");
  const setup = document.getElementById("chat-setup");
  for (const mode of ["local", "online"]) {
    const button = document.getElementById(`chat-mode-${mode}`);
    button.setAttribute("aria-pressed", String(chatMode === mode));
    button.disabled = chatInFlight;
  }
  select.disabled = chatInFlight || !chatMode;
  const send = document.getElementById("chat-send");
  const picking = !document.getElementById("chat-picker").hidden;
  send.disabled = chatInFlight || (picking && !chatSelectionReady());
  if (!chatInFlight) send.textContent = picking ? "Confirmar envio" : "Enviar";
  document.getElementById("compose-help").hidden = picking;
  document.getElementById("cancel-picker").disabled = chatInFlight;
  setup.hidden = true;
  if (!chatMode) {
    help.textContent = "Escolha onde a IA vai responder. Sua mensagem só será enviada quando você confirmar o envio.";
  } else if (chatMode === "local") {
    help.textContent = LOCAL_CHAT_ROUTES.length
      ? "Sua mensagem será processada neste computador. Escolha um modelo local abaixo."
      : "Nenhum modelo local está disponível agora. Confira os modelos instalados e os serviços em Modelos locais.";
    setup.hidden = LOCAL_CHAT_ROUTES.length > 0;
    setup.textContent = "Ver modelos locais";
    setup.setAttribute("href", "#models");
  } else {
    help.textContent = chatOnlineReady
      ? "A NVIDIA processará a mensagem pela internet. Vamos pedir sua confirmação antes de cada envio."
      : "A conexão online ainda não está pronta. Confira sua chave NVIDIA em Configurações e atualize o status.";
    setup.hidden = chatOnlineReady;
    setup.textContent = "Conectar IA online da NVIDIA";
    setup.setAttribute("href", "#integrations");
  }
  updateChatDestination();
}

function renderChatOptions() {
  const select = document.getElementById("chat-model");
  const previousValue = select.value;
  select.replaceChildren();
  const placeholder = element("option", "", "Escolha um modelo");
  placeholder.value = "";
  placeholder.disabled = true;
  select.append(placeholder);
  if (chatMode === "local") {
    for (const route of LOCAL_CHAT_ROUTES) {
      const option = element("option", "", route.label);
      option.value = route.value;
      select.append(option);
    }
    const automatic = element("option", "", "Automático — somente modelos locais");
    automatic.value = "auto";
    automatic.disabled = chatPriority().length === 0;
    select.append(automatic);
  } else if (chatMode === "online") {
    const ultra = element("option", "", "Nemotron 3 Ultra — API NVIDIA gratuita");
    ultra.value = "ultra";
    ultra.disabled = !chatOnlineReady;
    select.append(ultra);
  }
  select.value = [...select.options].some((option) => option.value === previousValue && !option.disabled)
    ? previousValue : "";
  renderChatPriority();
  updateChatControls();
}

function chooseChatMode(mode) {
  if (chatInFlight || !["local", "online"].includes(mode) || mode === chatMode) return;
  document.getElementById("chat-picker").hidden = false;
  chatMode = mode;
  document.getElementById("chat-model").value = "";
  document.getElementById("chat-error").hidden = true;
  renderChatOptions();
  const select = document.getElementById("chat-model");
  select.value = [...select.options].find((option) => option.value && !option.disabled)?.value ?? "";
  updateChatControls();
}

function updateChatOptions(status, runtimePayload) {
  LOCAL_CHAT_ROUTES = buildLocalChatRoutes(runtimePayload, status);
  chatOnlineReady = status?.nvidia_ultra?.configured === true;
  const setup = document.getElementById("first-setup");
  setup.hidden = setupSkipped || chatOnlineReady || LOCAL_CHAT_ROUTES.length > 0 || !runtimePayload;
  if (!setup.hidden) {
    const available = Object.values(runtimePayload.runtimes ?? {}).some(r => r?.state === "available");
    document.getElementById("setup-guide").textContent = available
      ? "O Ollama está conectado. Veja os modelos locais para escolher uma IA ou explore o aplicativo agora."
      : "Não conseguimos conectar ao Ollama. Para usar IA local, instale ou inicie o Ollama e clique em Atualizar status. Você também pode explorar o aplicativo agora.";
  }
  renderChatOptions();
}

function appendChatMessage(role, text, label = null) {
  const item = element("article", `chat-message chat-message-${role}`);
  item.append(element("strong", "", role === "user" ? "Você" : label ?? "Modelo"));
  item.append(element("p", "", text));
  document.getElementById("chat-messages").append(item);
}

function inferenceErrorMessage(payload) {
  const reasons = Array.isArray(payload?.reasons) ? payload.reasons : [];
  if (reasons.includes("ram_low")) {
    return "Inferência bloqueada por pouca memória RAM disponível. Feche aplicativos ou abas que não estiver usando e tente novamente.";
  }
  if (reasons.includes("target_vram_low")) {
    return "Inferência bloqueada por pouca memória disponível na placa de vídeo (VRAM). Feche outros aplicativos que usam essa GPU e tente novamente.";
  }
  if (reasons.includes("swap_occupancy_high")) {
    return "Inferência bloqueada porque a memória de troca (swap) está muito ocupada. Feche aplicativos ou abas que não estiver usando e tente novamente.";
  }
  return "Não foi possível concluir a inferência. Confira os runtimes e a conexão local.";
}

async function submitChat(event) {
  event.preventDefault();
  const prompt = document.getElementById("chat-prompt").value.trim();
  const model = document.getElementById("chat-model").value;
  const error = document.getElementById("chat-error");
  const button = document.getElementById("chat-send");
  if (!prompt || chatInFlight) return;
  if (!chatSelectionReady()) {
    document.getElementById("chat-picker").hidden = false;
    updateChatControls();
    document.getElementById("chat-mode-local").focus?.();
    return;
  }
  if (model === "ultra" && !window.confirm(
    "Esta mensagem será enviada ao endpoint gratuito da NVIDIA para processamento pelo Nemotron 3 Ultra. Deseja continuar?")) return;

  error.hidden = true;
  chatInFlight = true;
  updateChatControls();
  button.textContent = "Processando…";
  try {
    let selectedRoute = LOCAL_CHAT_ROUTES.find((route) => route.value === model);
    if (model === "auto") {
      const runtimePayload = await getJson("/v1/runtimes");
      selectedRoute = chatPriority().map((value) => LOCAL_CHAT_ROUTES.find((route) => route.value === value))
        .find((route) => route && runtimeHasModel(runtimePayload, route));
      if (!selectedRoute) throw new Error("Nenhuma rota local autorizada e disponível foi encontrada.");
    }
    const remote = model === "ultra";
    const response = await fetch(remote ? "/v1/nvidia/chat" : "/v1/inference", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      cache: "no-store",
      body: JSON.stringify(remote
        ? { prompt, confirmed: true }
        : { model: selectedRoute.model, prompt, provider: "local", runtime: selectedRoute.runtime }),
    });
    const result = await response.json();
    if (!response.ok || typeof result?.response !== "string") {
      error.textContent = inferenceErrorMessage(remote ? null : result);
      error.hidden = false;
      return;
    }
    appendChatMessage("user", prompt);
    appendChatMessage("assistant", result.response, remote ? "Nemotron 3 Ultra — API NVIDIA" : selectedRoute.label);
    document.getElementById("chat-prompt").value = "";
  } catch (_requestError) {
    error.textContent = inferenceErrorMessage(null);
    error.hidden = false;
  } finally {
    chatInFlight = false;
    updateChatControls();

  }
}

document.getElementById("skip-setup").addEventListener("click", skipSetup);
document.getElementById("cancel-picker").addEventListener("click", cancelPicker);
document.getElementById("chat-model").addEventListener("change", updateChatControls);
for (const mode of ["local", "online"]) {
  document.getElementById(`chat-mode-${mode}`).addEventListener("click", () => chooseChatMode(mode));
}
document.getElementById("chat-form").addEventListener("submit", submitChat);
document.getElementById("nvidia-api-form").addEventListener("submit", saveNvidiaSettings);
document.getElementById("nvidia-api-remove").addEventListener("click", removeNvidiaSettings);

const DIAGNOSTIC_ROUTES = {
  health: "/health", storage: "/v1/storage", runtimes: "/v1/runtimes", guard: "/v1/desktop-guard",
};
const DIAGNOSTIC_TITLES = {
  health: "API local", storage: "Armazenamento", runtimes: "Runtimes configurados", guard: "Monitoramento do Desktop Guard",
};

function diagnosticLines(kind, payload) {
  if (!isRecord(payload)) return ["Estado desconhecido. Atualize o status para consultar novamente."];
  const tri = (value) => value === true ? "Sim" : value === false ? "Não" : "Desconhecido";
  if (kind === "health") return [payload.status === "ok" ? "API respondendo." : "Não foi possível confirmar o serviço local."];
  if (kind === "storage") {
    const lines = [payload.ready === true ? "Armazenamento pronto."
      : payload.ready === false ? "Armazenamento indisponível. Confira o volume configurado e as permissões de acesso."
        : "Disponibilidade do armazenamento desconhecida."];
    for (const [key, label] of [["config", "Configurações"], ["state", "Estado"], ["assets", "Arquivos dos modelos"]]) {
      const item = isRecord(payload[key]) ? payload[key] : {};
      lines.push(`${label}: pronto — ${tri(item.ready)}; gravável — ${tri(item.writable)}.`);
    }
    return lines;
  }
  if (kind === "runtimes") {
    if (!isRecord(payload.runtimes)) return ["Inventário desconhecido."];
    const lines = Object.entries(payload.runtimes).map(([name, item]) => {
      const state = item?.state === "available" ? "inventário disponível; inferência não confirmada"
        : item?.state === "unavailable" ? "indisponível; confira se o serviço local está iniciado"
          : "estado desconhecido";
      return `${name}: ${state}.`;
    });
    if (typeof payload.default_runtime === "string") lines.unshift(`Runtime padrão: ${payload.default_runtime}.`);
    return lines.length ? lines : ["Nenhum runtime informado."];
  }
  if (kind === "guard") {
    const lines = [`Monitoramento adaptativo habilitado: ${tri(payload.enabled)}.`];
    if (payload.enabled !== true) {
      lines.push("Esse estado não informa se as verificações de proteção por solicitação estão habilitadas.");
      return lines;
    }
    lines.push(payload.stale === false ? "Amostra periódica recente; não garante admissão da próxima inferência."
      : "Amostra antiga ou desconhecida; aguarde uma nova leitura.");
    const reasons = {
      ram_low: "Pouca RAM disponível. Feche aplicativos ou abas sem uso.",
      target_vram_low: "Pouca VRAM disponível. Libere memória da GPU selecionada.",
      swap_occupancy_high: "Swap muito ocupada. Reduza o uso de memória.",
      cpu_busy: "CPU ocupada. Aguarde a carga diminuir.",
    };
    if (!isRecord(payload.runtimes) || !Object.keys(payload.runtimes).length) lines.push("Sem observações por runtime.");
    for (const [name, item] of Object.entries(isRecord(payload.runtimes) ? payload.runtimes : {})) {
      const values = item?.last_pressure_reasons;
      const messages = Array.isArray(values) ? values.map((reason) => reasons[reason] ?? "Outro motivo de pressão ou leitura indisponível.") : null;
      lines.push(`${name}: ${messages === null ? "motivos desconhecidos" : messages.length
        ? messages.join(" ") : "nenhuma pressão registrada na última observação; não confirma inferência"}.`);
    }
    return lines;
  }
  return ["Estado desconhecido."];
}

async function refreshDiagnostics(root = document) {
  const list = root.querySelector("#diagnostics-list");
  list.replaceChildren();
  await Promise.allSettled(Object.entries(DIAGNOSTIC_ROUTES).map(async ([kind, path]) => {
    const card = element("article", "runtime-card");
    card.append(element("h3", "", DIAGNOSTIC_TITLES[kind]));
    const body = element("div", "");
    body.append(element("p", "muted", "Consultando…"));
    card.append(body);
    list.append(card);
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 10000);
    try {
      const response = await fetch(path, { method: "GET", cache: "no-store", signal: controller.signal });
      if (!response.ok && !(kind === "storage" && response.status === 503)) throw new Error("Consulta indisponível");
      const lines = diagnosticLines(kind, await response.json());
      body.replaceChildren(...lines.map((line) => element("p", "muted", line)));
    } catch (_error) {
      body.replaceChildren(element("p", "empty-state", "Consulta indisponível. Confira a API local e atualize o status."));
    } finally {
      window.clearTimeout(timeout);
      body.append(element("p", "checked-at", `Consulta: ${new Date().toLocaleString("pt-BR")}`));
    }
  }));
}

function clearModelAnalysis() {
  modelCatalogRevision += 1;
  modelAnalysisController?.abort();
  modelAnalysisController = null;
  document.getElementById("model-analyze").disabled = false;
  if (lastModelCatalog) renderModelCatalog({ ...lastModelCatalog, analyzedAt: null,
    compatibilityNote: "Autorize uma nova análise para consultar estimativas.",
    models: lastModelCatalog.models.map((model) => ({ ...model,
      runtimes: model.runtimes.map((runtime) => ({ ...runtime, analysis: null })) })) });
  document.getElementById("model-analysis-clear").hidden = true;
  document.getElementById("model-analysis-status").textContent = "Análise não realizada. Autorize uma nova consulta local.";
}

async function refreshModelCatalog() {
  clearModelAnalysis();
  const revision = modelCatalogRevision;
  try {
    const data = normalizeModelCatalog(await getJson("/v1/models/catalog"));
    if (revision === modelCatalogRevision) renderModelCatalog(data);
  } catch (_error) {
    if (revision === modelCatalogRevision) renderModelCatalog(null);
  }
}

async function analyzeModelCatalog() {
  if (!window.confirm("Permitir a consulta do processador (CPU), da memória (RAM), das placas de vídeo (GPU e VRAM) e dos serviços de IA deste computador? Os dados não serão enviados a terceiros. Nenhum modelo será baixado ou executado. As recomendações são estimativas, não testes de funcionamento.")) return;
  clearModelAnalysis();
  const revision = modelCatalogRevision;
  const controller = new AbortController();
  modelAnalysisController = controller;
  const button = document.getElementById("model-analyze");
  const status = document.getElementById("model-analysis-status");
  button.disabled = true;
  document.getElementById("model-analysis-clear").hidden = false;
  status.textContent = "Analisando seu computador…";
  const timeout = window.setTimeout(() => controller.abort(), 15000);
  try {
    const response = await fetch("/v1/models/analyze", { method: "POST", cache: "no-store",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify({ confirmed: true }), signal: controller.signal });
    if (!response.ok) throw new Error("Analysis unavailable");
    const data = normalizeModelCatalog(await response.json());
    if (!data?.analyzedAt) throw new Error("Invalid analysis");
    if (revision === modelCatalogRevision) renderModelCatalog(data);
  } catch (_error) {
    if (revision === modelCatalogRevision) status.textContent = "Não foi possível analisar seu computador. Confira se o serviço local está conectado e tente novamente.";
  } finally {
    window.clearTimeout(timeout);
    if (revision === modelCatalogRevision) {
      modelAnalysisController = null;
      button.disabled = false;
    }
  }
}

document.getElementById("model-analyze").addEventListener("click", analyzeModelCatalog);
document.getElementById("model-analysis-clear").addEventListener("click", clearModelAnalysis);

async function refresh() {
  const root = document.getElementById("app");
  const button = document.getElementById("refresh");
  button.disabled = true;
  root.querySelector("#api-status").textContent = "Consultando…";
  const diagnosticsRequest = refreshDiagnostics(root);
  const hardwareRequest = window.location.hash === "#hardware" ? fetchHardware() : Promise.resolve(null);
  const executionRequest = fetchExecutionStatus();
  await refreshModelCatalog();
  try {
    const [chatStatus, runtimePayload] = await Promise.all([
      getJson("/v1/chat/status"), getJson("/v1/runtimes"),
    ]);
    updateChatOptions(chatStatus, runtimePayload);
  } catch (_error) {
    updateChatOptions(null, null);
  }
  try {
    updateNvidiaSettings(await getJson("/v1/settings/nvidia"));
  } catch (_error) {
    updateNvidiaSettings(null);
  }
  try {
    renderStatus(await fetchStatus(), root);
  } catch (_error) {
    renderError(root);
  }
  renderExecutionStatus(await executionRequest, root);
  try {
    const hardware = await hardwareRequest;
    if (hardware) renderHardware(hardware, root);
    await diagnosticsRequest;
  } finally {
    button.disabled = false;
  }
}

document.getElementById("refresh").addEventListener("click", refresh);
window.addEventListener("hashchange", () => {
  selectView();
  if (window.location.hash === "#hardware") refresh();
});
selectView();
refresh();
