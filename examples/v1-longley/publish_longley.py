"""Publish study-, writing-, and layout-controlled Longley manuscripts."""
import argparse
from pathlib import Path

from rde.engine import verify
from rde.figure_atlas import render_figure, verify_figure
from rde.io import digest, read, write
from rde.math_objects import compile_equation, render_equation, verify_equation
from rde.publication import publish_manuscript, verify_publication
from rde.workflow import verify_workflow
from rde.writing_atlas import control_writing

from run_longley import SOURCE, comparison_rows


def plot_inputs(study):
    data, style = {}, []
    rows = [row for row in study["configurations"] if row["runtime"] == "passed"]
    for arithmetic, color, marker in (("float32", "#9B3630", "^"), ("float64", "#215A77", "o")):
        group = [row for row in rows if row["arithmetic"] == arithmetic]
        data[arithmetic] = {"x": [row["design_condition"] for row in group],
                            "y": [row["max_coefficient_relative_error"] for row in group]}
        style.append({"data": arithmetic, "label": arithmetic, "color": color, "marker": marker})
    spec = {"id": "longley-coefficient-error", "width_mm": 155, "height_mm": 82,
            "font_pt": 9, "data_source": {"id": "longley-factorial", "kind": "computed", "url": SOURCE},
            "caption": "Original-unit coefficient error across completed numerical configurations.",
            "panels": [{"id": "comparison", "kind": "scatter", "grid": True,
                        "x": {"quantity": "Design-matrix condition number", "unit": "1", "scale": "log"},
                        "y": {"quantity": "Max. relative coefficient error", "unit": "1", "scale": "log"},
                        "series": style}]}
    return spec, data


def atom(identifier, move, evidence, full, concise):
    return {"id": identifier, "move": move, "evidence": [evidence], "claims": [identifier],
            "variants": {"full": full, "concise": concise}}


def writing_inputs(branch):
    m = branch["result"]["metrics"]
    d = branch["decisions"]
    error = f"{m['max_coefficient_relative_error']:.3e}"
    sse = f"{m['sse_relative_error']:.3e}"
    condition = f"{m['design_condition']:.3e}"
    gate = "passes" if m["certified_match"] else "misses"
    primary = f"The designated fit used {d['solver'].upper()} in {d['arithmetic']} with centered and scaled predictors."
    result = (f"We observed numerical rank {m['rank']}, condition number {condition}, "
              f"maximum coefficient relative error {error}, and relative SSE error {sse}. "
              f"This configuration {gate} the 1.0e-6 gate.")
    return {
        "introduction": [
            atom("scope-study", "objective", "nist-longley",
                 "We examine the numerical reproducibility of a fixed least-squares calculation on the NIST Longley observations. "
                 "The design tests whether a result that looks adequate by residual error also reproduces the certified coefficients. "
                 "This distinction matters when a regression table is reused for an independent numerical comparison.",
                 "We examine whether a least-squares fit reproduces the certified Longley coefficients as well as its residual error."),
        ],
        "methods": [
            atom("data-method", "method", "nist-longley",
                 "We fitted the 16 NIST observations with an intercept and 6 predictors. We used the exact decimal tokens "
                 "provided by NIST. In scaled configurations we subtracted each predictor mean, divided by its population "
                 "standard deviation, and mapped the fitted intercept and slopes back to the original design.",
                 "We fitted 16 NIST observations with an intercept and 6 predictors. Scaled coefficients were mapped back to original units."),
            atom("numeric-method", "method", "verified-factorial",
                 "We used 12 predeclared combinations of LAPACK divide-and-conquer SVD, column-pivoted QR with complete "
                 "orthogonal factorization, or a positive-definite solve of the normal equations. Each algorithm ran with "
                 "or without predictor scaling, using single or double precision. All original-unit diagnostics were "
                 "computed in double precision. A pass required full rank and relative error at most 1.0e-6 for every "
                 "coefficient and residual SSE.",
                 "We used 12 combinations of solver, arithmetic and predictor scaling. A pass required full rank and relative "
                 "errors at most 1.0e-6 for each coefficient and the residual SSE."),
            atom("configured-fit", "method", "verified-fit", primary + " The native receipt records the solver output dtype "
                 "and each frozen operation. An exact rational fit checked the normal equations independently.",
                 primary + " An exact rational fit checked the normal equations independently."),
        ],
        "results": [
            atom("designated-result", "result", "verified-fit", result + " This residual sum comparison uses the published "
                 "certified SSE as denominator. The coefficient maximum is taken over the original-unit terms.", result),
            atom("factorial-result", "result", "verified-factorial",
                 "We found that all 6 double-precision configurations passed. Of the 6 single-precision configurations, "
                 "5 finished without meeting the scientific criterion and 1 failed in the Gram-matrix solve. Both unscaled "
                 "single-precision least-squares drivers returned rank 6; after scaling they returned rank 7.",
                 "We found 6 double-precision passes, 5 single-precision gate misses, and 1 native failure. "
                 "Scaling changed the two single-precision least-squares ranks from 6 to 7."),
            atom("fallback-result", "result", "verified-recovery",
                 "We observed an automatic fallback from rejected scaled single-precision QR to accepted scaled double-precision "
                 "SVD. The response and predictor data were frozen across both attempts. The reference fit gives rank 7 in "
                 "exact arithmetic and an exactly orthogonal residual for the published decimal observations.",
                 "We observed a fallback from rejected single-precision QR to accepted double-precision SVD. "
                 "The rational reference has rank 7 and exact residual orthogonality."),
        ],
        "discussion": [
            atom("conditioning", "mechanism", "verified-factorial",
                 "The raw design has a condition number near 4.86e9, whereas standardization lowers it to about 111. "
                 "Recovery of numerical rank in single precision therefore coexists with original-unit coefficient errors "
                 "above the gate, because back-transformation can still amplify deviations, especially in the intercept. "
                 "The evidence also shows the cost of relying only on a small fitted residual or a successful process exit.",
                 "Conditioning changed from about 4.86e9 to about 111. Rank recovery did not guarantee the required coefficient accuracy, "
                 "because diagnostics were evaluated after transformation to original units."),
            atom("benchmark-limit", "limitation", "nist-longley",
                 "We did not evaluate predictive validity, economic interpretation, or the distribution of errors over "
                 "independent datasets. Platform-specific LAPACK and BLAS choices can change the detailed rounding, rank "
                 "threshold behavior and which ill-conditioned solve warns or fails. The results describe the combination "
                 "of observed data, software versions and declared gates in the attached receipt.",
                 "We did not evaluate prediction, economic interpretation or independent datasets. Detailed outcomes may vary across LAPACK builds."),
        ],
    }


