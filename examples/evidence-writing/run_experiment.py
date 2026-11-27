"""Run a paired writing comparison on frozen, previously verified scientific results."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
from random import Random

from rde.engine import verify
from rde.figure_atlas import verify_figure
from rde.io import digest, read, write
from rde.publication import publish_manuscript, verify_publication
from rde.study_writing import generate_manuscript, verify_manuscript_generation
from rde.workflow import verify_workflow

PROJECT = "https://github.com/hengyuhang61-creator/research-decision-engine"
REFERENCE_NIST = "https://www.itl.nist.gov/div898/strd/lls/data/LINKS/DATA/Longley.dat"
TOPICS = {
    "longley": {"purpose": "rounding sensitivity and stability under matched design",
                "input": "the official observed response and predictor matrix",
                "design": "controlled comparison of algorithm, arithmetic and feature scaling",
                "criterion": "rank, residual error and coefficient-level acceptance as separate requirements",
                "count": "differences in numerical qualification across arithmetic and a singular native solve",
                "reference": "precision and scaling of the reference calculation in original units",
                "recovery": "switching from an unqualified calculation to a qualified fallback",
                "scope": "numerical qualification applies to the frozen problem and not prediction"},
    "heat": {"purpose": "refinement experiment for a smooth exact field",
             "method": "manufactured boundary data and a finite-difference stencil",
             "grid": "spatial discretization and changing resolution under fixed boundary data",
             "error": "direct field error against the exact solution on progressively refined meshes",
             "order": "rate of error decrease under the final grid refinement",
             "meaning": "agreement with the expected behavior of the stencil on a smooth domain",
             "scope": "code verification in one numerical setting without experiments or other geometries"},
}


def claim(identifier, kind, roles, text, *evidence):
    return {"id": identifier, "kind": kind, "roles": list(roles), "statement": text,
            "evidence": list(evidence)}


def source(identifier, kind, locator, path=None, *, title=None, url=None):
    row = {"id": identifier, "kind": kind, "locator": locator}
    if path:
        row["sha256"] = digest(path)
    if url:
        row["reference"] = {"type": "report" if path else "webpage", "title": title, "URL": url}
    return row


def longley(root):
    factor = root / "factorial"
    results = verify(factor)
    workflow = verify_workflow(root / "recovery")
    branches = results["branches"]
    passed = sum(row.get("result", {}).get("metrics", {}).get("certified_match", 0) for row in branches)
    failed = sum(row["runtime"] == "failed" for row in branches)
    preferred = next(row["result"]["metrics"] for row in branches
                     if row["decisions"]["solver"] == "svd" and row["decisions"]["scaling"]
                     and row["decisions"]["arithmetic"] == "float64")
    recovered = workflow["steps"]["fit"]["attempts"]
    if [item["accepted"] for item in recovered] != [False, True]:
        raise ValueError("Expected the frozen Longley failed-to-accepted contrast")
    rows = [
        claim("purpose", "objective", ("abstract", "introduction"),
              "The study evaluates floating-point sensitivity in a fixed least-squares benchmark.", "replay"),
        claim("input", "method", ("methods",),
              "The Longley benchmark has 16 observations with six predictors and an intercept.", "nist"),
        claim("design", "method", ("abstract", "methods"),
              f"The experiment crossed three solvers, two arithmetic precisions, and two scaling choices for {len(branches)} configurations.", "replay"),
        claim("criterion", "method", ("methods", "discussion"),
              "Qualification required full rank and relative errors at most 1e-6 for all coefficients and the residual sum of squares.", "replay"),
        claim("count", "observation", ("abstract", "results"),
              f"Exactly {passed} double-precision configurations met the gate, and {failed} native solve reported a singular matrix.", "replay"),
        claim("reference", "observation", ("results", "conclusion"),
              f"The scaled double-precision SVD had maximum original-unit coefficient relative error {preferred['max_coefficient_relative_error']:.3e}.", "replay"),
        claim("recovery", "observation", ("results", "discussion"),
              "The workflow rejected scaled single-precision QR and accepted the scaled double-precision SVD fallback.", "recovery-receipt"),
        claim("scope", "limitation", ("abstract", "discussion", "conclusion"),
              "The experiment assesses numerical reproducibility for this dataset and supplies no test of economic prediction.", "nist", "replay"),
    ]
    data = {"id": "longley-precision", "evidence_sha256": digest(factor / "study.json"),
            "source_sha256": digest(root / "Longley.dat")}
    return {
        "schema_version": 1, "title": "Numerical reproducibility on the Longley regression benchmark",
        "study": data, "discipline": "statistics", "article_type": "benchmark",
        "sources": [
            source("replay", "native", "Verified factorial manifest, branches and quantitative checks", factor / "study.json",
                   title="RDE Longley comparison, 1.0.0", url=PROJECT + "/tree/v1.0.0/examples/v1-longley"),
            source("nist", "published", "NIST context, certified coefficients, ANOVA and data rows",
                   title="NIST Statistical Reference Datasets: Longley", url=REFERENCE_NIST),
            source("recovery-receipt", "native", "Verified workflow report, fit step attempts", root / "recovery/workflow-report.json"),
        ],
        "claims": rows,
    }


def heat(root):
    response = root / "observations.json"
    evidence = read(response)
    verify_figure(root / "figure")
    runs = evidence["results"]
    grids = ", ".join(str(row["points"]) for row in runs)
    errors = ", ".join(f"{row['max_error']:.4e}" for row in runs)
    experiment_url = PROJECT + "/tree/v1.0.0/examples/expression"
    return {
        "schema_version": 1, "title": "Mesh sensitivity of a manufactured steady heat problem",
        "study": {"id": "harmonic-heat", "evidence_sha256": digest(response)},
        "discipline": "applied-mathematics", "article_type": "code-verification",
        "sources": [
            source("observations", "native", "Computed table at observations.json, rows in results", response,
                   title="RDE manufactured heat verification", url=experiment_url),
            source("problem", "published", "Unit-square boundary data, manufactured reference, and finite-difference procedure",
                   title="Harmonic conduction experiment specification", url=experiment_url),
        ],
        "claims": [
            claim("purpose", "objective", ("abstract", "introduction"),
                  "The study examines spatial convergence for a manufactured harmonic solution on the unit square.", "problem"),
            claim("method", "method", ("abstract", "methods"),
                  "The numerical study uses a five-point finite-difference stencil and Dirichlet data from the exact field.", "problem"),
            claim("grid", "method", ("methods",),
                  f"The uniform square grids used {grids} points per coordinate direction.", "observations"),
            claim("error", "observation", ("results",),
                  f"The maximum field errors on the grids in refinement order were {errors}.", "observations"),
            claim("order", "observation", ("abstract", "results", "conclusion"),
                  f"The finest-pair observed order for the maximum error was {evidence['finest_pair_order']:.5f}.", "observations"),
            claim("meaning", "interpretation", ("discussion",),
                  "The observed order is consistent with second-order truncation for the smooth manufactured problem and chosen stencil.", "observations", "problem"),
            claim("scope", "limitation", ("abstract", "discussion", "conclusion"),
                  "This numerically controlled problem supplies no physical experiment or evidence for convergence on other domains.", "observations"),
        ],
        "artifacts": {"methods": [{"equation": r"\nabla^2 u = 0"}]},
    }


def run(output, ledgers, endpoint, model, seeds, selected, export):
    output.mkdir(parents=True, exist_ok=False)
    order = [(name, seed, level) for name in ledgers for seed in seeds for level in selected]
    Random(20261127).shuffle(order)
    protocol = {"design": "matched evidence, model and seed; randomized order", "model": model,
                "citation_granularity": "paragraph", "repair_budget": 4, "jobs": order,
                "design_note": "Only preset changed; no scientific calculation was rerun."}
    write(output / "protocol.json", protocol)
    for name, ledger in ledgers.items():
        for statement in ledger["claims"]:
            statement["topic"] = TOPICS[name][statement["id"]]
        write(output / f"{name}-ledger.json", ledger)
    rows, checked = [], defaultdict(set)
    for name, seed, level in order:
        label = f"{name}-{seed}-{level}"
        path = output / label
        config = {"schema_version": 1, "preset": level, "citation_granularity": "paragraph", "repair_budget": 4}
        generate_manuscript(ledgers[name], config, path, endpoint=endpoint, model=model, seed=seed)
        report = verify_manuscript_generation(path)
        measurements = report["measurements"]["sections"] if report["measurements"] else {}
        row = {"case": name, "seed": seed, "level": level, "status": report["status"], "failures": report["failures"],
               "study_sha256": report["study_sha256"], "ledger_sha256": report["ledger_sha256"],
               "words": {role: section["metrics"]["word_count"] for role, section in measurements.items()},
               "attempts": len(list(path.glob("*-[0-9][0-9].json")))}
        row["total_words"] = sum(row["words"].values())
        if not report["failures"]:
            checked[name].add((report["study_sha256"], report["ledger_sha256"]))
            if export and seed == seeds[0]:
                # Keep the verified generation inventory unchanged.
                rendered = output / (label + "-publication")
                publish_manuscript(read(path / "manuscript.json"), rendered,
                                   profile="research-report", formats=["pdf", "docx", "markdown"],
                                   asset_root=path)
                verify_publication(rendered)
        print(f"{label}: {row['status']} ({row['total_words']} words, {row['attempts']} calls)", flush=True)
        rows.append(row)
        write(output / "partial-results.json", rows)
    if any(len(digests) != 1 for digests in checked.values()):
        raise ValueError("Frozen science or evidence changed across writing levels")
    heldout = [row for row in rows if row["seed"] != seeds[0]]
    summary = {"outcomes": dict(Counter(row["status"] for row in rows)),
               "cases_with_stable_shared_evidence": sorted(checked),
               "later_seed_outcomes": dict(Counter(row["status"] for row in heldout)),
               "rows": rows}
    write(output / "summary.json", summary)
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--longley", type=Path, required=True, help="Verified 1.0 Longley run root")
    cli.add_argument("--heat", type=Path, required=True, help="Verified 1.0 heat artifact root")
    cli.add_argument("--endpoint", required=True)
    cli.add_argument("--model", required=True)
    cli.add_argument("--seed", action="append", type=int)
    cli.add_argument("--level", action="append", choices=("compact", "standard", "audit"))
    cli.add_argument("--export", action="store_true")
    args = cli.parse_args()
    run(args.output, {"longley": longley(args.longley), "heat": heat(args.heat)},
        args.endpoint, args.model, args.seed or [214, 889], args.level or ["compact", "standard", "audit"], args.export)
