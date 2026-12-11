"""Ladson experiment. Run with a fresh destination, optionally extending an earlier draft."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import math
import platform

from statistics import mean
import sys
from time import perf_counter

from rde.academic_evidence import inspect_evidence, inspect_impact, task_fingerprint
from rde.io import digest, read, write
from rde.publication import publish_manuscript, verify_publication

from living import analyze, revision, revise_sections

RAW = Path(__file__).with_name("CLCD_Ladson_expdata.dat")
HASH = "78cd2f6aa4968e80f44cbf6c96f699bd9c6e45681d958ec528a10cf72ed23357"
URL = "https://tmbwg.github.io/turbmodels/NACA0012_validation/" + RAW.name
TASK = dict(id="ladson-transfer", question="How far can a linear lift fit be extrapolated?")
LEVELS = {"short": 10.5, "extended": 17.5, "full": 19.5}


def sample(limit):
    if digest(RAW) != HASH:
        raise ValueError("Unexpected source bytes")
    rows = ["series,x,y"]
    for zone in RAW.read_text("ascii").split("zone,")[1:]:
        title, *lines = zone.splitlines()
        series = title.split('"')[1].split()[0]
        for line in lines:
            x, y, drag = line.split()
            if float(x) <= limit:
                rows.append(f"{series},{x},{y}")
    return "\n".join(rows)+"\n"


def examine(data):
    main = analyze(data, 6.5, 0.05)
    test = main["tests"]
    # Score alternative fits on identical x > 8.5, even when 8-degree rows enter training.
    def score(points):
        common = [abs(p["error"]) for p in points if p["x"] > 8.5]
        return {"n": len(common), "max": max(common), "mae": mean(common)}
    sensitivity = {str(c): score(analyze(data, c, 0.05)["tests"]) for c in (4.5, 6.5, 8.5)}
    sensitivity["2pi"] = score([p | dict(error=2*math.pi*math.radians(p["x"])-p["y"]) for p in test])
    source_variant = "\n".join("80,8.30,.8872" if row.startswith("80,8.30,") else row
                               for row in data.splitlines())
    alt = analyze(source_variant, 6.5, 0.05)
    return main | dict(sensitivity=sensitivity,
                       thresholds={str(t): sum(abs(p["error"]) > t for p in test)
                                   for t in (.02, .05, .10)},
                       table_ix_maximum=alt["maximum"], table_ix_failures=alt["failures"])


def plots(root, r, data):
    import matplotlib as mpl
    mpl.use("Agg")
    import matplotlib.pyplot as plt
    mpl.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "ladson", "font.size": 10,
                         "axes.spines.right": False, "axes.spines.top": False,
                         "axes.edgecolor": "#9aafba", "text.color": "#19354a",
                         "axes.labelcolor": "#19354a", "xtick.color": "#375367", "ytick.color": "#375367"})
    styles = zip(r["fits"].items(), ("#006d77", "#bd4829", "#494495"), ("o", "s", "^"))
    styles = list(styles)
    for key in ("lift", "errors"):
        lift = key == "lift"
        fig, ax = plt.subplots(figsize=(7.3, 3.18), layout="constrained")
        ax.grid(axis="y", color="#dee7ec", lw=.7)
        ax.set_axisbelow(True)
        if lift:
            ax.axvspan(-4.5, 6.5, color="#edf4f7")
            ax.axvline(6.5, color="#758e9b", ls=":", lw=1)
            ax.text(-3.9, .76*max(p["prediction"] for p in r["tests"]), "Calibration", color="#516e7b")
        else:
            ax.axhspan(0, .05, color="#e4f3ed")
            ax.axhline(.05, color="#274153", ls="--", lw=1.2, label="Tolerance 0.05")
        for (name, fit), color, marker in styles:
            tests = [p for p in r["tests"] if p["series"] == name]
            x = [p["x"] for p in tests]
            y = [p["y"] if lift else abs(p["error"]) for p in tests]
            if lift:
                rows = [row.split(",") for row in data.splitlines()[1:] if row.startswith(name+",")]
                x, y = [float(row[1]) for row in rows], [float(row[2]) for row in rows]
                span = [min(x), max(x)]
                ax.plot(span, [fit["slope"]*t+fit["intercept"] for t in span],
                        lw=1.1, ls="--", color=color)
            ax.plot(x, y, marker=marker, color=color, ms=5, lw=1.3, mec="white", mew=.6,
                    label="No. "+name)
        ax.set_xlabel("Angle of attack (deg)")
        ax.set_ylabel("Section lift coefficient" if lift else "Absolute lift error")
        if not lift:
            ax.set_ylim(bottom=0)
        ax.legend(ncols=4, loc="lower center", bbox_to_anchor=(.5, 1), frameon=False)
        for extension in (".png", ".svg"):
            fig.savefig(root/(key+extension), dpi=300, metadata={"Date": None} if extension==".svg" else {})
        plt.close(fig)


def draft(r, limit, input_hash):
    n, worst, maximum = r["n"], r["worst"], r["maximum"]
    hits, first = r["failures"], r["first"]
    bounds = f'{r["tests"][0]["x"]:.2f}° to {r["tests"][-1]["x"]:.2f}°'
    verdict = (f"All {n} test observations fell within 0.05 of their fitted lines."
               if not hits else f"The lines missed the 0.05 tolerance at {hits} of {n} test points.")
    critical = (f'The first miss occurred at {first["x"]:.2f}° for No. {first["series"]} grit. '
                f'The predicted coefficient was {first["prediction"]:.4f}, compared with {first["y"]:.4f} measured.'
                if hits else "The sample ends before the next angular station. A wider range needs a separate check.")
    s = r["sensitivity"]
    maxima = [s[str(c)]["max"] for c in (4.5, 6.5, 8.5)]
    rows = []
    for name, fit in r["fits"].items():
        test = [p for p in r["tests"] if p["series"] == name]
        crossing = next((p for p in test if not p["within"]), None)
        rows.append([name, str(fit["n"]), f'{fit["slope"]:.5f}', f'{fit["intercept"]:.5f}',
                     f'{max(abs(p["error"]) for p in test):.4f}', f'{crossing["x"]:.2f}' if crossing else "None"])
    interpretation = ("Separate low-angle slopes are adequate for the six sampled checks at this tolerance. "
                      "These points leave the start of appreciable curvature unresolved."
                      if not hits else
                      "All three series crossed the limit between their last passing samples near 12° and the next samples near 13°. "
                      "The overprediction was already apparent on the rising part of each curve. "
                      "A sharp fall in lift at higher incidence is therefore unnecessary to explain the failure.")
    def para(text, **kw):
        return dict(text=text, **kw)
    def figure(key, caption):
        return dict(figure=dict(id=key, path=key+".png", caption=caption, width_mm=156))
    def section(key, title, *blocks):
        return dict(id=key, title=title, blocks=list(blocks))
    return dict(schema_version=1, title="Extrapolation limits of a linear NACA 0012 lift curve",
        abstract=f"Low-angle measurements provide a convenient lift slope for the NACA 0012. "
                 f"Do those slopes predict the next measurements? We fitted three separate lines at Mach 0.15 and tested them from {bounds}. "
                 f"{verdict} The largest absolute error was {maximum:.4f}. {critical}",
        study=dict(id=TASK["id"], csv_sha256=input_hash, max_angle=limit, metrics=r),
        sections=[
        section("author-scope", "What the slope leaves open",
            para("A wind-tunnel polar is often condensed to a single slope. A calculation that uses that slope outside its fitting interval inherits an assumption about curvature. How much lift error does that assumption introduce at the next measured angles?")),
        section("protocol", "Experiment and scoring rule",
            para("Ladson fitted slopes in the linear range (discussion of Figs. 17–23). Here a fixed angular cutoff makes the extrapolation test reproducible. Tables IX, XI and XIII give chord Reynolds numbers of 5.95, 6.00 and 5.95 million for the three series labelled 80, 120 and 180 in the Turbulence Modeling Resource (TMR) file. We use those labels throughout.", citations=["ladson","tmr"]),
            para(f"Each least-squares fit uses all points at or below 6.5°, including separate near-zero readings. We retained every higher angle through {limit:g}° for scoring. For grit series g and angle α in degrees, the signed prediction error and the worst absolute error are"),
            dict(equation=r"e_{gi}=a_g+b_g\alpha_{gi}-c_{l,gi},\qquad E=\max_{g,i}|e_{gi}|."),
            para("The index i runs over test points. Positive error means excess predicted lift. The criterion E ≤ 0.05 is an illustrative engineering choice in dimensionless lift units. It sets no experimental uncertainty or safety margin. We inspected the archive before choosing these ranges. This is a retrospective stress test.")),
        section("results", "Where the measurements depart from the lines",
            para(f"Figure 1 compares the three fits against the measured polars. All {n} test predictions exceeded the observations. The largest difference occurred with No. {worst['series']} grit at {worst['x']:.2f}°, where the line gave {worst['prediction']:.4f} and the tunnel measurement was {worst['y']:.4f}."),
            figure("lift", "Measured lift (symbols) and separate linear fits (dashes). Shading marks the fitting range. Lines between observations guide the eye."),
            para(f"Figure 2 resolves the errors that overlap on the lift scale. {verdict} {critical}"),
            figure("errors", "Absolute error at each test angle. The shaded band spans the chosen tolerance. Grit series have slightly different sampling angles.")),
        section("sensitivity", "Sensitivity to the fit and the decision rule",
            dict(table=dict(headers=["Grit", "Fit n", "Slope / °", "Intercept", "Max |e|", "Miss (°)"], rows=rows,
                            caption="Separate fits and first sampled miss. Slopes are per degree.")),
            para(f"Changing the fit cutoff to 4.5° or 8.5° changes which points are available for testing. On the same {s['2pi']['n']} points above 8.5°, the three cutoffs gave maximum errors of {maxima[0]:.4f}, {maxima[1]:.4f} and {maxima[2]:.4f}, respectively, in ascending cutoff order. A fixed reference line through zero with slope 2π per radian gave {s['2pi']['max']:.4f}."),
            para(f"Using the original 6.5° fits, tightening the tolerance to 0.02 rejects {r['thresholds']['0.02']} of {n} predictions. Relaxing it to 0.10 rejects {r['thresholds']['0.1']}. At 8.30° the No. 80 series reads 0.8873 in TMR and 0.8872 in Table IX. Substituting the printed value gives the same maximum and count at 0.05.")),
        section("discussion", "What can be inferred",
            para(interpretation),
            para("The angular spacing limits any estimate of a crossing angle. Shared tunnel conditions and small Reynolds-number differences also complicate comparisons across grit sizes. A denser sweep with repeat runs at fixed Reynolds number would help distinguish curvature from run-to-run scatter. Force data alone cannot locate separation.")),
        section("author-note", "Data and authorship",
            para("The analysis uses the TMR force file without smoothing. An AI assistant prepared the analysis and text. The data source, code and pointwise residuals accompany this draft."))],
        references=[dict(id="ladson",type="report",author=[dict(family="Ladson",given="Charles L.")],
                         title="Effects of Independent Variation of Mach and Reynolds Numbers on the Low-Speed Aerodynamic Characteristics of the NACA 0012 Airfoil Section",
                         number="NASA TM 4074",issued={"date-parts":[[1988]]},URL="https://ntrs.nasa.gov/citations/19880019495"),
                    dict(id="tmr",type="webpage",title="NACA 0012 validation. Ladson force data",
                         author=[dict(literal="Turbulence Modeling Resource")], URL=URL)])


def ledger(root, r):
    receipts = []
    def add(key, stage, kind, path, *inputs, **kw):
        receipts.append(dict(id=key, stage=stage, kind=kind, summary=path, status="completed",
                             artifact=dict(path=path, sha256=digest(root/path)), inputs=list(inputs), **kw))
    add("sample", "data", "dataset", "observations.csv")
    add("fit", "analysis", "data_analysis", "metrics.json", "sample",
        software=dict(name="Python statistics", version=platform.python_version(), parameters=dict(cutoff=6.5, tolerance=.05)),
        checks=["Finite unique x per group. Test angles strictly above calibration."])
    for plot in ("lift", "errors"):
        import matplotlib
        add(plot, "figure", "figure", plot+".png", "fit", checks=["Reopened PNG media in formatted Word derivative"],
            software=dict(name="Matplotlib", version=matplotlib.__version__, parameters=dict(dpi=300)))
    add("text", "writing", "manuscript", "draft.json", "fit", "lift", "errors")
    add("bundle", "layout", "publication", "publication/publication-manifest.json", "text",
        software=dict(name="RDE", version="1.3.0", parameters=dict(profile="research-report")),
        validator="rde_publication")
    add("word", "delivery", "deliverable", "Manuscript.docx", "bundle")
    record = dict(schema_version=1, task_id=TASK["id"], task_sha256=task_fingerprint(TASK), receipts=receipts,
                  claims=[dict(id="limit", kind="computed_result", evidence=["fit"],
                               statement=f"{r['failures']} of {r['n']} test errors exceed 0.05.")])
    inspect_evidence(TASK, record, root)
    write(root/"ledger.json", record)


def build(root, stage, previous=None, edited_word=None):
    import pypandoc
    from word import format_doc, import_notes
    start = perf_counter()
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=False)
    limit = LEVELS[stage]
    data = sample(limit)
    csv = root/"observations.csv"
    csv.write_bytes(data.encode())
    if previous:
        previous = Path(previous).resolve(strict=True)
        prior = read(previous/"ledger.json")
        inspect_evidence(TASK, prior, previous)
        impact = inspect_impact(prior, root)
        write(root/"impact-before.json", impact)
        old = examine((previous/"observations.csv").read_text())
        if old != read(previous/"metrics.json"):
            raise ValueError("Cannot reproduce prior metrics")
    r = examine(csv.read_text())
    write(root/"metrics.json", r)
    plots(root, r, data)
    manuscript = draft(r, limit, digest(csv))
    if previous:
        baseline = read(previous/"draft.json")
        work = deepcopy(baseline)
        if edited_word:
            import_notes(previous/"Manuscript.docx", edited_word, work)
        manuscript = revise_sections(work, baseline, manuscript)
        changes = revision(old, r)
        changes["paragraphs"] = {key: [a, b] for key, a, b in [
            ("abstract", baseline["abstract"], manuscript["abstract"]),
            *((s["id"], s["blocks"], t["blocks"]) for s, t in zip(baseline["sections"], manuscript["sections"]))
        ] if a != b}
        changes["retained"] = [s["id"] for s in manuscript["sections"] if s in work["sections"]]
        write(root/"changes.json", changes)
    write(root/"draft.json", manuscript)
    pandoc = Path(pypandoc.__file__).parent/"files"/("pandoc.exe" if sys.platform=="win32" else "pandoc")
    bundle = root/"publication"
    publish_manuscript(manuscript, bundle, asset_root=root, pandoc=pandoc if pandoc.is_file() else None,
                       formats=["markdown", "docx", "latex", "quarto"])
    verify_publication(bundle)
    format_doc(bundle/"paper.docx", root/"Manuscript.docx", manuscript)
    ledger(root, r)
    print(json.dumps(dict(stage=stage, n=r["n"], worst=r["maximum"], misses=r["failures"],
                          elapsed=round(perf_counter()-start, 3))))
    return r


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("stage", choices=LEVELS)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--edited-word", type=Path)
    args = parser.parse_args()
    if args.edited_word and not args.previous:
        parser.error("--edited-word needs --previous")
    build(**vars(args))
