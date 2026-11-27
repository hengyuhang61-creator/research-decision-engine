"""Build the released academic examples from public inputs and fresh native receipts."""
import argparse
from pathlib import Path
import shutil

from rde.academic import resolve_academic_task
from rde.academic_evidence import task_fingerprint
from rde.io import digest, read, write
from rde.publication import publish_manuscript
from rde.registry import Registry

NIST = "https://www.itl.nist.gov/div898/strd/lls/data/Longley.shtml"
MIT = "https://ocw.mit.edu/courses/11-013j-american-urban-history-spring-2025/pages/final-paper/"
PLOS = "https://journals.plos.org/plosone/s/submission-guidelines"
RICHMOND = "https://dsl.richmond.edu/panorama/redlining/"
TOOLUNIVERSE = "https://github.com/mims-harvard/ToolUniverse"
EXAMPLES = Path(__file__).parent


def artifact(root, relative):
    return {"artifact": {"path": relative, "sha256": digest(root / relative)}}


def receipt(identifier, stage, kind, summary, status="completed", **extra):
    return {"id": identifier, "kind": kind, "stage": stage, "summary": summary, "status": status, **extra}


def source(url, locator):
    return {"source": {"url": url, "locator": locator}}


def software(name, version, **parameters):
    return {"software": {"name": name, "version": version, "parameters": parameters}}


