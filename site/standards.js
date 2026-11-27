const standards = document.querySelector("#standards");
const form = standards.querySelector("form");
const detail = standards.querySelector("#standard-detail");
const status = standards.querySelector("#standard-status");
const numberFormat = new Intl.NumberFormat("en", { maximumSignificantDigits: 4 });
const source = "https://www.itl.nist.gov/div898/strd/lls/data/LINKS/DATA/Longley.dat";
const sourceHash = "fc4b0c824f8f0b834eb8e7d1c4c7e0b3cebdd7987bcb085e8f5e1007582480ea";

function add(parent, tag, value) {
  const element = document.createElement(tag);
  element.textContent = value;
  parent.append(element);
  return element;
}

function showParameter(entry, catalog) {
  detail.replaceChildren();
  add(detail, "h3", entry.name.en);
  add(detail, "p", entry.description || entry.observation);
  const fields = [["Evidence status", entry.status.replaceAll("_", " ").toLowerCase()], ["Unit", entry.unit],
    ["Scope", entry.scope.join(", ")], ["Default", entry.default ?? "Study-specific"],
    ["Range", entry.range?.map(value => value ?? "unbounded").join(", ") || "Study-specific"],
    ["Execution", entry.mapping || "Reference only"], ["Readback", Array.isArray(entry.readback) ? entry.readback.join(", ") : entry.readback]];
  const list = add(detail, "dl", "");
  for (const [name, value] of fields) {
    add(list, "dt", name);
    add(list, "dd", value);
  }
  for (const limit of entry.limitations) add(detail, "p", limit);
  const sources = add(detail, "ul", "");
  for (const item of entry.sources) {
    const url = new URL(item.url);
    if (url.protocol !== "https:") continue;
    add(add(sources, "li", ""), "a", item.locator).href = url.href;
  }
  for (const observation of catalog.observations.filter(item => item.parameter === entry.id)) {
    add(detail, "p", numberFormat.format(observation.value) + " " + observation.unit + ". " + observation.context + ".");
  }
}

function design() {
  const picked = form.elements;
  return {
    schema_version: 1, id: "longley-benchmark",
    goal: "Compare original-unit coefficients and residual SSE with certified statistics.",
    question: "How do solver and arithmetic choices affect a certified least-squares benchmark?",
    mode: "human", method: "nist-longley-linear",
    inputs: {data: {path: "Longley.dat", type: "nist-strd-longley-data", sha256: sourceHash}},
    standards: {"statistics.linear-solver": picked.solver.value, "statistics.arithmetic": picked.arithmetic.value,
      "statistics.scaling": picked.scaling.checked, "validation.coefficient-gate": 1e-6},
    publication: {profile: picked.profile.value, writing_variant: picked.variant.value},
  };
}

function showRun(record) {
  const target = standards.querySelector("#standard-run");
  if (!record) { target.textContent = "Measured run unavailable."; return; }
  if (record.runtime !== "passed") {
    target.textContent = "Native solve failed. Recovered workflow uses scaled double-precision SVD.";
    return;
  }
  const criterion = record.certified_match ? "Gate passed" : "Gate missed";
  target.textContent = criterion + " · rank " + record.rank + " · max coefficient error "
    + numberFormat.format(record.max_coefficient_relative_error) + " · κ₂ "
    + numberFormat.format(record.design_condition) + ".";
}

function loadConfig(document) {
  const c = document.standards;
  const f = form.elements;
  const values = [c?.["statistics.linear-solver"], c?.["statistics.arithmetic"], document.publication?.profile,
    document.publication?.writing_variant];
  if (document.schema_version !== 1 || document.method !== "nist-longley-linear" ||
    ![f.solver, f.arithmetic, f.profile, f.variant].every((select, i) =>
      Array.from(select.options).some(option => option.value === values[i])) ||
    typeof c["statistics.scaling"] !== "boolean") throw Error("Choose a saved Longley configuration.");
  if (document.inputs?.data?.path !== "Longley.dat" ||
    document.inputs.data.type !== "nist-strd-longley-data" || document.inputs.data.sha256 !== sourceHash ||
    c["validation.coefficient-gate"] !== 1e-6 ||
    Object.keys(c).length !== 4 || document.mode !== "human" || document.fixed || document.design) {
    throw Error("The browser supports the frozen Longley input and its four study controls.");
  }
  [f.solver.value, f.arithmetic.value, f.profile.value, f.variant.value] = values;
  f.scaling.checked = c["statistics.scaling"];
}

