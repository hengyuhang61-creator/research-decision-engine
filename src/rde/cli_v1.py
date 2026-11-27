"""Command-line integration for research standards, Atlas 2 and publication."""
import os
from pathlib import Path

from .io import read, validate, write


def configure(commands):
    standards = commands.add_parser("standards", help="Inspect sourced controls and verified observations")
    standards.add_argument("parameter", nargs="?")
    standards.add_argument("--study", type=Path)

    atlas = commands.add_parser("atlas2", help="Build or query the local four-layer paper index")
    actions = atlas.add_subparsers(dest="action", required=True)
    build = actions.add_parser("build")
    build.add_argument("index", type=Path)
    build.add_argument("--corpus", action="append", default=[], type=Path)
    build.add_argument("--library", type=Path)
    build.add_argument("--factory-export", type=Path)
    build.add_argument("--project-root", action="append", default=[], type=Path)
    build.add_argument("--annotations", type=Path)
    summary = actions.add_parser("summary")
    summary.add_argument("index", type=Path)
    summary.add_argument("--include-private", action="store_true")
    records = actions.add_parser("records")
    records.add_argument("index", type=Path)
    records.add_argument("--layer", default="professional")
    records.add_argument("--discipline")
    records.add_argument("--limit", type=int, default=20)
    records.add_argument("--include-private", action="store_true")
    reference = actions.add_parser("reference")
    reference.add_argument("index", type=Path)
    reference.add_argument("feature")
    reference.add_argument("--discipline")
    reference.add_argument("--work-type")
    reference.add_argument("--material")
    evidence = actions.add_parser("evidence")
    evidence.add_argument("index", type=Path)
    evidence.add_argument("key")
    evidence.add_argument("--include-private", action="store_true")

    drafts = commands.add_parser("writing", help="Generate and audit manuscripts from frozen scientific evidence")
    actions = drafts.add_subparsers(dest="action", required=True)
    actions.add_parser("standards")
    actions.add_parser("policy").add_argument("configuration", type=Path)
    generate = actions.add_parser("generate")
    generate.add_argument("ledger", type=Path)
    generate.add_argument("configuration", type=Path)
    generate.add_argument("output", type=Path)
    generate.add_argument("--endpoint", default=os.environ.get("RDE_WRITING_ENDPOINT"))
    generate.add_argument("--model", default=os.environ.get("RDE_WRITING_MODEL"))
    generate.add_argument("--seed", type=int, default=42)
    actions.add_parser("verify").add_argument("output", type=Path)

    evidence_policy = commands.add_parser("evidence-policy", help="Evaluate a declared numerical claim against existing runs")
    actions = evidence_policy.add_subparsers(dest="action", required=True)
    actions.add_parser("standards")
    actions.add_parser("plan").add_argument("configuration", type=Path)
    assess = actions.add_parser("assess")
    assess.add_argument("configuration", type=Path)
    assess.add_argument("study", type=Path)
    assess.add_argument("--replay", type=Path)
    assess.add_argument("--branch", action="append", default=[])

    publication = commands.add_parser("publication", help="Inspect journal profiles and render evidence-bound manuscripts")
    actions = publication.add_subparsers(dest="action", required=True)
    actions.add_parser("profiles").add_argument("profile", nargs="?")
    manuscript = actions.add_parser("render")
    manuscript.add_argument("manuscript", type=Path)
    manuscript.add_argument("output", type=Path)
    manuscript.add_argument("--profile")
    manuscript.add_argument("--config", type=Path, help="Decision profile with output settings")
    manuscript.add_argument("--writing-sections", type=Path, help="Authored evidence-bound variants for manuscript text blocks")
    manuscript.add_argument("--format", action="append", dest="formats")
    manuscript.add_argument("--native-latex", action="store_true", help="Emit a supported publisher document class")
    actions.add_parser("verify").add_argument("output", type=Path)

    expression = commands.add_parser("expression", help="Measure writing and produce figures or editable equations")
    actions = expression.add_subparsers(dest="action", required=True)
    writing = actions.add_parser("writing")
    writing.add_argument("sections", type=Path)
    writing.add_argument("--policy", type=Path)
    writing.add_argument("--discipline", default="unspecified")
    writing.add_argument("--article-type", default="unspecified")
    writing.add_argument("--venue", default="unspecified")
    writing.add_argument("--output", type=Path)
    figure = actions.add_parser("figure")
    figure.add_argument("specification", type=Path)
    figure.add_argument("data", type=Path)
    figure.add_argument("output", type=Path)
    equation = actions.add_parser("equation")
    equation.add_argument("specification", type=Path)
    equation.add_argument("output", type=Path)
    actions.add_parser("verify-figure").add_argument("output", type=Path)
    actions.add_parser("verify-equation").add_argument("output", type=Path)


