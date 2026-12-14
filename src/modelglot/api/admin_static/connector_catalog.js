(() => {
  "use strict";

  const CATALOG_ELEMENT_ID = "modelglotConnectorCatalog";
  const DESCRIPTION_ATTRIBUTE = "data-connector-catalog-description";
  const LIST_ATTRIBUTE = "data-connector-catalog-list";
  const MAX_DESCRIPTION_LENGTH = 512;

  function isRecord(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  function boundedString(value, maximum) {
    if (typeof value !== "string" || !value.trim() || value.length > maximum) {
      return null;
    }
    return value;
  }

  function parseCatalog() {
    const element = document.getElementById(CATALOG_ELEMENT_ID);
    if (!element) return new Map();
    let parsed = null;
    try {
      parsed = JSON.parse(element.textContent || "");
    } catch (error) {
      return new Map();
    }
    if (!isRecord(parsed) || !Array.isArray(parsed.connectors)) return new Map();
    const entries = new Map();
    for (const value of parsed.connectors) {
      if (!isRecord(value)) return new Map();
      const id = boundedString(value.id, 64);
      const name = boundedString(value.name, 128);
      const description = boundedString(value.description, MAX_DESCRIPTION_LENGTH);
      if (!id || !name || !description || entries.has(id)) return new Map();
      entries.set(id, {
        id,
        name,
        description,
        kind: boundedString(value.kind, 64),
        icon: value.icon === null ? null : boundedString(value.icon, 64),
      });
    }
    return entries;
  }

  const entries = parseCatalog();

  function entry(id) {
    const value = entries.get(id);
    if (!value) throw new Error(`Unknown connector catalog entry: ${id}`);
    return value;
  }

  function renderDescription(element, id) {
    element.textContent = entry(id).description;
  }

  function renderList(element, ids) {
    element.replaceChildren();
    String(ids || "")
      .split(",")
      .map((value) => value.trim())
      .filter(Boolean)
      .forEach((id) => {
        const value = entry(id);
        const paragraph = document.createElement("p");
        const label = document.createElement("strong");
        label.textContent = `${value.name}:`;
        paragraph.append(label, ` ${value.description}`);
        element.appendChild(paragraph);
      });
  }

  function renderDeclarative() {
    document.querySelectorAll(`[${DESCRIPTION_ATTRIBUTE}]`).forEach((element) => {
      const id = element.getAttribute(DESCRIPTION_ATTRIBUTE);
      if (!id || !entries.has(id)) return;
      renderDescription(element, id);
    });
    document.querySelectorAll(`[${LIST_ATTRIBUTE}]`).forEach((element) => {
      const ids = element.getAttribute(LIST_ATTRIBUTE);
      if (!ids) return;
      const missing = ids
        .split(",")
        .map((value) => value.trim())
        .filter((value) => value && !entries.has(value));
      if (missing.length) return;
      renderList(element, ids);
    });
  }

  window.modelglotConnectorCatalog = {
    entries,
    entry,
    renderDescription,
    renderList,
    renderDeclarative,
  };

  renderDeclarative();
})();