function snapshot() {
  return JSON.stringify(design(), null, 2) + "\n";
}

async function loadStandards() {
  const response = await fetch("assets/standards-v1.json");
  if (!response.ok) throw Error("Standards data could not be loaded.");
  const data = await response.json();
  const select = standards.querySelector("#standard-parameter");
  for (const [id, entry] of Object.entries(data.catalog.parameters)) {
    add(select, "option", entry.name.en).value = id;
  }
  select.value = "statistics.arithmetic";
  select.addEventListener("change", () => showParameter(data.catalog.parameters[select.value], data.catalog));
  showParameter(data.catalog.parameters[select.value], data.catalog);
  for (const entry of data.profiles) add(form.elements.profile, "option", entry.label).value = entry.id;
  const expansion = document.querySelector("#atlas-expansion");
  if (data.atlas) {
    expansion.textContent = data.atlas.layers.statistical.toLocaleString("en") + " public text profiles · "
      + data.atlas.layers.layout.toLocaleString("en") + " PDF layouts · " + data.atlas.layers.deep + " source-checked deep references.";
    const breakdown = document.querySelector("#atlas-source-breakdown");
    for (const [provider, count] of Object.entries(data.atlas.source)) {
      add(breakdown, "li", provider.toUpperCase() + " " + count.toLocaleString("en"));
    }
  }
  form.elements.profile.value = "research-report";

  function update() {
    const c = design();
    const s = c.standards;
    showRun(data.configurations.find(row => row.solver === s["statistics.linear-solver"] &&
      row.arithmetic === s["statistics.arithmetic"] && row.scaling === s["statistics.scaling"]));
    const selected = data.profiles.find(profile => profile.id === c.publication.profile);
    const profileDetail = standards.querySelector("#standard-profile-detail");
    profileDetail.replaceChildren();
    profileDetail.append(selected.layout.paper.toUpperCase() + " · " + selected.layout.columns + " column(s) · " +
      selected.status.replaceAll("-", " ") + ". ");
    if (selected.source_url?.startsWith("https://")) add(profileDetail, "a", "Source ↗").href = selected.source_url;
    const previous = localStorage.getItem("rde-longley-v1");
    const comparison = standards.querySelector("#standard-comparison");
    if (!previous) { comparison.textContent = ""; return; }
    const baseline = JSON.parse(previous);
    const changes = Object.entries(s).filter(([key, value]) => baseline.standards[key] !== value)
      .map(([key, value]) => data.catalog.parameters[key].name.en + " → " + value);
    for (const [key, value] of Object.entries(c.publication)) {
      if (baseline.publication[key] !== value) changes.push(key.replaceAll("_", " ") + " → " + value);
    }
    comparison.textContent = changes.length ? "Changed since saved: " + changes.join(" · ") + "." : "Matches saved configuration.";
  }

  form.addEventListener("input", update);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const url = URL.createObjectURL(new Blob([snapshot()], {type: "application/json"}));
    const link = document.createElement("a");
    link.href = url;
    link.download = "rde-longley.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
  standards.querySelector("#standard-save").addEventListener("click", () => {
    localStorage.setItem("rde-longley-v1", snapshot());
    status.textContent = "Configuration saved in this browser.";
    update();
  });
  standards.querySelector("#standard-copy").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(snapshot()); status.textContent = "Configuration copied."; }
    catch { status.textContent = "Clipboard unavailable. Download the configuration instead."; }
  });
  standards.querySelector("#standard-import").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    try {
      if (file.size > 32000) throw Error("Configuration exceeds 32 KB.");
      loadConfig(JSON.parse(await file.text()));
      status.textContent = "Configuration loaded.";
      update();
    } catch (error) { status.textContent = error.message; }
    event.target.value = "";
  });
  standards.querySelector("#standard-source-data").href = source;
  form.querySelector("fieldset").disabled = false;
  update();
}

loadStandards().catch(error => { status.textContent = error.message; });
