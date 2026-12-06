const ERROR_COPY = "Não foi possível consultar a API local. Confira se o OpenHybridAI está em execução.";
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

function selectView() {
  const selected = window.location.hash === "#models" ? "models" : "overview";
  const root = document.getElementById("app");
  root.querySelector("#overview").hidden = selected !== "overview";
  root.querySelector("#models").hidden = selected !== "models";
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
  try {
    renderStatus(await fetchStatus(), root);
  } catch (_error) {
    renderError(root);
  } finally {
    button.disabled = false;
  }
}

document.getElementById("refresh").addEventListener("click", refresh);
window.addEventListener("hashchange", selectView);
selectView();
refresh();
