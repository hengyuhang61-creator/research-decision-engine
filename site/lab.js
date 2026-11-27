const input = document.querySelector("#level");
const result = document.querySelector("#result");

async function loadMeasuredRuns() {
  const response = await fetch("assets/cfl-study-data.json");
  if (!response.ok) return;
  const {rows} = await response.json();
  if (!rows.length) return;
  input.max = String(rows.length - 1);
  function render() {
    const row = rows[input.valueAsNumber];
    input.setAttribute("aria-valuetext", String(row.cfl));
    result.textContent = `At CFL ${row.cfl}, ${row.iterations} iterations with a center discrepancy of ${row.error.toFixed(8)}.`;
  }
  input.disabled = false;
  input.addEventListener("input", render);
  render();
}

loadMeasuredRuns().catch(() => { input.disabled = true; });
