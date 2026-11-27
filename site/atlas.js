const atlas = document.querySelector("#atlas");
const field = (id) => atlas.querySelector("#atlas-" + id);
const number = new Intl.NumberFormat("en", { maximumSignificantDigits: 5 });
const title = (value) => value.replaceAll("-", " ").replaceAll("_", " ");
function option(name, value) {
  const item = document.createElement("option");
  item.textContent = name;
  item.value = value;
  return item;
}
function fill(select, entries) {
  const value = select.value;
  select.replaceChildren(...entries.map(([key, label]) => option(label, key)));
  if (entries.some(([key]) => key === value)) select.value = value;
  select.disabled = entries.length === 0;
}
function renderReference(data) {
  const domain = field("domain");
  const format = field("format");
  const metric = field("metric");
  fill(format, Object.keys(data.groups[domain.value] || {}).map((key) => [key, key.toUpperCase()]));
  const series = data.groups[domain.value]?.[format.value] || {};
  fill(metric, Object.keys(series).map((key) => [key, title(key)]));
  const observation = series[metric.value];
  field("quantiles").replaceChildren();
  field("evidence").replaceChildren();
  field("feature").textContent = metric.value ? title(metric.value) : "Reference distribution";
  if (!observation) {
    field("sample").textContent = "No measured distribution in this sample.";
    return;
  }
  const { n, heldout, unknown, kind, unit, quantiles, examples } = observation;
  field("sample").textContent = n + " reference and " + heldout + " holdout observations. "
    + unknown + " unavailable. " + kind + (n < 30 ? " · small sample." : " · descriptive.");
  for (const [label, value] of Object.entries(quantiles)) {
    const bin = document.createElement("div");
    const name = document.createElement("span");
    const amount = document.createElement("strong");
    name.textContent = label.toUpperCase();
    amount.textContent = number.format(value);
    bin.append(name, amount);
    field("quantiles").append(bin);
  }
  field("evidence").append(document.createTextNode("Unit: " + unit + ". Representative papers"));
  const list = document.createElement("ul");
  for (const paper of examples) {
    const item = document.createElement("li");
    const url = new URL(paper.url, window.location.href);
    if (url.protocol !== "https:" || paper.url === "UNKNOWN") continue;
    const link = document.createElement("a");
    link.href = url.href;
    link.textContent = paper.title + " (" + number.format(paper.value) + ")";
    item.append(link);
    list.append(item);
  }
  field("evidence").append(list);
}
function connectControls(data) {
  const form = field("config");
  function update() {
    const values = new FormData(form);
    const width = form.elements.width_mm;
    width.max = values.get("columns") === "2" ? "80.5" : "172";
    width.setCustomValidity(width.valueAsNumber > Number(width.max) ? "Plot width must fit the selected column." : "");
    const override = data.parameters.numerical_precision.by_method[values.get("method")]?.[values.get("preset")];
    if (override) {
      field("mapping").textContent = Object.entries(override).map(([key, value]) => title(key) + " = " + value).join(", ")
        + ". Budget " + values.get("budget") + "% applies to the number of candidate configurations.";
    }
  }
  form.addEventListener("input", update);
  form.addEventListener("change", update);
  update();
  for (const [key, item] of Object.entries(data.parameters)) {
    const label = document.createElement("dt");
    const meaning = document.createElement("dd");
    label.textContent = title(key) + " · " + title(item.status.toLowerCase());
    meaning.textContent = item.meaning;
    field("parameters").append(label, meaning);
  }
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const values = new FormData(form);
    const method = values.get("method");
    const controls = { numerical_precision: values.get("preset"), configuration_budget_percent: Number(values.get("budget")) };
    for (const key of ["columns", "text_pt", "digits", "width_mm", "height_mm", "line_pt"]) controls[key] = Number(values.get(key));
    const config = { schema_version: 1, id: "atlas-study", question: values.get("question"),
      goal: values.get("goal"), mode: values.get("mode"), method, controls };
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([JSON.stringify(config, null, 2) + "\n"], { type: "application/json" }));
    link.download = "rde-decision.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  });
}
async function loadAtlas() {
  const response = await fetch("assets/atlas-summary.json");
  if (!response.ok) throw Error("Could not load corpus reference");
  const data = await response.json();
  field("papers").textContent = number.format(data.coverage.full_text_parsed);
  field("domains").textContent = number.format(Object.keys(data.disciplines).length);
  field("holdout").textContent = number.format(data.coverage.holdout_papers);
  field("formulas").textContent = number.format(data.coverage.editable_formula_elements);
  fill(field("domain"), Object.keys(data.groups).map((key) => [key, title(key)]));
  for (const key of ["domain", "format", "metric"]) field(key).addEventListener("change", () => renderReference(data));
  renderReference(data);
  connectControls(data);
  for (const study of data.studies || []) {
    const card = document.createElement("article");
    const heading = document.createElement("h4");
    const content = document.createElement("p");
    heading.textContent = study.title;
    content.textContent = study.summary;
    card.append(heading);
    if (study.figure) {
      const plot = document.createElement("img");
      plot.src = study.figure;
      plot.alt = study.title + ". " + study.summary;
      plot.loading = "lazy";
      card.append(plot);
    }
    card.append(content);
    const link = document.createElement("a");
    link.href = study.url;
    link.textContent = "Open study evidence ↗";
    card.append(link);
    field("studies").append(card);
  }
}
loadAtlas().catch(() => { field("sample").textContent = "The corpus reference could not be loaded. See the release data."; });
