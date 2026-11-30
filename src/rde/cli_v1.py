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
    depth = actions.add_parser("analyze-depth", help="Extract discipline-scoped evidence with source locators")
    depth.add_argument("index", type=Path)
    depth.add_argument("key")
    depth.add_argument("--profile")
    depth.add_argument("--review", type=Path)
    depth.add_argument("--include-private", action="store_true")
    depth_eval = actions.add_parser("evaluate-depth", help="Compare candidates with a frozen source review")
    depth_eval.add_argument("index", type=Path)
    depth_eval.add_argument("benchmark", type=Path)
    depth_eval.add_argument("--include-private", action="store_true")

    drafts = commands.add_parser("writing", help="Plan, draft and audit scientific manuscripts")
    actions = drafts.add_subparsers(dest="action", required=True)
    actions.add_parser("standards")
    actions.add_parser("strategies", help="Read sourced strategy options and paper cases")
    cases = actions.add_parser("cases", help="Find reviewed paper practices and original-source locators")
    cases.add_argument("query", nargs="?", default="")
    cases.add_argument("--strategy")
    cases.add_argument("--discipline")
    cases.add_argument("--limit", type=int, default=4)
    for name in ("brief", "draft"):
        command = actions.add_parser(name, help=f"Prepare a scientific writing {name} from a plain-language request")
        command.add_argument("request")
        command.add_argument("--evidence", type=Path, help="JSON array of source-located evidence entries")
        command.add_argument("--strategy", action="append", dest="strategies")
        command.add_argument("--discipline")
        command.add_argument("--without-cases", action="store_true")
        if name == "draft":
            command.add_argument("--endpoint", default=os.environ.get("RDE_WRITING_ENDPOINT"))
            command.add_argument("--model", default=os.environ.get("RDE_WRITING_MODEL"))
            command.add_argument("--seed", type=int, default=42)
            command.add_argument("--max-tokens", type=int, default=1400)
    review = actions.add_parser("review-draft", help="Check a Markdown draft's explicit evidence pointers")
    review.add_argument("draft", type=Path)
    review.add_argument("evidence", type=Path)
    actions.add_parser("policy").add_argument("configuration", type=Path)
    generate = actions.add_parser("generate")
    generate.add_argument("ledger", type=Path)
    generate.add_argument("configuration", type=Path)
    generate.add_argument("output", type=Path)
    generate.add_argument("--endpoint", default=os.environ.get("RDE_WRITING_ENDPOINT"))
    generate.add_argument("--model", default=os.environ.get("RDE_WRITING_MODEL"))
    generate.add_argument("--seed", type=int, default=42)
    revision = actions.add_parser("revise", help="Regenerate materially flagged sections and retain the rest")
    revision.add_argument("draft", type=Path)
    revision.add_argument("review", type=Path)
    revision.add_argument("output", type=Path)
    revision.add_argument("--endpoint", default=os.environ.get("RDE_WRITING_ENDPOINT"))
    revision.add_argument("--model", default=os.environ.get("RDE_WRITING_MODEL"))
    revision.add_argument("--seed", type=int)
    resume = actions.add_parser("resume", help="Continue a withheld draft without changing accepted sections")
    resume.add_argument("draft", type=Path)
    resume.add_argument("output", type=Path)
    resume.add_argument("--configuration", type=Path)
    resume.add_argument("--endpoint", default=os.environ.get("RDE_WRITING_ENDPOINT"))
    resume.add_argument("--model", default=os.environ.get("RDE_WRITING_MODEL"))
    resume.add_argument("--seed", type=int)
    actions.add_parser("verify").add_argument("output", type=Path)
    calibration = actions.add_parser("calibrate", help="Measure full-text cohorts and held-out section distributions")
    calibration.add_argument("output", type=Path)
    calibration.add_argument("--corpus", required=True, action="append", type=Path)
    calibration.add_argument("--workers", type=int, default=4)
    cohort = actions.add_parser("reference", help="Look up a specific reference cohort and section")
    cohort.add_argument("reference", type=Path)
    cohort.add_argument("section")
    cohort.add_argument("--discipline")
    cohort.add_argument("--article-type")
    cohort.add_argument("--venue")
    cohort.add_argument("--source-format", default="jats")
    cohort.add_argument("--metric")
    align = actions.add_parser("align", help="Use a measured cohort as a sentence-length target")
    align.add_argument("configuration", type=Path)
    align.add_argument("reference", type=Path)
    align.add_argument("section")
    align.add_argument("--discipline")
    align.add_argument("--article-type")
    align.add_argument("--venue")
    align.add_argument("--output", type=Path)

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
    actions.add_parser("practice").add_argument("profile", nargs="?")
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
    figure.add_argument("--backend", choices=("matplotlib", "matlab"), default="matplotlib")
    equation = actions.add_parser("equation")
    equation.add_argument("specification", type=Path)
    equation.add_argument("output", type=Path)
    actions.add_parser("verify-figure").add_argument("output", type=Path)
    actions.add_parser("verify-equation").add_argument("output", type=Path)
    actions.add_parser("collect-matlab-figure").add_argument("output", type=Path)
    actions.add_parser("verify-matlab-figure").add_argument("output", type=Path)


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
        if args.action == "cases":
            from .scientific_writing import search_scientific_cases
            return {"cases": search_scientific_cases(args.query, strategy=args.strategy,
                                                     discipline=args.discipline, limit=args.limit)}
        if args.action in {"strategies", "brief", "draft", "review-draft"}:
            from .scientific_writing import (draft_scientific_writing, review_scientific_draft,
                                             scientific_writing_catalog, writing_brief, writing_messages)

            if args.action == "strategies":
                return scientific_writing_catalog()
            evidence = read(args.evidence) if args.evidence else ()
            if args.action == "review-draft":
                brief = writing_brief("Review this draft", evidence=evidence, include_cases=False)
                return review_scientific_draft(args.draft.read_text(encoding="utf-8-sig"), brief)
            brief = writing_brief(args.request, evidence=evidence, strategies=args.strategies,
                                  discipline=args.discipline, include_cases=not args.without_cases)
            if args.action == "brief":
                return brief | {"messages": writing_messages(brief)}
            if not args.endpoint or not args.model:
                raise ValueError("Set the loopback writing endpoint and model name")
            return draft_scientific_writing(brief, endpoint=args.endpoint, model=args.model,
                                            seed=args.seed, max_tokens=args.max_tokens)
        from .study_writing import generate_manuscript, resume_manuscript, revise_manuscript, verify_manuscript_generation
        from .writing_standards import align_writing_policy, resolve_writing_policy, writing_catalog
        if args.action == "standards":
            return writing_catalog()
        if args.action == "policy":
            return resolve_writing_policy(read(args.configuration))
        if args.action == "align":
            report = align_writing_policy(read(args.configuration), args.reference, args.section,
                                          discipline=args.discipline, article_type=args.article_type, venue=args.venue)
            if args.output and report["status"] == "ALIGNED":
                if args.output.exists():
                    raise ValueError("Choose a new aligned policy output")
                write(args.output, report["configuration"])
            return report
        if args.action == "calibrate":
            from .writing_calibration import calibrate_writing_corpora
            report = calibrate_writing_corpora(args.corpus, args.output, workers=args.workers)
            return {key: value for key, value in report.items() if key != "cohorts"}
        if args.action == "reference":
            from .writing_calibration import lookup_writing_reference
            return lookup_writing_reference(args.reference, args.section, discipline=args.discipline,
                                            article_type=args.article_type, venue=args.venue,
                                            source_format=args.source_format, metric=args.metric)
        if args.action in {"generate", "revise", "resume"}:
            if not args.endpoint or not args.model:
                raise ValueError("Set the loopback writing endpoint and model name")
            if args.action == "generate":
                report = generate_manuscript(read(args.ledger), read(args.configuration), args.output,
                                             endpoint=args.endpoint, model=args.model, seed=args.seed,
                                             asset_root=args.ledger.resolve().parent)
            elif args.action == "revise":
                report = revise_manuscript(args.draft, read(args.review), args.output, endpoint=args.endpoint,
                                         model=args.model, seed=args.seed)
            else:
                config = read(args.configuration) if args.configuration else None
                report = resume_manuscript(args.draft, args.output, endpoint=args.endpoint, model=args.model,
                                           seed=args.seed, config=config)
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
        if args.action in {"analyze-depth", "evaluate-depth"}:
            from .paper_depth import analyze_paper, evaluate_depth
            if args.action == "analyze-depth":
                return analyze_paper(args.index, args.key, profile=args.profile, review=args.review,
                                     include_private=args.include_private)
            return evaluate_depth(args.index, args.benchmark, include_private=args.include_private)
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
        if args.action == "practice":
            from .venue_practice import venue_practice
            return venue_practice(args.profile) or {"status": "not_measured", "profile": args.profile}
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
    if args.action in {"collect-matlab-figure", "verify-matlab-figure"}:
        from .figure_matlab import collect_matlab_figure, verify_matlab_figure
        return (collect_matlab_figure if args.action == "collect-matlab-figure" else verify_matlab_figure)(args.output)
    if args.action in {"figure", "verify-figure"}:
        from .figure_atlas import render_figure, verify_figure
        if args.action == "verify-figure":
            return verify_figure(args.output)
        if args.backend == "matlab":
            from .figure_matlab import prepare_matlab_figure
            target = prepare_matlab_figure(read(args.specification), read(args.data), args.output)
            return {"status": "prepared", "native_entry": "rde_render_figure", "directory": str(target)}
        return render_figure(read(args.specification), read(args.data), args.output)
    from .math_objects import render_equation, verify_equation
    if args.action == "verify-equation":
        return verify_equation(args.output)
    return render_equation(read(args.specification), args.output)
