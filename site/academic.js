(() => {
  const panel = document.querySelector("#academic");
  const field = id => panel.querySelector("#academic-" + id);
  const caseSelect = field("case");
  const tierSelect = field("tier");
  const fileInput = field("import");
  const download = field("download");
  const output = field("report");
  const approvedLinks = new Set();
  const tiers = ["compact", "standard", "audit"];
  let cases = [];
  let importedPlan;
  let currentTask;
  let pendingImport = 0;

  const object = value => value && typeof value === "object" && !Array.isArray(value);
  const list = value => Array.isArray(value) ? value : [];
  const text = value => typeof value === "string" || typeof value === "number" || typeof value === "boolean"
    ? String(value) : "";
  const words = value => text(value).replaceAll("_", " ");
  const items = values => list(values).map(text).filter(Boolean).join(", ");

  function add(parent, tag, value) {
    const node = document.createElement(tag);
    if (value !== undefined) node.textContent = value;
    parent.append(node);
    return node;
  }

  function note(parent, value) {
    if (value) add(parent, "small", value);
  }

  function publicUrl(value) {
    try {
      const url = new URL(text(value));
      return url.protocol === "https:" && !url.username && !url.password ? url.href : "";
    } catch {
      return "";
    }
  }

  function sourceLink(parent, value, label) {
    const url = publicUrl(value);
    if (approvedLinks.has(url)) {
      const link = add(parent, "a", label);
      link.href = url;
      link.rel = "noreferrer";
    }
    else add(parent, "strong", label);
  }

  function describe(value) {
    if (value === null || value === undefined) return "Automatic";
    if (Array.isArray(value) && value.every(item => !object(item) && !Array.isArray(item))) return items(value) || "Empty list";
    return object(value) || Array.isArray(value) ? JSON.stringify(value) : text(value);
  }

  function showList(id, records, empty, renderItem) {
    const container = field(id);
    container.replaceChildren();
    if (records.length === 0) add(container, "li", empty);
    for (const record of records) renderItem(add(container, "li"), record);
  }

  function validPlan(plan) {
    return object(plan) && plan.schema_version === 1 && object(plan.task)
      && plan.task.schema_version === 1 && /^[a-z][a-z0-9._-]{0,79}$/.test(text(plan.task.id))
      && typeof plan.task.request === "string" && plan.task.request.trim().length > 0
      && object(plan.task_type) && object(plan.approach) && tiers.includes(plan.tier)
      && object(plan.settings) && Object.values(plan.settings).every(object)
      && [plan.standards, plan.path, plan.capabilities, plan.evidence?.receipts, plan.evidence?.claims]
        .every(value => Array.isArray(value) && value.every(object))
      && object(plan.completion) && typeof plan.completion.status === "string";
  }

  function render(plan, imported = false) {
    field("title").textContent = text(plan.task_type.label) || "Task type needs clarification";
    field("request").textContent = plan.task.request;
    const overview = field("summary");
    overview.replaceChildren();
    const fields = [
      ["Approach", words(plan.approach.id) || "Needs decision"],
      ["Tier", words(plan.tier)],
      ["Reported completion", words(plan.completion.status)],
      ["Pending stages", list(plan.completion.pending_stages).map(words).filter(Boolean).join(", ") || "None listed"],
      ["Deliverables", items(plan.deliverables)],
      ["Scientific review", words(plan.completion.scientific_review)]
    ];
    for (const [label, value] of fields) {
      if (value) {
        add(overview, "dt", label);
        add(overview, "dd", value);
      }
    }

    const decisions = field("decisions");
    decisions.replaceChildren();
    const unresolved = list(plan.completion.decisions_needed);
    if (unresolved.length) {
      add(decisions, "h4", "Open decisions");
      const details = add(decisions, "ul");
      for (const question of unresolved) add(details, "li", text(question));
    }

    showList("path", plan.path, "No stages listed.", (row, step) => {
      add(row, "strong", words(step.id));
      note(row, "Status · " + (words(step.status) || "unspecified"));
      note(row, text(step.action));
      if (step.selected_capability) note(row, "Selected capability · " + text(step.selected_capability));
      if (!step.selected_capability && list(step.candidate_capabilities).length) {
        note(row, "Candidate capabilities · " + items(step.candidate_capabilities));
      }
      if (list(step.evidence_ids).length) note(row, "Evidence · " + items(step.evidence_ids));
      if (list(step.attempt_ids).length) note(row, "Recorded attempts · " + items(step.attempt_ids));
      if (step.fallback) note(row, "Fallback · " + text(step.fallback));
    });

    showList("standards", plan.standards, "No source identified for this scope.", (row, source) => {
      sourceLink(row, source.url, text(source.title) || text(source.id) || "Source");
      note(row, [words(source.kind), words(source.applicability)].filter(Boolean).join(" · "));
      note(row, text(source.locator));
    });

    showList("settings", Object.entries(plan.settings), "No settings supplied.", (row, [key, setting]) => {
      add(row, "strong", words(key));
      note(row, "Value · " + describe(setting.value));
      if (setting.basis) note(row, "Basis · " + words(setting.basis));
      note(row, text(setting.meaning));
      if (setting.adjustment) note(row, "Adjustment · " + text(setting.adjustment));
      const sources = list(setting.sources).map(source => object(source) ? text(source.id) : text(source)).filter(Boolean);
      if (sources.length) note(row, "Source records · " + sources.join(", "));
      for (const limitation of list(setting.limitations)) note(row, text(limitation));
    });

    showList("tools", plan.capabilities, "No capabilities listed.", (row, tool) => {
      add(row, "strong", text(tool.id) || "Capability");
      note(row, words(tool.availability));
      note(row, text(tool.entry));
    });

    const { receipts, claims } = plan.evidence;
    field("proof").textContent = imported
      ? "Evidence status is reported by the imported file. The browser displays the plan without rechecking artifacts."
      : "Evidence status comes from the published RDE plans. Scientific claims require review.";
    field("receipt-count").textContent = "Run receipts (" + receipts.length + ")";
    field("claim-count").textContent = "Scientific claims (" + claims.length + ")";
    showList("receipts", receipts, "No receipts recorded.", (row, receipt) => {
      add(row, "strong", text(receipt.id) || "Receipt");
      note(row, [words(receipt.stage), words(receipt.kind), words(receipt.status)].filter(Boolean).join(" · "));
      note(row, text(receipt.summary));
      if (receipt.software?.name) {
        note(row, "Software · " + [text(receipt.software.name), text(receipt.software.version)].filter(Boolean).join(" "));
      }
      if (/^[a-f0-9]{64}$/.test(text(receipt.artifact?.sha256))) note(row, "SHA-256 · " + receipt.artifact.sha256);
      if (list(receipt.outputs).length) note(row, "Outputs · " + items(receipt.outputs));
      if (receipt.source?.locator) sourceLink(row, receipt.source.url, text(receipt.source.locator));
    });
    showList("claims", claims, "No claims recorded.", (row, claim) => {
      add(row, "strong", text(claim.id) || "Claim");
      note(row, [words(claim.kind), words(claim.review)].filter(Boolean).join(" · "));
      note(row, text(claim.statement));
      if (list(claim.evidence).length) note(row, "Evidence · " + items(claim.evidence));
    });

    currentTask = plan.task;
    output.hidden = false;
    download.disabled = false;
  }

  function update() {
    const isImported = caseSelect.value === "imported" && importedPlan;
    const plan = isImported ? importedPlan : cases[caseSelect.value]?.reports[tierSelect.value];
    tierSelect.disabled = Boolean(isImported) || !plan;
    if (!plan) {
      output.hidden = true;
      download.disabled = true;
      currentTask = undefined;
      field("status").textContent = "Choose a published case or open a plan.";
      return;
    }
    if (isImported) tierSelect.value = plan.tier;
    render(plan, Boolean(isImported));
    field("status").textContent = isImported ? "Imported plan · reported by the selected file." : "Published plan · " + cases[caseSelect.value].label;
  }

  caseSelect.addEventListener("change", update);
  tierSelect.addEventListener("change", update);
  download.addEventListener("click", () => {
    if (!currentTask) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(currentTask, null, 2) + "\n"], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "rde-academic-task.json";
    link.hidden = true;
    panel.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  fileInput.addEventListener("change", async () => {
    const [file] = fileInput.files;
    if (!file) return;
    const request = ++pendingImport;
    fileInput.value = "";
    try {
      if (file.size > 256 * 1024) throw Error("Plan exceeds 256 KB.");
      const plan = JSON.parse(await file.text());
      if (request !== pendingImport) return;
      if (!validPlan(plan)) throw Error("Choose an RDE academic plan JSON file.");
      // An input may satisfy the envelope yet contain values too deeply nested to serialize.
      JSON.stringify(plan);
      if (!importedPlan) add(caseSelect, "option", "Imported plan").value = "imported";
      importedPlan = plan;
      caseSelect.value = "imported";
      caseSelect.disabled = false;
      update();
    } catch (error) {
      if (request === pendingImport) field("status").textContent = error instanceof SyntaxError ? "This file is not readable JSON." : error.message;
    }
  });

  async function load() {
    const response = await fetch("assets/academic-panel.json");
    if (!response.ok) throw Error("Published plans could not be loaded. You can still open a plan.");
    const data = await response.json();
    if (!Array.isArray(data.cases) || !data.cases.length || !data.cases.every(example => object(example)
        && typeof example.label === "string" && object(example.reports)
        && tiers.every(tier => validPlan(example.reports[tier]) && example.reports[tier].tier === tier))) {
      throw Error("Published plan data is unavailable. You can still open a plan.");
    }
    cases = data.cases;
    cases.forEach((example, index) => {
      add(caseSelect, "option", example.label).value = String(index);
      for (const tier of tiers) {
        const plan = example.reports[tier];
        for (const row of plan.standards) {
          const url = publicUrl(row.url);
          if (url) approvedLinks.add(url);
        }
        for (const row of plan.evidence.receipts) {
          const url = publicUrl(row.source?.url);
          if (url) approvedLinks.add(url);
        }
      }
    });
    caseSelect.disabled = false;
    if (!importedPlan) caseSelect.value = "0";
    update();
  }

  load().catch(error => {
    if (!importedPlan) field("status").textContent = error.message;
  });
})();
