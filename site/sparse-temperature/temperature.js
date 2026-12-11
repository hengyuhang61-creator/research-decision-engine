"use strict";

const el = id => document.getElementById(id);
const zh = new URLSearchParams(location.search).get("lang") === "zh";
const words = {
  title: "一天只测六个小时", intro: "只保留六个小时的温度记录，会少算多少日温差？用 NOAA 的真实观测，在同一天比较不同方案。",
  day: "示例日期", plan: "取样方案", legend: "● 选中的小时均温", full: "完整温差", captured: "测得温差", missed: "少算温差",
  instructions: "选六个时段。先取消一个时段，再添加另一个。", svg: "可编辑 SVG", csv: "当日 CSV",
  result: "看完 1,420 天，结论如何？", finding: "均匀方案平均少算 1.09°C，太阳时刻集中方案少算 1.79°C。集中方案在三个站赢的日子比输的多，但输时误差更大，导致四站平均误差都更高。",
  caption: "2025 年 NOAA 四个留出站点平均少算的温差（°C）。", station: "站点", uniform: "每四小时",
  "fixed-clusters": "固定时刻集中", "solar-clusters": "太阳时刻集中", "solar-spread": "太阳锚点＋补空档",
  scope: "完整温差用当地标准时一天内 24 个小时均温计算。示例日期有意呈现正反结果，表格包含全部符合完整性要求的日子。",
  adaptiveJump: "后续研究：自适应取样",
  adaptiveTitle: "上午的读数能改善下午的取样决策吗？",
  adaptiveResult: "在六个新站的 2,005 个完整日，把 15:00–16:00 的观测窗提前一小时，平均少算的日温差从 1.002°C 降至 0.919°C。根据上午温度变化制定的策略每天都提前同一个时段，结果与固定提前完全一致。",
  adaptiveCaption: "2023 年留出站点平均少算的日温差（°C）。汇总时各站等权。",
  adaptiveDates: "完整日数", adaptiveFixed: "固定提前", adaptiveLive: "上午读数决策", adaptiveAverage: "各站等权",
  adaptiveScope: "全部方案用 2022 年数据拟合。自适应方案只根据 07:00 和 11:00 开始、且已观测完毕的两个小时均温作决策。Bodega 的 295 个完整日低于预设的 300 日门槛。Goodridge 的第 90 百分位误差从 2.5°C 升至 2.6°C。用全天数据事后挑选可降至 0.695°C，量化了五个候选时段内还有多大改善空间。",
  adaptiveCsv: "下载逐日误差 CSV", adaptiveJson: "下载完整结果 JSON",
  method: "方法与复算", install: "安装 RDE", feedback: "分享复现结果",
};
const plans = {
  uniform: "Uniform every four hours", "fixed-clusters": "Fixed dawn and afternoon clusters",
  "solar-clusters": "Solar-timed clusters", "solar-spread": "Solar anchors plus gap filling",
};
const stations = {CO_Boulder_14_W:"Boulder, CO", FL_Everglades_City_5_NE:"Everglades City, FL", ND_Medora_7_E:"Medora, ND", WA_Quinault_4_NE:"Quinault, WA"};
const time = h => String(h).padStart(2, "0") + ":30";
const degrees = value => value.toFixed(1) + " °C";
const range = values => Math.max(...values) - Math.min(...values);

if (zh) {
  document.documentElement.lang = "zh-CN";
  document.title = words.title + " | Research Decision Engine";
  for (const node of document.querySelectorAll("[data-key]")) node.textContent = words[node.dataset.key];
  Object.assign(el("language"), {href:"./" + location.hash, hreflang:"en", textContent:"English"});
  el("method").href = "https://github.com/hengyuhang61-creator/research-decision-engine/blob/main/benchmarks/sparse-temperature/README.zh-CN.md";
  el("adaptive-method").href = "https://github.com/hengyuhang61-creator/research-decision-engine/blob/main/benchmarks/sparse-temperature/adaptive/README.zh-CN.md";
} else {
  el("language").href += location.hash;
}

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
  const responses = await Promise.all(["example-days.json", "results.json"].map(url => fetch(url)));
  if (responses.some(r => !r.ok)) throw new Error("Data could not be loaded");
  const [days, result] = await Promise.all(responses.map(r => r.json()));
  for (const [index, day] of days.entries()) el("day").add(new Option(stations[day.station] + " · " + day.date, index));
  for (const [name, label] of Object.entries(plans)) el("plan").add(new Option(zh ? words[name] : label, name));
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
  for (const [station, counts] of Object.entries(result.held_out_stations)) {
    const row = el("result").insertRow();
    const name = document.createElement("th");
    name.scope = "row";
    name.textContent = stations[station];
    row.append(name);
    for (const method of Object.keys(plans)) row.insertCell().textContent = counts[method].mean_range_loss_c.toFixed(2);
  }
  render();
}

start().catch(() => { el("chart").textContent = zh ? "数据未加载。可通过方法链接查看复算材料。" : "Data could not be loaded. The replay files are available in Methods and replay."; });
