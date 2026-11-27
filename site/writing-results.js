const writingResults = document.querySelector("#writing-results");

async function displayWritingEvidence() {
  const response = await fetch("assets/writing-results.json");
  if (!response.ok) throw Error("Writing measurement data is unavailable.");
  const data = await response.json();
  const humanNumber = new Intl.NumberFormat("en");
  const stats = data.reference;
  writingResults.querySelector("#writing-reference-summary").textContent =
    humanNumber.format(stats.works) + " unique papers · " + humanNumber.format(stats.holdout) +
    " held out by work identity · " + stats.disciplines + " disciplines and " + stats.venues +
    " named venues with a qualified structured-writing cohort.";
  writingResults.querySelector("#writing-generation-summary").textContent = data.generation_note;
  const table = writingResults.querySelector("#writing-response");
  for (const row of data.generation) {
    const tr = document.createElement("tr");
    for (const value of [row.level, row.finished + " / " + row.expected, row.words]) {
      const cell = document.createElement("td");
      cell.textContent = value;
      tr.append(cell);
    }
    table.append(tr);
  }
  writingResults.querySelector("#writing-review-summary").textContent = data.review_note;
  writingResults.querySelector("#writing-depth-summary").textContent = data.depth_note;
}
displayWritingEvidence().catch(error => {
  writingResults.querySelector("#writing-reference-summary").textContent = error.message;
});
