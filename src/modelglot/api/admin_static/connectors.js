(() => {
  "use strict";

  const CONNECTOR_IDS = new Set([
    "composio",
    "microsoft365",
    "cua-driver",
    "headroom",
    "rtk",
  ]);
  const CONNECTOR_NAMES = {
    composio: "Composio",
    microsoft365: "Microsoft 365",
    "cua-driver": "Cua Driver",
    headroom: "Headroom",
    rtk: "RTK",
  };
  const CONNECTOR_ICONS = {
    composio: "composio.png",
    microsoft365: "microsoft-365.png",
    "cua-driver": "cua-driver.png",
    headroom: "headroom.png",
    rtk: "rtk.png",
  };
  const KINDS = new Set(["remote_oauth", "local_mcp", "command_optimizer"]);
  const TRANSPORTS = new Set(["http", "stdio", "none"]);
  const POLICIES = new Set([
    "enabled_by_default",
    "opt_in",
    "recommended_opt_in",
  ]);
  const AVAILABILITIES = new Set([
    "not_installed",
    "available",
    "missing",
    "error",
  ]);
  const CONFIGURATIONS = new Set([
    "not_configured",
    "configured",
    "disabled",
    "drifted",
    "error",
  ]);
  const OWNERSHIPS = new Set(["modelglot", "external", "vendor", "unknown"]);
  const STATES = new Set([
    "not_installed",
    "available",
    "configured",
    "missing",
    "disabled",
    "drifted",
    "error",
  ]);
  const TARGETS = new Set(["claude_desktop_3p", "claude_code"]);
  const STATE_LABELS = {
    not_installed: "Not installed",
    available: "Available",
    configured: "Configured",
    missing: "Missing",
    disabled: "Disabled",
    drifted: "Drifted",
    error: "Error",
  };
  const OWNERSHIP_LABELS = {
    modelglot: "Managed",
    external: "External",
    vendor: "Vendor managed",
    unknown: "Ownership unknown",
  };
  const KIND_LABELS = {
    remote_oauth: "Remote connector",
    local_mcp: "Local MCP",
    command_optimizer: "Command optimizer",
  };
  const TARGET_LABELS = {
    claude_desktop_3p: "Claude Desktop",
    claude_code: "Claude Code CLI",
  };
  const INVALID_REPORT = "Invalid connector inventory";
  const byId = (id) => document.getElementById(id);
  const root = byId("connectorInventoryRoot");
  const refreshButton = byId("connectorInventoryRefresh");
  const assetBase = new URL(".", document.currentScript.src);
  let requestApi = null;
  let active = false;
  let flight = null;
  let requestController = null;
  let latestRequest = 0;
  let loading = false;
  let inventory = null;
  let errorMessage = "";

  function invalidReport() {
    throw new Error(INVALID_REPORT);
  }

  function isRecord(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  function boundedString(value, maximum = 256) {
    if (typeof value !== "string" || value.length > maximum) invalidReport();
    return value;
  }

  function nullableString(value, maximum = 256) {
    if (value === undefined || value === null) return null;
    return boundedString(value, maximum);
  }

  function version(value) {
    if (value === undefined || value === null) return null;
    const result = boundedString(value, 64);
    if (!/^[A-Za-z0-9][A-Za-z0-9._+\-]{0,63}$/.test(result)) invalidReport();
    return result;
  }

  function enumValue(value, allowed) {
    if (!allowed.has(value)) invalidReport();
    return value;
  }

  function normalizeComponent(value) {
    if (!isRecord(value)) invalidReport();
    return {
      availability: enumValue(value.availability, AVAILABILITIES),
      ownership: enumValue(value.ownership, OWNERSHIPS),
      installed_version: version(value.installed_version),
      supported_version: version(value.supported_version),
    };
  }

  function normalizeTarget(value) {
    if (!isRecord(value)) invalidReport();
    return {
      target: enumValue(value.target, TARGETS),
      state: enumValue(value.state, STATES),
      availability: enumValue(value.availability, AVAILABILITIES),
      configuration: enumValue(value.configuration, CONFIGURATIONS),
      ownership: enumValue(value.ownership, OWNERSHIPS),
      message: boundedString(value.message, 512),
    };
  }

  function normalizeConnector(value) {
    if (!isRecord(value)) invalidReport();
    const id = boundedString(value.id, 64);
    if (!CONNECTOR_IDS.has(id)) invalidReport();
    const icon = value.icon === null ? null : boundedString(value.icon, 64);
    if (icon !== null && icon !== CONNECTOR_ICONS[id]) invalidReport();
    const targets = value.targets;
    if (!Array.isArray(targets) || targets.length > 2) invalidReport();
    return {
      id,
      name: CONNECTOR_NAMES[id],
      description: boundedString(value.description, 512),
      kind: enumValue(value.kind, KINDS),
      transport: enumValue(value.transport, TRANSPORTS),
      default_policy: enumValue(value.default_policy, POLICIES),
      icon,
      component: normalizeComponent(value.component),
      targets: targets.map(normalizeTarget),
    };
  }

  function normalizeInventory(payload) {
    if (!isRecord(payload) || !Array.isArray(payload.connectors)) invalidReport();
    if (payload.connectors.length > CONNECTOR_IDS.size) invalidReport();
    const generatedAt = boundedString(payload.generated_at, 64);
    if (!Number.isFinite(Date.parse(generatedAt))) invalidReport();
    const connectors = payload.connectors.map(normalizeConnector);
    const ids = new Set(connectors.map((connector) => connector.id));
    if (ids.size !== connectors.length) invalidReport();
    return { generated_at: generatedAt, connectors };
  }

  function badge(text, kind = "") {
    const element = document.createElement("span");
    element.className = `connector-inventory-badge${kind ? ` ${kind}` : ""}`;
    element.textContent = text;
    return element;
  }

  function stateBadge(state) {
    return badge(STATE_LABELS[state], `state-${state}`);
  }

  function connectorBadges(connector) {
    const badges = [];
    const values = new Set();
    if (connector.default_policy === "recommended_opt_in") {
      values.add("Recommended");
    }
    const ownership = new Set([
      connector.component.ownership,
      ...connector.targets.map((target) => target.ownership),
    ]);
    if (ownership.has("external")) values.add("External");
    if (ownership.has("modelglot")) values.add("Managed");
    if (
      connector.targets.some(
        (target) =>
          target.configuration === "configured" || target.state === "configured",
      )
    ) {
      values.add("Configured");
    }
    if (connector.targets.some((target) => target.state === "missing")) {
      values.add("Missing");
    }
    if (connector.targets.some((target) => target.state === "error")) {
      values.add("Error");
    }
    values.forEach((value) => badges.push(badge(value)));
    return badges;
  }

  function metadata(label, value) {
    const row = document.createElement("div");
    const term = document.createElement("dt");
    const detail = document.createElement("dd");
    term.textContent = label;
    detail.textContent = value;
    row.append(term, detail);
    return row;
  }

  function renderTarget(target) {
    const row = document.createElement("div");
    row.className = "connector-inventory-target";
    row.dataset.connectorTarget = target.target;
    const heading = document.createElement("div");
    heading.className = "connector-inventory-target-heading";
    const name = document.createElement("strong");
    name.textContent = TARGET_LABELS[target.target];
    heading.append(name, stateBadge(target.state));
    const details = document.createElement("dl");
    details.append(
      metadata("Configuration", target.configuration.replaceAll("_", " ")),
      metadata("Ownership", OWNERSHIP_LABELS[target.ownership]),
    );
    const message = document.createElement("p");
    message.className = "connector-inventory-target-message";
    message.textContent = target.message;
    row.append(heading, details, message);
    return row;
  }

  function renderConnector(connector) {
    const card = document.createElement("article");
    card.className = "connector-inventory-card";
    card.dataset.connectorCard = connector.id;
    const heading = document.createElement("div");
    heading.className = "connector-inventory-card-heading";
    const identity = document.createElement("div");
    identity.className = "connector-inventory-identity";
    if (connector.icon) {
      const icon = document.createElement("img");
      icon.className = "connector-inventory-icon";
      icon.src = new URL(`connectors/${connector.icon}`, assetBase).href;
      icon.alt = "";
      icon.width = 32;
      icon.height = 32;
      identity.appendChild(icon);
    }
    const title = document.createElement("h5");
    title.textContent = connector.name;
    identity.appendChild(title);
    const description = document.createElement("p");
    description.className = "connector-inventory-description";
    description.textContent = connector.description;
    const badges = document.createElement("div");
    badges.className = "connector-inventory-badges";
    connectorBadges(connector).forEach((value) => badges.appendChild(value));
    heading.append(identity, badges);
    const details = document.createElement("dl");
    details.className = "connector-inventory-metadata";
    details.append(
      metadata("Type", KIND_LABELS[connector.kind]),
      metadata("Component", STATE_LABELS[connector.component.availability]),
      metadata("Installed version", connector.component.installed_version || "Not reported"),
      metadata(
        "Supported version",
        connector.component.supported_version || "Not reported",
      ),
    );
    const targets = document.createElement("div");
    targets.className = "connector-inventory-targets";
    connector.targets.forEach((target) => targets.appendChild(renderTarget(target)));
    card.append(heading, description, details, targets);
    return card;
  }

  function renderInventory(payload) {
    const normalized = normalizeInventory(payload);
    inventory = normalized;
    errorMessage = "";
    document.querySelectorAll("[data-connector-group]").forEach((group) => {
      group.replaceChildren();
    });
    normalized.connectors.forEach((connector) => {
      const group = connector.kind === "command_optimizer"
        ? "token_optimization"
        : "connectors";
      const container = document.querySelector(
        `[data-connector-group="${group}"]`,
      );
      container?.appendChild(renderConnector(connector));
    });
    const generatedAt = byId("connectorInventoryGeneratedAt");
    generatedAt.dateTime = normalized.generated_at;
    generatedAt.textContent = normalized.generated_at;
    renderRegions();
    return normalized;
  }

  function renderRegions() {
    root.dataset.active = String(active);
    root.setAttribute("aria-busy", String(loading));
    refreshButton.disabled = loading;
    refreshButton.textContent = loading ? "Refreshing…" : "Refresh";
    refreshButton.setAttribute("aria-busy", String(loading));
    byId("connectorInventoryLoading").hidden = !loading;
    byId("connectorInventoryLoading").textContent = inventory
      ? "Refreshing connector inventory… Last valid data remains visible."
      : "Loading connector inventory…";
    byId("connectorInventoryError").hidden = !errorMessage;
    byId("connectorInventoryError").textContent = errorMessage;
    byId("connectorInventoryCards").hidden = !inventory;
  }

  function refresh() {
    if (flight) return flight;
    if (typeof requestApi !== "function") {
      errorMessage = "Connector inventory is not ready. Reload the Admin page and try again.";
      renderRegions();
      return Promise.resolve(false);
    }
    const request = ++latestRequest;
    const controller = new AbortController();
    requestController = controller;
    loading = true;
    errorMessage = "";
    renderRegions();
    flight = (async () => {
      try {
        const payload = await requestApi("/admin/api/connectors", {
          signal: controller.signal,
        });
        if (request !== latestRequest) return false;
        renderInventory(payload);
        return true;
      } catch (error) {
        if (request !== latestRequest) return false;
        const invalid = error instanceof Error && error.message === INVALID_REPORT;
        const detail = invalid
          ? "The server returned an invalid connector inventory."
          : error instanceof Error && error.message
            ? error.message
            : "The inventory request failed.";
        errorMessage = `Could not refresh connector inventory. ${detail}${inventory ? " Last valid data is still shown." : ""}`;
        renderRegions();
        return false;
      } finally {
        if (request === latestRequest) {
          loading = false;
          flight = null;
          requestController = null;
          renderRegions();
        }
      }
    })();
    return flight;
  }

  function setActive(nextActive, request) {
    active = Boolean(nextActive);
    if (typeof request === "function") requestApi = request;
    if (!active && flight) {
      latestRequest += 1;
      requestController?.abort();
      requestController = null;
      flight = null;
      loading = false;
    }
    renderRegions();
    return active ? refresh() : Promise.resolve(false);
  }

  refreshButton.addEventListener("click", () => {
    void refresh();
  });

  window.modelglotConnectors = { refresh, renderInventory, setActive };
})();