def make_longley(root, matlab, tooluniverse):
    shutil.copyfile(matlab, root / "matlab.json")
    sci = read(root / "scipy-run/branches/b0001-r1/result.json")
    mat = read(root / "matlab.json")
    metrics = sci["metrics"]
    assert metrics["certified_match"] == 1 and mat["n"] == 16 and mat["rank"] == 7
    assert mat["max_coefficient_relative_error"] < 1e-6 and mat["sse_relative_error"] < 1e-6
    result = (f"Both fits attained rank {metrics['rank']}. Relative SSE differences were "
              f"{metrics['sse_relative_error']:.3g} for SciPy and {mat['sse_relative_error']:.3g} for MATLAB. "
              f"The maximum coefficient differences relative to the certified values were "
              f"{metrics['max_coefficient_relative_error']:.3g} and {mat['max_coefficient_relative_error']:.3g}, respectively.")
    limits = ("The fixed Longley observations test numerical agreement with NIST values. "
              "The design does not evaluate out-of-sample prediction, applied statistical inference, or generality across regression datasets.")
    manuscript = {
        "schema_version": 1, "title": "Independent numerical checks on the certified NIST Longley fit",
        "abstract": "Two numerical implementations were compared with the NIST certified least-squares statistics for Longley. "
                    + result + " Scope is limited to the frozen benchmark data.",
        "study": {"id": "longley-journal-demo", "data_sha256": digest(root / "Longley.dat"),
                  "scipy_manifest_sha256": digest(root / "scipy-run/study.json"),
                  "matlab_result_sha256": digest(root / "matlab.json")},
        "sections": [
            {"id": "introduction", "title": "Introduction", "blocks": [
                {"text": "Longley is a statistical reference problem published with certified linear least-squares results.", "citations": ["nist-longley"]}]},
            {"id": "methods", "title": "Materials and methods", "blocks": [
                {"text": "We fitted the sixteen NIST observations with an intercept and six predictors. SciPy used double-precision SVD and centered/scaled predictors, then recovered coefficients in original units. MATLAB used native double-precision mldivide on the original-unit design. We checked rank and compared residual sum of squares and each coefficient with NIST."}]},
            {"id": "results", "title": "Results", "blocks": [{"text": result}]},
            {"id": "discussion", "title": "Discussion", "blocks": [{"text": limits}]},
            {"id": "conclusions", "title": "Conclusions", "blocks": [
                {"text": "For this benchmark and the recorded parameters, the independent numerical results reproduced the published certified fit within the declared comparison criterion."}]},
        ],
        "references": [{"id": "nist-longley", "type": "webpage", "title": "Statistical Reference Datasets: Longley",
                        "author": [{"literal": "National Institute of Standards and Technology"}], "URL": NIST}],
        "declarations": {"data-availability": "The public dataset and certified values are available from NIST."},
    }
    write(root / "manuscript.json", manuscript)
    publication = publish_manuscript(manuscript, root / "publication",
                                     profile="plos-one-research", formats=["markdown", "html", "quarto"])
    pandoc = publication["software"]["pandoc"]
    write(root / "validation.json", {"criterion": "rank 7 and relative coefficient and SSE errors at most 1e-6",
                                    "scipy": metrics, "matlab": mat, "scope": limits})
    write(root / "question.json", {"question": read(root / "task.json")["context"]["research_question"],
                                  "criterion": "rank 7 and coefficient and SSE agreement within 1e-6 relative"})
    write(root / "references.json", manuscript["references"])
    rows = [
        receipt("brief", "understand", "task_record", "Benchmark validation and journal-style demonstration.", **artifact(root, "task.json")),
        receipt("plos", "standards", "primary_standard", "Official PLOS ONE article style and abstract requirements.",
                **source(PLOS, "Style and Format; Abstract; Materials and Methods")),
        receipt("nist", "literature", "literature_source", "NIST benchmark provenance and published certified values.",
                **source(NIST, "Data, model and certified regression statistics")),
        receipt("comparisons", "question", "question_record", "Native methods compared with a fixed numerical criterion.", **artifact(root, "question.json")),
        receipt("dataset", "data", "dataset", "Frozen 16-row NIST Longley data and certified coefficients.", **artifact(root, "Longley.dat"),
                **source(NIST, "Data download and certified values")),
        receipt("mcp-attempt", "analysis", "data_analysis", "MATLAB MCP returned failed to attach to MATLAB session.", status="failed"),
        receipt("scipy", "analysis", "data_analysis", "RDE executed and verified a scaled double-precision SVD run.",
                **artifact(root, "scipy-run/study.json"), **software("SciPy", sci["software"][0]["version"], solver="svd", scaling=True, arithmetic="float64"),
                inputs=["dataset"], checks=["Read RDE branch rank, coefficients and residual SSE"], validator="rde_study"),
        receipt("matlab", "analysis", "data_analysis", "The locally installed native MATLAB batch path independently computed the fit.",
                **artifact(root, "matlab.json"), **software("MATLAB", mat["software"], solver="mldivide", scaling=False, arithmetic="float64"),
                inputs=["dataset"], checks=["Read MATLAB fit rank, coefficients and residual SSE"]),
        receipt("numeric-gate", "validation", "validation_record", "Both runs reproduced the NIST regression quantities at the selected tolerance.",
                **artifact(root, "validation.json"), inputs=["scipy", "matlab"], checks=["Rank 7; relative coefficient and SSE errors at most 1e-6"]),
        receipt("draft", "writing", "manuscript", "Structured numerical demonstration with a narrow conclusion.",
                **artifact(root, "manuscript.json"), inputs=["numeric-gate", "plos", "nist"]),
        receipt("references", "references", "citation_record", "Identified and checked NIST against the original source.",
                **artifact(root, "references.json"), inputs=["nist"]),
        receipt("render", "layout", "publication", "RDE used Pandoc and the PLOS profile to render the draft.",
                **artifact(root, "publication/publication-manifest.json"), **software("Pandoc", pandoc, profile="plos-one-research", formats=["markdown", "html", "quarto"]),
                inputs=["draft", "references"], validator="rde_publication"),
        receipt("markdown", "delivery", "deliverable", "Editable Markdown demonstration.", **artifact(root, "publication/paper.md"), inputs=["render"], outputs=["markdown"]),
        receipt("html", "delivery", "deliverable", "Rendered HTML demonstration.", **artifact(root, "publication/paper.html"), inputs=["render"], outputs=["html"]),
    ]
    claims = [
        {"id": "benchmark-result", "kind": "computed_result", "statement": result, "evidence": ["scipy", "matlab", "numeric-gate"]},
        {"id": "benchmark-scope", "kind": "limitation", "statement": limits, "evidence": ["nist", "numeric-gate"]},
    ]
    tool = read(tooluniverse)["tool"]
    inventory = {"schema_version": 1, "mcp_servers": [{"id": "tooluniverse", "source": TOOLUNIVERSE, "tools": [tool]}],
                 "bindings": {f"tooluniverse:{tool['name']}": ["references"]}, "commands": ["quarto"]}
    write(root / "inventory.json", inventory)
    return rows, claims


