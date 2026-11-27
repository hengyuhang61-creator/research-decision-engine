"""Command line entry points for the integrated Research Paper Atlas."""

from pathlib import Path

from .io import read, write


def configure(commands):
    atlas = commands.add_parser("atlas", help="Acquire full texts, profile papers and inspect decision evidence")
    actions = atlas.add_subparsers(dest="atlas_action", required=True)
    pull = actions.add_parser("acquire", help="Acquire or extend a local corpus")
    pull.add_argument("corpus", type=Path)
    pull.add_argument("--sampling", type=Path)
    pull.add_argument("--per-stratum", type=int, default=12)
    pull.add_argument("--provider", action="append",
                      choices=("pmc", "europe-pmc", "plos", "arxiv", "openalex", "ntrs", "joss", "gmd", "hess", "nist"))
    pull.add_argument("--known-corpus", action="append", default=[], type=Path)
    pull.add_argument("--workers", type=int, default=12)
    pull.add_argument("--reserve-gib", type=int, default=30)
    pull.add_argument("--retry-failed", action="store_true")
    lookup = actions.add_parser("resolve-oa", help="Look up article-specific OA locations with Unpaywall")
    lookup.add_argument("doi")
    lookup.add_argument("--email", required=True)
    profile = actions.add_parser("profiles", help="Verify bytes and extract or refresh profiles")
    profile.add_argument("corpus", type=Path)
    profile.add_argument("--workers", type=int, default=4)
    profile.add_argument("--retry-failed", action="store_true")
    status = actions.add_parser("status", help="Inspect acquisition and extraction outcomes")
    status.add_argument("corpus", type=Path)
    merge = actions.add_parser("merge", help="Merge and verify a completed corpus shard")
    merge.add_argument("corpus", type=Path)
    merge.add_argument("incoming", type=Path)
    imported = actions.add_parser("import", help="Index an authorized existing local full text")
    imported.add_argument("corpus", type=Path)
    imported.add_argument("document", type=Path)
    imported.add_argument("metadata", type=Path)
    single = actions.add_parser("profile", help="Produce a detailed local profile for a source document")
    single.add_argument("document", type=Path)
    single.add_argument("metadata", type=Path)
    single.add_argument("output", type=Path)
    exported = actions.add_parser("export", help="Export a redistributable bibliography and statistics")
    exported.add_argument("corpus", type=Path)
    exported.add_argument("output", type=Path)
    paper = actions.add_parser("paper-evidence", help="Prepare hash-bound source passages for RDE method qualification")
    paper.add_argument("corpus", type=Path)
    paper.add_argument("key")
    paper.add_argument("output", type=Path)
    actions.add_parser("parameters", help="Show the parameter dictionary")
    mapping = actions.add_parser("map-decisions", help="Compile a control-panel profile to a native study task and paper overrides")
    mapping.add_argument("config", type=Path)
    mapping.add_argument("output", type=Path)
    mapping.add_argument("--infer-method", action="store_true")
    mapping.add_argument("--study-out", type=Path, help="Also write the runnable RDS as a separate JSON file")
    render = actions.add_parser("render", help="Render a checked editable manuscript and PDF")
    render.add_argument("manuscript", type=Path)
    render.add_argument("output", type=Path)
    render.add_argument("--config", type=Path, help="Optional decision profile supplying presentation controls")
    render.add_argument("--typst", type=Path)
    verify = actions.add_parser("verify-paper", help="Verify an existing manuscript inventory and PDF")
    verify.add_argument("output", type=Path)
    signals = actions.add_parser("review", help="Compare reference and holdout statistics for candidate evolution research")
    signals.add_argument("calibration", type=Path)
    signals.add_argument("output", type=Path)


def execute(args):
    from .paper_corpus import acquire_corpus, corpus_paper, corpus_status, export_corpus, import_fulltext, merge_corpus, profile_corpus
    from .paper_decision import map_decisions, parameter_registry

    action = args.atlas_action
    if action == "acquire":
        return acquire_corpus(args.corpus, sampling=args.sampling, providers=args.provider, per_stratum=args.per_stratum,
                              workers=args.workers, retry_failed=args.retry_failed, reserve_gib=args.reserve_gib,
                              known_corpora=args.known_corpus)
    if action == "resolve-oa":
        from .paper_sources import unpaywall_locations

        return unpaywall_locations(args.doi, args.email)
    if action == "profiles":
        return profile_corpus(args.corpus, workers=args.workers, retry_failed=args.retry_failed)
    if action == "status":
        return corpus_status(args.corpus)
    if action == "merge":
        return merge_corpus(args.corpus, args.incoming)
    if action == "import":
        return import_fulltext(args.corpus, args.document, read(args.metadata))
    if action == "export":
        return export_corpus(args.corpus, args.output)
    if action == "parameters":
        return parameter_registry()
    if action == "render":
        from .paper_decision import configure_manuscript
        from .paper_output import render_paper

        manuscript = read(args.manuscript)
        if args.config:
            manuscript = configure_manuscript(manuscript, map_decisions(read(args.config)))
        return render_paper(manuscript, args.output, typst=args.typst)
    if action == "verify-paper":
        from .paper_output import verify_paper

        return verify_paper(args.output)
    if args.output.exists():
        raise ValueError("Choose a new output path")
    if action == "profile":
        from .paper_profile import parse_document

        result = parse_document(args.document, read(args.metadata))
        summary = {"paper": result["paper"], "quality": result["quality"]}
    elif action == "paper-evidence":
        result = corpus_paper(args.corpus, args.key)
        summary = {"sections": len(result["sections"]), "sha256": result["full_text"]["sha256"]}
    elif action == "map-decisions":
        from .registry import Registry

        config = read(args.config)
        config["inputs"] = {key: value | {"path": str((args.config.parent / value["path"]).resolve(strict=True))}
                            for key, value in config.get("inputs", {}).items()}
        result = map_decisions(config, Registry(args.registry) if args.infer_method else None)
        if args.study_out:
            if args.study_out.resolve() == args.output.resolve() or args.study_out.exists():
                raise ValueError("Choose a distinct new study output path")
            if not result["task"].get("method"):
                raise ValueError("Provide a method or --infer-method before writing a runnable study")
            write(args.study_out, result["task"])
        summary = {"method": result["task"].get("method"), "runnable_study": bool(result["task"].get("method"))}
    elif action == "review":
        from .evolution import atlas_review

        result = atlas_review(read(args.calibration))
        summary = {"reviewable_signals": len(result["signals"]), "status": result["status"]}
    else:
        raise ValueError(f"Unknown atlas action: {action}")
    write(args.output, result)
    return summary | {"output": str(args.output)}
