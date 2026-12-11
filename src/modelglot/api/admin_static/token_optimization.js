(() => {
  "use strict";

  const INVALID_REPORT = "Invalid token optimization report";
  const STATE_LABELS = {
    available: "Available",
    not_installed: "Not installed",
    timeout: "Timed out",
    invalid_output: "Invalid output",
    error: "Unavailable",
  };
  const TOOLS = {
    rtk: {
      cardId: "tokenOptimizationRtk",
      stateId: "tokenOptimizationRtkState",
      source: "rtk gain --format json",
      counters: ["tokens_saved", "total_commands", "tokens_before", "tokens_after", "savings_percent"],
    },
    headroom: {
      cardId: "tokenOptimizationHeadroom",
      stateId: "tokenOptimizationHeadroomState",
      source: "headroom savings --json",
      counters: ["tokens_saved", "calls", "tokens_before", "savings_percent"],
    },
  };
  const SVG_NS = "http://www.w3.org/2000/svg";
  const USAGE_GROUPING_NOTES = {
    day: "Daily rows combine all providers and models. Choose Provider and model to inspect routing attribution.",
    provider: "Provider rows combine all models. Choose Provider and model to inspect gateway and upstream model identities.",
    model: "Provider and model rows preserve gateway and upstream model identities.",
  };
  const byId = (id) => document.getElementById(id);
  const root = byId("tokenOptimizationRoot");
  const refreshButton = byId("tokenOptimizationRefresh");
  let requestApi = null;
  let active = false;
  let flight = null;
  let requestController = null;
  let latestRequest = 0;
  let loading = false;
  let report = null;
  let errorMessage = "";
  let usageReport = null;
  let usageError = "";
  let usageLoading = false;
  let usageFlight = null;
  let usageController = null;
  let usageRequest = 0;

  function invalidReport() {
    throw new Error(INVALID_REPORT);
  }

  function isRecord(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  function nullableString(value) {
    if (value === undefined || value === null) return null;
    if (typeof value !== "string") invalidReport();
    return value.trim() || null;
  }

  function counter(value, percentage = false) {
    if (value === undefined || value === null) return null;
    if (typeof value !== "number" || !Number.isFinite(value) || value < 0) invalidReport();
    if (percentage ? false : !Number.isSafeInteger(value)) invalidReport();
    return value;
  }

  function normalizeDaily(value) {
    if (value === undefined || value === null) return [];
    if (!Array.isArray(value) || value.length > 31) invalidReport();
    return value.map((row) => {
      if (!isRecord(row) || typeof row.date !== "string" || !Number.isFinite(Date.parse(`${row.date}T00:00:00Z`)) || row.basis !== "tool_reported") invalidReport();
      return {
        date: row.date,
        tokens_saved: counter(row.tokens_saved),
        tokens_before: counter(row.tokens_before),
        tokens_after: counter(row.tokens_after),
        savings_percent: counter(row.savings_percent, true),
      };
    });
  }

  function normalizeTool(tool, value) {
    if (!isRecord(value) || !Object.prototype.hasOwnProperty.call(STATE_LABELS, value.state)) invalidReport();
    if (value.source !== TOOLS[tool].source || value.basis !== "tool_reported") invalidReport();
    const normalized = {
      state: value.state,
      version: nullableString(value.version),
      source: value.source,
      basis: value.basis,
      message: nullableString(value.message),
    };
    TOOLS[tool].counters.forEach((name) => {
      normalized[name] = counter(value[name], name === "savings_percent");
    });
    if (tool === "rtk") normalized.daily = normalizeDaily(value.daily);
    return normalized;
  }

  function normalizeExternal(payload) {
    if (!isRecord(payload) || payload.schema_version !== 1 || !isRecord(payload.optimizations)) invalidReport();
    if (typeof payload.generated_at !== "string" || !Number.isFinite(Date.parse(payload.generated_at))) invalidReport();
    return {
      schema_version: 1,
      generated_at: payload.generated_at,
      optimizations: {
        rtk: normalizeTool("rtk", payload.optimizations.rtk),
        headroom: normalizeTool("headroom", payload.optimizations.headroom),
      },
    };
  }

  function formatCounter(value, percentage = false) {
    if (value === null) return "Not reported";
    const formatted = value.toLocaleString("en-US", { maximumFractionDigits: 2 });
    return percentage ? `${formatted}%` : formatted;
  }

  function fallbackMessage(tool, toolReport) {
    if (toolReport.state === "available" && toolReport.tokens_saved === 0) {
      return `${tool === "rtk" ? "RTK" : "Headroom"} reported zero savings. Zero counters do not prove inactivity.`;
    }
    const label = tool === "rtk" ? "RTK" : "Headroom";
    const messages = {
      not_installed: `${label} is not installed or is not available on PATH.`,
      timeout: `${label} did not respond before the collection timeout. Try Refresh.`,
      invalid_output: `${label} returned a report that could not be read. Try Refresh.`,
      error: `${label} report is unavailable. Try Refresh.`,
    };
    return messages[toolReport.state] || "";
  }

  function renderTool(tool, toolReport) {
    const definition = TOOLS[tool];
    const card = byId(definition.cardId);
    const state = byId(definition.stateId);
    card.dataset.state = toolReport.state;
    state.dataset.state = toolReport.state;
    state.textContent = STATE_LABELS[toolReport.state];
    ["version", "source", "basis"].forEach((field) => {
      card.querySelector(`[data-field="${field}"]`).textContent = toolReport[field] || "Not reported";
    });
    definition.counters.forEach((name) => {
      card.querySelector(`[data-counter="${name}"]`).textContent = formatCounter(
        toolReport[name],
        name === "savings_percent",
      );
    });
    const message = card.querySelector('[data-field="message"]');
    message.textContent = toolReport.message || fallbackMessage(tool, toolReport);
    message.hidden = !message.textContent;
  }

  function renderRegions() {
    root.dataset.active = String(active);
    root.setAttribute("aria-busy", String(loading));
    refreshButton.disabled = loading;
    refreshButton.textContent = loading ? "Refreshing…" : "Refresh";
    refreshButton.setAttribute("aria-busy", String(loading));
    const toolReports = report ? Object.values(report.optimizations) : [];
    const setupRequired = toolReports.length > 0 && toolReports.every(
      (toolReport) => toolReport.state === "not_installed",
    );
    byId("tokenOptimizationCards").hidden = !report || setupRequired;
    byId("tokenOptimizationSetup").hidden = loading || !setupRequired;

    const loadingRegion = byId("tokenOptimizationLoading");
    loadingRegion.hidden = !loading;
    loadingRegion.textContent = report
      ? "Refreshing token optimization reports… Last valid data remains visible."
      : "Loading token optimization reports…";

    const errorRegion = byId("tokenOptimizationError");
    errorRegion.hidden = !errorMessage;
    errorRegion.textContent = errorMessage;

    const hasAvailableReport = toolReports.some(
      (toolReport) => toolReport.state === "available",
    );
    byId("tokenOptimizationEmpty").hidden = loading || hasAvailableReport || setupRequired;
  }

  function renderExternal(payload) {
    const normalized = normalizeExternal(payload);
    report = normalized;
    errorMessage = "";
    Object.entries(normalized.optimizations).forEach(([tool, toolReport]) => {
      renderTool(tool, toolReport);
    });
    const generatedAt = byId("tokenOptimizationGeneratedAt");
    generatedAt.dateTime = normalized.generated_at;
    generatedAt.textContent = normalized.generated_at;
    renderRegions();
    renderTrends();
    return normalized;
  }

  function refresh() {
    if (flight) return flight;
    if (typeof requestApi !== "function") {
      errorMessage = "Token optimization is not ready. Reload the Admin page and try again.";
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
        const payload = await requestApi("/admin/api/token-optimization", {
          signal: controller.signal,
        });
        if (request !== latestRequest) return false;
        renderExternal(payload);
        return true;
      } catch (error) {
        if (request !== latestRequest) return false;
        const invalid = error instanceof Error && error.message === INVALID_REPORT;
        const detail = invalid
          ? "The server returned an invalid token optimization report."
          : error instanceof Error && error.message
            ? error.message
            : "The report request failed.";
        errorMessage = `Could not refresh token optimization reports. ${detail}${report ? " Last valid data is still shown." : ""}`;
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
    if (!active && usageFlight) {
      usageRequest += 1;
      usageController?.abort();
      usageController = null;
      usageFlight = null;
      usageLoading = false;
    }
    renderRegions();
    renderUsageRegions();
    if (active) {
      void refreshUsage();
      return refresh();
    }
    return Promise.resolve(false);
  }

  function normalizeUsage(payload) {
    if (!isRecord(payload) || payload.schema_version !== 1 || !Array.isArray(payload.rows)) invalidReport();
    if (typeof payload.generated_at !== "string" || !Number.isFinite(Date.parse(payload.generated_at))) invalidReport();
    return payload;
  }

  function usageQuery() {
    const query = new URLSearchParams();
    query.set("group_by", byId("usageGroupBy").value);
    ["From", "To"].forEach((suffix) => {
      const value = byId(`usage${suffix}`).value;
      if (value) query.set(suffix.toLowerCase(), `${value}Z`);
    });
    return query;
  }

  function cell(row, text, column = null) {
    const element = document.createElement("td");
    element.textContent = text;
    if (column) element.dataset.usageColumn = column;
    row.appendChild(element);
  }

  function usageColumnVisible(column) {
    const groupBy = usageReport?.group_by || byId("usageGroupBy").value;
    if (column === "day") return groupBy === "day";
    if (column === "provider") return groupBy === "provider" || groupBy === "model";
    if (column === "gateway" || column === "providerModel") return groupBy === "model";
    return true;
  }

  function renderUsageColumns() {
    const groupBy = usageReport?.group_by || byId("usageGroupBy").value;
    byId("usageTable").dataset.groupBy = groupBy;
    byId("usageTable").querySelectorAll("th[data-usage-column]").forEach((header) => {
      header.hidden = !usageColumnVisible(header.dataset.usageColumn);
    });
    byId("usageGroupingNote").textContent = USAGE_GROUPING_NOTES[groupBy] || "";
  }

  function formatUsageValue(value, suffix = "") {
    if (value === null || value === undefined) return "Not reported";
    if (typeof value === "number") return `${formatCounter(value)}${suffix}`;
    return String(value);
  }

  function renderUsageRows(rows) {
    const body = byId("usageRows");
    body.replaceChildren();
    rows.forEach((usageRow) => {
      const row = document.createElement("tr");
      [
        ["day", usageRow.day || "—"],
        ["provider", usageRow.provider_id || "Unknown"],
        ["gateway", usageRow.gateway_model || "—"],
        ["providerModel", usageRow.provider_model || "—"],
        [null, formatUsageValue(usageRow.request_count)],
        [null, formatUsageValue(usageRow.successful_count)],
        [null, formatUsageValue(usageRow.failed_count)],
        [null, formatUsageValue(usageRow.cancelled_count)],
        [null, formatUsageValue(usageRow.physical_attempt_count)],
        [null, formatUsageValue(usageRow.input_total_tokens)],
        [null, formatUsageValue(usageRow.output_tokens)],
        [null, formatUsageValue(usageRow.cache_read_tokens)],
        [null, formatUsageValue(usageRow.estimated_input_tokens)],
      ].forEach(([column, value]) => {
        if (usageColumnVisible(column)) cell(row, value, column);
      });
      body.appendChild(row);
    });
  }

  function renderContextSection(key, bodyId, summaryId) {
    const section = usageReport?.context?.[key] || { rows: [] };
    const body = byId(bodyId);
    body.replaceChildren();
    (section.rows || []).forEach((sample) => {
      const row = document.createElement("tr");
      const providerName = sample.provider_display_name || sample.provider_id;
      const modelName = sample.model_display_name || sample.provider_model || sample.gateway_model;
      const model = [providerName, modelName].filter(Boolean).join(" / ") || "Unknown model";
      const values = [
        model,
        formatUsageValue(sample.context_used_tokens),
        formatUsageValue(sample.context_window_tokens),
        sample.utilization_percent === null || sample.utilization_percent === undefined
          ? "Unknown"
          : formatUsageValue(sample.utilization_percent, "%"),
        key === "request_input"
          ? formatUsageValue(sample.sampled_at)
          : sample.stale ? "Stale" : "Current",
      ];
      values.forEach((value) => cell(row, value));
      body.appendChild(row);
    });
    const average = section.average_utilization_percent === null || section.average_utilization_percent === undefined
      ? "unknown" : `${section.average_utilization_percent}%`;
    const maximum = section.maximum_utilization_percent === null || section.maximum_utilization_percent === undefined
      ? "unknown" : `${section.maximum_utilization_percent}%`;
    byId(summaryId).textContent = `${section.available_samples || 0} available · ${section.unavailable_samples || 0} unknown · ${section.stale_samples || 0} stale · Average ${average} · Maximum ${maximum}. ${section.population || ""}`;
  }

  function svgElement(name, attributes = {}, text = null) {
    const element = document.createElementNS(SVG_NS, name);
    Object.entries(attributes).forEach(([key, value]) => element.setAttribute(key, String(value)));
    if (text !== null) element.textContent = text;
    return element;
  }

  function trendValue(row, valueKey) {
    const value = row[valueKey];
    return typeof value === "number" && Number.isFinite(value) && value >= 0 ? value : null;
  }

  function trendMaximum(value) {
    if (value <= 0) return 0;
    const magnitude = 10 ** Math.floor(Math.log10(value));
    const normalized = value / magnitude;
    const niceValue = normalized <= 1 ? 1 : normalized <= 2 ? 2 : normalized <= 5 ? 5 : 10;
    return niceValue * magnitude;
  }

  function formatAxisValue(value) {
    return value.toLocaleString("en-US", { notation: "compact", maximumFractionDigits: 1 });
  }

  function formatTrendDay(day) {
    return new Intl.DateTimeFormat("en-US", {
      day: "2-digit",
      month: "short",
      timeZone: "UTC",
    }).format(new Date(`${day}T00:00:00Z`));
  }

  function renderTrend(containerId, valuesId, rows, valueKey, className, emptyMessage) {
    const container = byId(containerId);
    const values = byId(valuesId);
    const total = byId(`${containerId}Total`);
    container.replaceChildren();
    values.replaceChildren();
    const validRows = (Array.isArray(rows) ? rows : []).filter((row) => {
      if (!isRecord(row)) return false;
      const day = row.day || row.date;
      return typeof day === "string" && Number.isFinite(Date.parse(`${day}T00:00:00Z`));
    });
    const reportedValues = validRows
      .map((row) => trendValue(row, valueKey))
      .filter((value) => value !== null);
    total.textContent = reportedValues.length
      ? formatCounter(reportedValues.reduce((sum, value) => sum + value, 0))
      : "Not reported";
    container.dataset.empty = String(!validRows.length);

    validRows.forEach((row) => {
      const item = document.createElement("li");
      item.textContent = `${row.day || row.date}: ${formatUsageValue(trendValue(row, valueKey))}`;
      values.appendChild(item);
    });
    if (!validRows.length) {
      const message = document.createElement("p");
      message.className = "trend-empty";
      message.textContent = emptyMessage;
      container.appendChild(message);
      const item = document.createElement("li");
      item.textContent = emptyMessage;
      values.appendChild(item);
      return;
    }

    const width = 720;
    const height = 250;
    const margin = { top: 18, right: 16, bottom: 46, left: 58 };
    const baseline = height - margin.bottom;
    const plotWidth = width - margin.left - margin.right;
    const plotHeight = baseline - margin.top;
    const maximum = trendMaximum(Math.max(0, ...reportedValues));
    const svg = svgElement("svg", {
      class: "trend-svg",
      viewBox: `0 0 ${width} ${height}`,
      width,
      height,
      "aria-hidden": "true",
      focusable: "false",
    });
    const gradientId = `${containerId}Gradient`;
    const gradient = svgElement("linearGradient", {
      id: gradientId,
      class: `${className}-gradient`,
      x1: "0%",
      y1: "0%",
      x2: "0%",
      y2: "100%",
    });
    gradient.appendChild(svgElement("stop", { class: "trend-gradient-start", offset: "0%" }));
    gradient.appendChild(svgElement("stop", { class: "trend-gradient-end", offset: "100%" }));
    svg.appendChild(svgElement("defs")).appendChild(gradient);

    const tickCount = maximum > 0 ? 4 : 0;
    for (let tick = 0; tick <= tickCount; tick += 1) {
      const tickValue = maximum > 0 ? (maximum * tick) / tickCount : 0;
      const y = maximum > 0 ? baseline - (tickValue / maximum) * plotHeight : baseline;
      svg.appendChild(svgElement("line", {
        class: tick === 0 ? "trend-grid-line trend-baseline" : "trend-grid-line",
        x1: margin.left,
        x2: width - margin.right,
        y1: y,
        y2: y,
      }));
      svg.appendChild(svgElement("text", {
        class: "trend-axis-label trend-y-label",
        x: margin.left - 10,
        y: y + 4,
        "text-anchor": "end",
      }, formatAxisValue(tickValue)));
    }

    const slotWidth = plotWidth / validRows.length;
    const barWidth = Math.min(52, Math.max(8, slotWidth * 0.58));
    const labelEvery = Math.ceil(validRows.length / 8);
    validRows.forEach((row, index) => {
      const day = row.day || row.date;
      const value = trendValue(row, valueKey);
      const center = margin.left + slotWidth * index + slotWidth / 2;
      const point = svgElement("g", { class: `trend-point ${className}` });
      point.appendChild(svgElement("title", {}, `${day}: ${formatUsageValue(value)} tokens`));
      if (value === null) {
        point.appendChild(svgElement("rect", {
          class: "trend-missing-marker",
          x: center - 1,
          y: baseline - 3,
          width: 2,
          height: 3,
          rx: 1,
        }));
      } else {
        const barHeight = maximum > 0 && value > 0
          ? Math.max(3, (value / maximum) * plotHeight)
          : 2;
        point.appendChild(svgElement("rect", {
          class: "trend-bar",
          "data-state": value === 0 ? "zero" : "reported",
          x: center - barWidth / 2,
          y: baseline - barHeight,
          width: barWidth,
          height: barHeight,
          rx: Math.min(6, barWidth / 3),
          fill: `url(#${gradientId})`,
        }));
      }
      svg.appendChild(point);
      if (index % labelEvery === 0 || index === validRows.length - 1) {
        svg.appendChild(svgElement("text", {
          class: "trend-axis-label trend-x-label",
          x: center,
          y: baseline + 27,
          "text-anchor": "middle",
        }, formatTrendDay(day)));
      }
    });
    container.appendChild(svg);
  }

  function renderTrends() {
    const isDayGroup = usageReport?.group_by === "day";
    const dayRows = isDayGroup ? usageReport.rows : [];
    renderTrend(
      "modelglotTrend",
      "modelglotTrendValues",
      dayRows,
      "output_tokens",
      "modelglot",
      isDayGroup ? "No daily samples for this filter." : "Select Day (UTC) to view daily ModelGlot usage.",
    );
    renderTrend(
      "rtkTrend",
      "rtkTrendValues",
      report?.optimizations.rtk.daily || [],
      "tokens_saved",
      "rtk",
      "No daily samples reported by RTK.",
    );
  }

  function renderUsageRegions() {
    byId("usageLoading").hidden = !usageLoading;
    byId("usageError").hidden = !usageError;
    byId("usageError").textContent = usageError;
    byId("usageEmpty").hidden = usageLoading || !usageReport || usageReport.rows.length > 0;
    byId("usageTable").hidden = !usageReport || usageReport.rows.length === 0;
    byId("usageRefresh").disabled = usageLoading;
    if (usageReport) {
      byId("usageCoverage").textContent = `${usageReport.storage === "sqlite" ? "SQLite durable usage" : "In-memory usage (resets on restart)"} · Coverage ${usageReport.coverage_start} to ${usageReport.coverage_end} · Retention ${usageReport.retention_days} days · Generated ${usageReport.generated_at}`;
      renderUsageRows(usageReport.rows);
      renderContextSection("request_input", "requestContextRows", "requestContextSummary");
      renderContextSection("code_session_current", "codeContextRows", "codeContextSummary");
    }
    byId("usageExport").href = `/admin/api/usage/export?${usageQuery().toString()}`;
    renderUsageColumns();
    renderTrends();
  }

  function renderUsage(payload) {
    usageReport = normalizeUsage(payload);
    usageError = "";
    renderUsageRegions();
    return usageReport;
  }

  function refreshUsage() {
    if (usageFlight) return usageFlight;
    if (typeof requestApi !== "function") return Promise.resolve(false);
    const request = ++usageRequest;
    const controller = new AbortController();
    usageController = controller;
    usageLoading = true;
    usageError = "";
    renderUsageRegions();
    usageFlight = (async () => {
      try {
        const payload = await requestApi(`/admin/api/usage?${usageQuery().toString()}`, { signal: controller.signal });
        if (request !== usageRequest) return false;
        renderUsage(payload);
        return true;
      } catch (error) {
        if (request !== usageRequest) return false;
        usageError = `Could not load ModelGlot provider usage.${usageReport ? " Last valid usage remains visible." : ""}`;
        renderUsageRegions();
        return false;
      } finally {
        if (request === usageRequest) {
          usageLoading = false;
          usageFlight = null;
          usageController = null;
          renderUsageRegions();
        }
      }
    })();
    return usageFlight;
  }

  refreshButton.addEventListener("click", () => {
    void refresh();
    void refreshUsage();
  });
  byId("usageFilters").addEventListener("submit", (event) => {
    event.preventDefault();
    void refreshUsage();
  });

  window.modelglotTokenOptimization = { refresh, refreshUsage, setActive, renderExternal, renderUsage };
})();
