"""Rebuild the six-department study and an editable, reviewable revision."""
import argparse
import csv
import sys
from pathlib import Path

from rde.claims import compare_claims, revise_markdown, standardize
from rde.io import digest, read, write
from rde.publication import publish_manuscript, verify_publication

SOURCE = "https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/UCBAdmissions.html"
DATA = Path(__file__).with_name("counts.csv")
METHODS = dict(crude="Observed composition", pooled="Pooled weights", equal="Equal weights",
               group="Female mix", control="Male mix")


def analyze():
    import hashlib

    raw = DATA.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != "b6432dbb679eeefd431b7b5ecfa53cb83067648d6ce5a66830c7e7ccb446016a":
        raise ValueError("Case requires the published counts. Use standardize for new data.")
    return standardize(csv.DictReader(raw.decode().splitlines()), "Female", "Male")


def snapshot(r, method):
    return {"gap": dict(estimate=round(r["estimates"][method], 6), reference=0, unit=r["unit"],
                        comparison="Female minus male admission rate", method=METHODS[method],
                        source="UCBAdmissions, 1973, A-F / counts.csv / " + digest(DATA))}


def figures(out, r, method):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "admission", "font.size": 10})
    for name, labels, values in [
        ("targets", list(METHODS.values()), list(r["estimates"].values())),
        ("influence", ["Omit " + x["name"] for x in r["strata"]], [x["without"] for x in r["strata"]])
    ]:
        fig, ax = plt.subplots(figsize=(7.2, 2.95), layout="constrained")
        ax.axvline(0, color="#677679", lw=0.9)
        for i, value in enumerate(values):
            color = "#a73e1e" if value < 0 else "#03645f"
            ax.plot([0, value], [i, i], lw=2.3, color=color)
            ax.scatter(value, i, color=color, s=45, marker="o" if value >= 0 else "s")
            ax.annotate(f"{value:+.3f}", (value, i), (9, 0), textcoords="offset points", va="center")
        if name == "targets":
            ax.axhspan(list(METHODS).index(method)-.42, list(METHODS).index(method)+.42,
                       color="#e4efed", zorder=-1)
        ax.set_xlim((-16, 12) if name == "targets" else (-.5, 8))
        ax.set_yticks(range(len(values)), labels)
        ax.set_ylim(len(values)-.45, -.55)
        ax.spines[["top", "left", "right"]].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.set_xlabel("Admission rate difference (female − male), percentage points")
        fig.savefig(out/(name+".svg"), metadata={"Date": None})
        fig.savefig(out/(name+".png"), dpi=220)
        plt.close(fig)


def paper(r, method, claims):
    estimates = r["estimates"]
    contrast = compare_claims({}, claims)["gap"]["current"]
    def section(key, title, *blocks):
        return dict(id=key, title=title, blocks=list(blocks))
    def image(key, text):
        return dict(figure=dict(id=key, path=key+".png", caption=text, width_mm=149))
    rows = [[s["name"], f'{100*s["weight"]:.2f}', f'{s["difference"]:+.3f}', f'{s["without"]:+.3f}']
            for s in r["strata"]]
    return dict(schema_version=1, title="How much does the department mix change the admission gap?",
                abstract=f"Among {r['total']:,} applications to six Berkeley departments in 1973, the sign of the "
                         "admission gap depends on which department mix defines the comparison. " + contrast,
                study=dict(id="admission-gap", claims=claims, data=digest(DATA)),
                sections=[
        section("author-question", "Question",
                dict(text="What happens if both groups are compared at the same distribution of departments?")),
        section("method", "Data and comparison",
                dict(text="We used all admission and rejection counts for the six largest departments in the R "
                          "table. The historical sex categories are those of the source. The crude comparison uses "
                          "each group's own application shares. For a common mix, let p denote the observed admission "
                          "proportion and w a department weight summing to one across departments.", citations=["data"]),
                dict(equation=r"D(w)=100\sum_{s=A}^{F}w_s(p_{Fs}-p_{Ms})"),
                dict(text="Pooled weights are department totals divided by the grand total. Other targets use equal "
                          "shares or the application shares of one group for both groups. Differences are in percentage points.")),
        section("result", "Results",
                dict(text=contrast + f" The crude difference was {estimates['crude']:+.3f} points. Using pooled weights "
                          f"gave {estimates['pooled']:+.3f} points (Figure 1)."),
                image("targets", "Five comparisons of the same counts. Shading marks the selected analysis."),
                dict(table=dict(headers=["Department", "Pooled share (%)", "Gap (pp)", "Omit one (pp)"],
                                rows=rows, caption="Within-department gaps and pooled gaps after omitting each department."))),
        section("sensitivity", "Dependence on the target",
                dict(text=f"Using the female application mix gave {estimates['group']:+.3f} points and using the male "
                          f"mix gave {estimates['control']:+.3f}. Department A had the largest within-department gap. "
                          f"Removing A and renormalizing reduced the pooled difference to {r['strata'][0]['without']:+.3f} "
                          "points (Figure 2). The sign alone conceals this sensitivity."),
                image("influence", "Pooled differences after leaving out one department. These are sensitivity checks, not confidence bounds.")),
        section("author-note", "Interpretation",
                dict(text="The two comparisons answer different descriptive questions. Neither identifies discrimination "
                          "or its absence. Applicant qualifications and selection into departments are unresolved."))],
        references=[dict(id="data", type="webpage", title="Student Admissions at UC Berkeley. UCBAdmissions",
                         author=[dict(literal="R Core Team")], URL=SOURCE)])


def build(out, method, previous=None, edited=None):
    import pypandoc
    from word import format_doc, import_notes

    if edited and not previous:
        raise ValueError("Supply the original run with an edited Word file")
    r = analyze()
    claims = snapshot(r, method)
    manuscript = paper(r, method, claims)
    prior = {}
    if previous:
        manifest = read(previous/"record.json")
        for name in ("Manuscript.docx", "claims.json", "paper.json"):
            if digest(previous/name) != manifest["sha256"][name]:
                raise ValueError("Pristine file changed. Edit a copy of Manuscript.docx.")
        prior = read(previous/"claims.json")
        import_notes(previous/"Manuscript.docx", edited or previous/"Manuscript.docx", manuscript)
    out.mkdir(parents=True)
    figures(out, r, method)
    write(out/"claims.json", claims)
    write(out/"metrics.json", r)
    write(out/"paper.json", manuscript)
    (out/"result.md").write_text(revise_markdown({}, claims), encoding="utf-8")
    pandoc = Path(pypandoc.__file__).parent/"files"/("pandoc.exe" if sys.platform == "win32" else "pandoc")
    publish_manuscript(manuscript, out/"publication", formats=["docx", "latex", "markdown"],
                       asset_root=out, pandoc=pandoc)
    verify_publication(out/"publication")
    format_doc(out/"publication/paper.docx", out/"Manuscript.docx", manuscript)
    hashes = {f.name: digest(f) for f in out.iterdir() if f.is_file()}
    write(out/"record.json", dict(input=digest(DATA), source=SOURCE, sha256=hashes,
          edits=digest(edited) if edited else None, changes=compare_claims(prior, claims),
          changed_files=sorted(k for k, h in hashes.items() if previous and manifest["sha256"].get(k) != h),
          review="Review both author paragraphs. Only their plain text is carried forward."))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("method", choices=METHODS)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--edited", type=Path)
    args = parser.parse_args()
    build(args.output, args.method, args.previous, args.edited)