def render_set(native, out):
    summary = read(native / "summary.json")
    factorial = verify(native / "factorial")
    if comparison_rows(factorial) != summary["configurations"] or digest(native / "Longley.dat") != summary["source_sha256"]:
        raise ValueError("Comparison data or source differs from the verified native run")
    workflow = verify_workflow(native / "recovery")
    if workflow["status"] != "passed":
        raise ValueError("Expected a completed, scientifically accepted fallback")
    out.mkdir(parents=True, exist_ok=False)
    spec, data = plot_inputs(summary)
    spec["data_source"]["sha256"] = digest(native / "summary.json")
    render_figure(spec, data, out / "figure-wide")
    render_figure(spec | {"width_mm": 80, "height_mm": 63, "font_pt": 7}, data, out / "figure-compact")
    verify_figure(out / "figure-wide")
    verify_figure(out / "figure-compact")
    symbols = {name: {"quantity": quantity, "units": {}} for name, quantity in
               (("y", "Observed response"), ("f", "Fitted response"), ("r", "Residual in the benchmark's stored units"))}
    equation = {"id": "fitted-residual", "symbols": symbols, "lhs": "r", "rhs": {"op": "sub", "args": ["y", "f"]},
                "source": SOURCE, "samples": [{"y": 4.0, "f": 3.5, "r": 0.5}]}
    latex = compile_equation(equation)["latex"]
    render_equation(equation, out / "residual-equation")
    verify_equation(out / "residual-equation")
    attempts = workflow["steps"]["fit"]["attempts"]
    publication_results = {}
    for name, attempt, variant, profile, figure, formats in (
        ("report", 1, "full", "research-report", "wide", ["pdf", "docx", "markdown", "quarto", "latex", "typst", "html"]),
        ("writing-only", 1, "concise", "research-report", "wide", ["pdf"]),
        ("conference", 1, "concise", "compact-conference", "compact", ["pdf", "docx", "typst"]),
        ("quick", 0, "full", "research-report", "wide", ["pdf", "typst"]),
    ):
        evidence = attempts[attempt]
        study = verify(native / "recovery" / evidence["path"])
        branch = study["branches"][0]
        writing = writing_inputs(branch)
        policy = {"variant": variant, "sections": {"results": {"word_max": 140 if variant == "concise" else 230,
                                                              "require_moves": ["result"]},
                                                     "methods": {"require_moves": ["method"]}}}
        report = control_writing(writing, policy, discipline="statistics", article_type="benchmark", venue=profile)
        if not report["met"]:
            raise ValueError(f"Writing policy failed for {name}")
        write(out / f"{name}-writing.json", report)
        contents = []
        for role, paragraphs in report["sections"].items():
            blocks = [{"text": paragraph, **({"citations": ["nist-longley"]} if role == "methods" and index == 0 else {})}
                      for index, paragraph in enumerate(paragraphs)]
            if role == "methods":
                blocks += [{"equation": latex}]
            if role == "results":
                blocks += [{"figure": {"path": f"figure-{figure}/figure.svg", "id": "fig-conditioning",
                                       "caption": "Completed Longley solves. Some points overlap. The singular unscaled single-precision normal-equation attempt produced no plottable observation.",
                                       "alt": "Condition number versus maximum relative coefficient error by arithmetic."}},
                           {"table": {"caption": "Original-unit comparison of the twelve factorial configurations.",
                                      "headers": ["Solver", "Type", "Scale", "Rank", "Max. error"],
                                      "rows": [[row["solver"], row["arithmetic"][5:],
                                                "yes" if row["scaling"] else "no", str(row.get("rank", "—")),
                                                f"{row['max_coefficient_relative_error']:.2e}" if "rank" in row else "failed"]
                                               for row in summary["configurations"]]}}]
            contents.append({"id": role, "title": role.capitalize(), "blocks": blocks})
        m = branch["result"]["metrics"]
        abstract = ("The Longley observations are a certified numerical test for a fixed linear regression. "
                    "We compared twelve combinations of least-squares driver, floating-point arithmetic and predictor scaling. "
                    "The assessment uses the published coefficients and residual sum of squares in original units, "
                    "and an exact rational solution supplies an independent arithmetic reference. "
                    f"The designated configuration returned rank {m['rank']} and a maximum coefficient relative error of "
                    f"{m['max_coefficient_relative_error']:.3e}. "
                    "All double-precision configurations passed the predeclared gate. "
                    "One single-precision Gram solve failed, while standardization restored numerical rank in the two "
                    "single-precision least-squares drivers without meeting the coefficient criterion. "
                    "The results characterize numerical reproducibility on this benchmark.")
        manuscript = {"schema_version": 1, "title": "Numerical conditioning in the NIST Longley benchmark",
                      "abstract": abstract, "authors": ["Research Decision Engine contributors"],
                      "keywords": ["numerical reproducibility", "least squares", "condition number"],
                      "study": {"id": study["plan"]["id"], "source_sha256": summary["source_sha256"],
                                "study_sha256": evidence["study_sha256"], "metrics": m, "decisions": branch["decisions"]},
                      "sections": contents,
                      "declarations": {"data-availability": "The official NIST Longley file is linked in the references. "
                                       "RDE provides the run entry point, per-branch coefficient tables, and manifest."},
                      "references": [{"id": "nist-longley", "type": "dataset", "title": "Statistical Reference Datasets: Longley",
                                      "author": [{"literal": "National Institute of Standards and Technology"}], "URL": SOURCE}]}
        write(out / f"{name}-manuscript.json", manuscript)
        publish_manuscript(manuscript, out / name, profile=profile, formats=formats, asset_root=out)
        receipt = verify_publication(out / name)
        publication_results[name] = {
            "study_sha256": receipt["study_sha256"], "manuscript_sha256": receipt["manuscript_sha256"],
            "writing_fingerprint": report["science_fingerprint"], "variant": variant, "profile": profile,
            "section_words": {role: section["metrics"]["word_count"]
                              for role, section in report["observed"]["sections"].items()},
        }
    first, second, conference, quick = (publication_results[key] for key in
                                        ("report", "writing-only", "conference", "quick"))
    assert first["study_sha256"] == second["study_sha256"] == conference["study_sha256"]
    assert first["study_sha256"] != quick["study_sha256"]
    assert first["writing_fingerprint"] == second["writing_fingerprint"] == conference["writing_fingerprint"]
    assert first["section_words"]["results"] > second["section_words"]["results"]
    write(out / "comparison.json", publication_results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("native", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    render_set(args.native, args.output)