def execute(args):
    if args.command == "evidence-policy":
        from .decision_evidence import evidence_policy_catalog, evaluate_evidence_policy, resolve_evidence_policy
        if args.action == "standards":
            return evidence_policy_catalog()
        config = read(args.configuration)
        if args.action == "plan":
            return resolve_evidence_policy(config)
        return evaluate_evidence_policy(config, args.study, branches=args.branch, replay=args.replay)

    if args.command == "writing":
        from .study_writing import generate_manuscript, verify_manuscript_generation
        from .writing_standards import resolve_writing_policy, writing_catalog
        if args.action == "standards":
            return writing_catalog()
        if args.action == "policy":
            return resolve_writing_policy(read(args.configuration))
        if args.action == "generate":
            if not args.endpoint or not args.model:
                raise ValueError("Set the loopback writing endpoint and model name")
            report = generate_manuscript(read(args.ledger), read(args.configuration), args.output,
                                         endpoint=args.endpoint, model=args.model, seed=args.seed,
                                         asset_root=args.ledger.resolve().parent)
        else:
            report = verify_manuscript_generation(args.output)
        return {key: report[key] for key in ("status", "model", "study_sha256", "ledger_sha256", "failures")} | {
            "output": str(args.output), "sections": list(report["sections"])}

    if args.command == "standards":
        from .research_standards import parameter_catalog, standard_observations
        catalog = parameter_catalog()
        if args.parameter or args.study:
            return {"parameter": catalog["parameters"].get(args.parameter),
                    **standard_observations(args.parameter, args.study)}
        return catalog

    if args.command == "atlas2":
        from .paper_atlas import atlas_evidence, atlas_records, atlas_reference, atlas_summary, build_atlas
        if args.action == "build":
            return build_atlas(args.index, corpora=args.corpus, library=args.library,
                               factory_export=args.factory_export, project_roots=args.project_root,
                               deep_annotations=args.annotations)
        if args.action == "summary":
            return atlas_summary(args.index, include_private=args.include_private)
        if args.action == "reference":
            return atlas_reference(args.index, args.feature, discipline=args.discipline, work_type=args.work_type,
                                   material=args.material)
        if args.action == "evidence":
            return atlas_evidence(args.index, args.key, include_private=args.include_private)
        return atlas_records(args.index, layer=args.layer, discipline=args.discipline,
                             limit=args.limit, include_private=args.include_private)

    if args.command == "publication":
        from .publication import journal_profile, list_journals, publish_manuscript, verify_publication
        if args.action == "profiles":
            return journal_profile(args.profile) if args.profile else list_journals()
        if args.action == "verify":
            return verify_publication(args.output)
        publication = validate("paper-decision", read(args.config)).get("publication", {}) if args.config else {}
        profile = args.profile or publication.get("profile", "research-report")
        manuscript = read(args.manuscript)
        if args.writing_sections:
            from .manuscript_workflow import apply_writing
            manuscript, _ = apply_writing(manuscript, read(args.writing_sections),
                                          {"variant": publication.get("writing_variant", "full")}, venue=profile)
        elif publication.get("writing_variant") == "concise":
            raise ValueError("A concise variant requires authored --writing-sections")
        return publish_manuscript(manuscript, args.output, profile=profile,
                                  formats=args.formats, asset_root=args.manuscript.resolve().parent,
                                  native_latex=args.native_latex)

    if args.action == "writing":
        from .writing_atlas import analyze_writing, control_writing
        context = {"discipline": args.discipline, "article_type": args.article_type, "venue": args.venue}
        sections = read(args.sections)
        if args.policy:
            report = control_writing(sections, read(args.policy), **context)
        else:
            report = analyze_writing(sections, **context)
        if args.output:
            if args.output.exists():
                raise ValueError("Choose a new analysis output path")
            write(args.output, report)
        return report
    if args.action in {"figure", "verify-figure"}:
        from .figure_atlas import render_figure, verify_figure
        if args.action == "verify-figure":
            return verify_figure(args.output)
        return render_figure(read(args.specification), read(args.data), args.output)
    from .math_objects import render_equation, verify_equation
    if args.action == "verify-equation":
        return verify_equation(args.output)
    return render_equation(read(args.specification), args.output)
