"use strict";

const el = id => document.getElementById(id);
const zh = document.documentElement.lang.startsWith("zh");
const archive = new URL(".", document.currentScript.src);
const planTranslations = {
  uniform: "每四小时",
  "fixed-clusters": "固定时刻集中",
  "solar-clusters": "太阳时刻集中",
  "solar-spread": "太阳锚点加补空档",
};
const plans = {
  uniform: "Uniform every four hours", "fixed-clusters": "Fixed dawn and afternoon clusters",
  "solar-clusters": "Solar-timed clusters", "solar-spread": "Solar anchors plus gap filling",
};
const stations = {CO_Boulder_14_W:"Boulder, CO", FL_Everglades_City_5_NE:"Everglades City, FL", ND_Medora_7_E:"Medora, ND", WA_Quinault_4_NE:"Quinault, WA"};
const time = h => String(h).padStart(2, "0") + ":30";
const degrees = value => value.toFixed(1) + " °C";
const range = values => Math.max(...values) - Math.min(...values);

const alternate = el("language");
function keepAnchor() {
  const destination = new URL(alternate.href);
  destination.hash = location.hash;
  alternate.href = destination;
}
keepAnchor();
window.addEventListener("hashchange", keepAnchor);
const legacyChinese = !zh && new URLSearchParams(location.search).get("lang") === "zh";
if (legacyChinese) location.replace(alternate.href);

function plot(day, samples) {
  const lo = 5 * Math.floor(Math.min(...day.values) / 5);
  const hi = Math.max(lo + 5, 5 * Math.ceil(Math.max(...day.values) / 5));
  const x = h => 46 + h * (714 / 23);
  const y = v => 210 - (v - lo) * 180 / (hi - lo);
  const grid = [];
  for (let v = lo; v <= hi; v += hi - lo > 25 ? 10 : 5) {
    grid.push('<text x="7" y="' + (y(v) + 4) + '">' + v + '</text><path stroke="#dce5df" d="M46 ' + y(v) + 'H760"/>');
  }
  const points = day.values.map((v, h) => x(h) + "," + y(v)).join(" ");
  const marks = samples.map(h => '<circle cx="' + x(h) + '" cy="' + y(day.values[h]) + '" r="6.5" fill="#c65821" stroke="white" stroke-width="1.5"><title>' + time(h) + ' · ' + degrees(day.values[h]) + '</title></circle>');
  const labels = [0, 4, 8, 12, 16, 20, 23].map(h => '<text x="' + x(h) + '" y="234" text-anchor="middle">' + time(h) + '</text>');
  return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 780 262" role="img" aria-labelledby="chart-title chart-desc">' +
    '<title id="chart-title">' + stations[day.station] + ' · ' + day.date + '</title><desc id="chart-desc">' + (zh ? "选中时段：" : "Selected hours: ") + samples.map(time).join(", ") + '</desc>' +
    '<g font-family="system-ui,sans-serif" font-size="15" fill="#415d58">' + grid.join("") + labels.join("") +
    '<text x="7" y="16">°C</text><text x="404" y="255" text-anchor="middle">' + (zh ? "当地标准时 · 小时中点" : "Local standard time · hourly midpoint") + '</text></g>' +
    '<polyline fill="none" stroke="#136961" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" points="' + points + '"/>' + marks.join("") + '</svg>';
}

async function start() {
  const response = await fetch(new URL("example-days.json", archive));
  if (!response.ok) throw new Error("Data could not be loaded");
  const days = await response.json();
  for (const [index, day] of days.entries()) el("day").add(new Option(stations[day.station] + " · " + day.date, index));
  for (const [name, label] of Object.entries(plans)) el("plan").add(new Option(zh ? planTranslations[name] : label, name));
  el("plan").add(new Option(zh ? "自选时段" : "Choose your hours", "custom"));
  el("day").value = days.findIndex(day => day.station === "ND_Medora_7_E" && day.off_window);
  el("plan").value = "solar-clusters";
  el("day").disabled = el("plan").disabled = false;
  let picked = [];
  let downloads = [];
  const buttons = Array.from({length:24}, (_, h) => {
    const button = document.createElement("button");
    button.textContent = time(h);
    button.addEventListener("click", () => {
      picked = picked.includes(h) ? picked.filter(i => i !== h) : [...picked, h].sort((a, b) => a - b);
      render();
    });
    el("hours").append(button);
    return button;
  });

  function render() {
    const day = days[Number(el("day").value)];
    const plan = el("plan").value;
    const custom = plan === "custom";
    const samples = custom ? picked : day.hours[plan];
    el("custom").hidden = !custom;
    for (const [h, button] of buttons.entries()) {
      button.setAttribute("aria-pressed", picked.includes(h));
      button.disabled = !picked.includes(h) && picked.length >= 6;
    }
    const full = range(day.values);
    const captured = samples.length ? range(samples.map(h => day.values[h])) : null;
    el("full").textContent = degrees(full);
    el("captured").textContent = captured === null ? "—" : degrees(captured);
    el("missed").textContent = captured === null ? "—" : degrees(full - captured);
    const svg = plot(day, samples);
    el("chart").innerHTML = svg;
    const rows = day.values.map((v, h) => [day.station, day.date, time(h), v, Number(samples.includes(h))].join(","));
    for (const url of downloads) URL.revokeObjectURL(url);
    const csv = ["station,date,local_standard_midpoint,temperature_c,selected", ...rows].join("\n") + "\n";
    downloads = [URL.createObjectURL(new Blob([svg], {type:"image/svg+xml"})), URL.createObjectURL(new Blob([csv], {type:"text/csv"}))];
    [el("svg").href, el("csv").href] = downloads;
  }
  el("day").addEventListener("change", render);
  el("plan").addEventListener("change", () => {
    if (el("plan").value === "custom") picked = [...days[Number(el("day").value)].hours.uniform];
    render();
  });
  render();
}

if (!legacyChinese) start().catch(() => { el("chart").textContent = zh ? "数据未加载。可通过方法链接查看复算材料。" : "Data could not be loaded. The replay files are available in Methods and replay."; });