def make_course(root):
    write(root / "course-packet.json", {
        "brief": MIT, "course": "MIT 11.013J Spring 2025",
        "output": "An approximately 8–10 body-page final paper excluding the bibliography and images.",
        "proposal": "One page, with at least two identifiable sources of each of the primary and secondary types.",
        "question": read(root / "task.json")["context"]["research_question"],
        "method": "Treat the historic maps as records of classification practices. Distinguish the conditions recorded at the time from any causal effect of the maps.",
        "next_evidence": "Identify a single city and two precisely located items for each source class. Test the evidence needed for cross-neighborhood comparisons before writing the analysis.",
        "searches": [{"title": "Mapping Inequality: Redlining in New Deal America", "url": RICHMOND, "locator": "Repository landing page"}],
    })
    return [
        receipt("brief", "understand", "task_record", "Real course requirements and project packet.", **artifact(root, "task.json")),
        receipt("mit", "standards", "primary_standard", "Original course assignment and proposal rules.",
                **source(MIT, "Proposal; Final Paper; Format and Style")),
        receipt("archive-search", "literature", "literature_search", "Located the Mapping Inequality repository. Map-level review remains open.",
                **artifact(root, "course-packet.json")),
        receipt("question", "question", "question_record", "Defined an answerable historical scope.",
                **artifact(root, "course-packet.json"), inputs=["mit", "archive-search"]),
    ], []


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--matlab", type=Path, required=True)
    parser.add_argument("--tooluniverse", type=Path, required=True)
    parser.add_argument("--panel", type=Path, required=True)
    args = parser.parse_args()
    panel = []
    labels = {"course": "MIT course paper", "longley": "NIST Longley journal demonstration", "lab": "Lab report with missing records"}
    for name, label in labels.items():
        root = args.root / name
        root.mkdir(parents=True, exist_ok=True)
        task = read(EXAMPLES / f"{name}-task.json")
        write(root / "task.json", task)
        if name == "longley":
            rows, claims = make_longley(root, args.matlab, args.tooluniverse)
        elif name == "course":
            rows, claims = make_course(root)
        else:
            rows, claims = [
                receipt("brief", "understand", "task_record", "Lab report requested. Original measurements were unavailable in this scenario.",
                        **artifact(root, "task.json")),
                receipt("missing-measurements", "experiment", "experimental_record", "Original load and displacement measurements are required.",
                        status="blocked"),
            ], []
        inventory = read(root / "inventory.json") if name == "longley" else None
        reports = {}
        for tier in ("compact", "standard", "audit"):
            current = task if tier == "standard" else task | {"tier": tier}
            ledger = {"schema_version": 1, "task_id": task["id"], "task_sha256": task_fingerprint(current),
                      "receipts": rows, "claims": claims}
            report = resolve_academic_task(current, registry=Registry(), inventory=inventory, ledger=ledger, root=root)
            if tier == "standard":
                write(root / "evidence.json", ledger)
                write(root / "plan.json", report)
            reports[tier] = report
        panel.append({"label": label, "task": task, "reports": reports})
    write(args.panel, {"cases": panel})
    assert panel[1]["reports"]["standard"]["completion"]["status"] == "ready_for_review"


if __name__ == "__main__":
    main()
