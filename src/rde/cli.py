import argparse
import json
import sys
from pathlib import Path

from .engine import collect, compare, handoff, learn, replay, run, verify
from .export import paperflow
from .io import read, write
from .registry import Registry
from .specification import compile_plan
from .task import plan_task
from .routes import find_routes
from .workflow import run_workflow, verify_workflow


def _summary(study):
    return {"id": study["plan"]["id"], "runtime": study["runtime"], "manifest": "study.json",
            "branches": [{key: row[key] for key in ("id", "runtime", "capability")}
                         for row in study["branches"]]}


SKILL_PACKAGES = {
    "research-decision-engine": "skill",
    "rde-scientific-writing": "scientific_writing_skill",
}


def _parser():
    parser = argparse.ArgumentParser(prog="rde", description="Run and replay scientific decisions")
    parser.add_argument("--registry", type=Path, help="Local trusted adapter and method registry")
    commands = parser.add_subparsers(dest="command", required=True)
    from .paper_cli import configure as configure_atlas
    from .cli_v1 import configure as configure_v1

    commands.add_parser("doctor", help="Inspect local scientific tool availability")
    claims = commands.add_parser("claims", help="Check changed numeric conclusions between JSON snapshots")
    claims.add_argument("before", type=Path)
    claims.add_argument("after", type=Path)
    claims.add_argument("--draft", type=Path, help="Previous Markdown with managed lines")
    claims.add_argument("--save", type=Path, help="Create new Markdown, never overwrite")
    configure_atlas(commands)
    configure_v1(commands)
    discover = commands.add_parser("discover", help="Match available capabilities to typed requirements")
    for key in ("operation", "domain", "method", "software", "question"):
        discover.add_argument("--" + key)
    discover.add_argument("--input-type", action="append", dest="input_types")
    discover.add_argument("--output-type", action="append", dest="output_types")
    method = commands.add_parser("method", help="Inspect a method and its source locators")
    method.add_argument("id", nargs="?")
    routes = commands.add_parser("routes", help="Find live capability chains by artifact type")
    routes.add_argument("--input", action="append", default=[])
    routes.add_argument("--target", action="append", required=True)
    routes.add_argument("--max-steps", type=int, default=4)
    workflow = commands.add_parser("workflow", help="Run a dependency graph of RDE studies")
    workflow.add_argument("definition", type=Path)
    workflow.add_argument("output", type=Path)
    workflow.add_argument("--jobs", type=int, default=1)
    workflow.add_argument("--resume", action="store_true")
    check_graph = commands.add_parser("verify-workflow", help="Verify the workflow and finalized attempts")
    check_graph.add_argument("workflow", type=Path)
    plan = commands.add_parser("plan", help="Select a method and compile a branch plan")
    plan.add_argument("task", type=Path)
    plan.add_argument("--out", type=Path, help="Save a selected-method study specification")
    for name in ("run", "replay"):
        entry = commands.add_parser(name, help=f"{name.capitalize()} in a new isolated output directory")
        entry.add_argument("study", type=Path)
        entry.add_argument("output", type=Path)
    for name in ("compare", "verify", "calibrate"):
        entry = commands.add_parser(name, help=f"{name.capitalize()} a completed study")
        entry.add_argument("study", type=Path)
    host = commands.add_parser("handoff", help="Prepare frozen requests for a host-managed native session")
    host.add_argument("study", type=Path)
    host.add_argument("output", type=Path)
    host.add_argument("--replay", action="store_true", help="Use a verified previous study as input")
    receiver = commands.add_parser("collect", help="Validate native host receipts and finalize the study")
    receiver.add_argument("study", type=Path)
    register = commands.add_parser("register", help="Register a reviewed local capability")
    register.add_argument("extension", type=Path)
    register.add_argument("--trust-local-code", action="store_true")
    literature = commands.add_parser("literature", help="Search public scholarly sources")
    literature.add_argument("question")
    literature.add_argument("--provider", action="append")
    literature.add_argument("--limit", type=int, default=6)
    acquire_paper = commands.add_parser("acquire-paper", help="Acquire public paper metadata and optional full text")
    acquire_paper.add_argument("identifier")
    acquire_paper.add_argument("--full-text", action="store_true")
    acquire_paper.add_argument("--provider", choices=("crossref", "arxiv", "tooluniverse"))
    acquire_paper.add_argument("--out", type=Path)
    extract_method = commands.add_parser("extract-method", help="Check a method mapping against acquired paper evidence")
    extract_method.add_argument("paper", type=Path)
    extract_method.add_argument("mapping", type=Path)
    extract_method.add_argument("output", type=Path)
    extract = commands.add_parser("import-paper", help="Import an extracted, sourced method candidate")
    extract.add_argument("method", type=Path)
    acquire = commands.add_parser("learn", help="Qualify a method using a successful study and replay")
    for argument in ("study", "replay", "output"):
        acquire.add_argument(argument, type=Path)
    acquire.add_argument("--register", action="store_true")
    policy = commands.add_parser("policy", help="Evaluate and manage evidence-bound decisions")
    actions = policy.add_subparsers(dest="policy_action", required=True)
    proposed = actions.add_parser("propose")
    proposed.add_argument("output", type=Path)
    proposed.add_argument("training", nargs="+", type=Path)
    for key in ("decision", "baseline", "cost-metric", "success-metric"):
        proposed.add_argument("--" + key, required=True)
    evaluated = actions.add_parser("evaluate")
    evaluated.add_argument("candidate", type=Path)
    evaluated.add_argument("pairs", type=Path, help="JSON array of baseline/candidate run directory pairs")
    evaluated.add_argument("output", type=Path)
    promoted = actions.add_parser("promote")
    promoted.add_argument("candidate", type=Path)
    promoted.add_argument("evaluation", type=Path)
    promoted.add_argument("--expected-active")
    current = actions.add_parser("status")
    current.add_argument("method")
    hint = actions.add_parser("hint")
    hint.add_argument("method")
    hint.add_argument("context", type=Path)
    rollback = actions.add_parser("rollback")
    rollback.add_argument("method")
    rollback.add_argument("--expected-active", required=True)
    export = commands.add_parser("export", help="Export a PaperFlow 0.1 evidence manifest")
    export.add_argument("study", type=Path)
    export.add_argument("output", type=Path)
    install_skill = commands.add_parser("install-skill", help="Install an Agent Skill into a skills directory")
    install_skill.add_argument("skills_directory", type=Path)
    install_skill.add_argument("--skill", choices=SKILL_PACKAGES, default="research-decision-engine")
    from .academic_cli import add_commands as add_academic_commands

    add_academic_commands(commands)
    return parser


def _install_skill(destination, name="research-decision-engine"):
    import shutil

    skill = Path(__file__).parent / SKILL_PACKAGES[name]
    if not skill.is_dir():
        skill = Path(__file__).parents[2] / "skills" / name
    target = destination.resolve() / name
    shutil.copytree(skill, target)
    return {"skill": str(target / "SKILL.md")}


def _policy(args, registry):
    from .evolution import (active_policy, evaluate_policy, policy_hint,
                            promote_policy, propose_policy, rollback_policy)

    action = args.policy_action
    if action == "status":
        return {"policy": active_policy(registry, args.method)}
    if action == "hint":
        return {"hint": policy_hint(registry, args.method, read(args.context))}
    if action == "rollback":
        return {"active": rollback_policy(registry, args.method, expected_active=args.expected_active)}
    if action == "promote":
        return {"active": promote_policy(registry, read(args.candidate), read(args.evaluation),
                                         expected_active=args.expected_active)}
    if args.output.exists():
        raise ValueError("Choose a new policy evidence path")
    if action == "propose":
        data = propose_policy(args.training, decision=args.decision, baseline=args.baseline,
                              cost_metric=args.cost_metric, success_metric=args.success_metric)
    else:
        data = evaluate_policy(read(args.candidate), read(args.pairs))
    write(args.output, data)
    return {"evidence": str(args.output), "revision": data["revision"],
            **({"qualifies": data["qualifies"]} if "qualifies" in data else {"selected": data["selected"]})}


def main(argv=None):
    args = _parser().parse_args(argv)
    status = 0
    try:
        command = args.command
        if command == "claims":
            from .claims import compare_claims, revise_markdown

            before, after = read(args.before), read(args.after)
            data = compare_claims(before, after)
            if args.draft and not args.save:
                raise ValueError("Use --save NEW.md with --draft")
            if args.save:
                draft = args.draft.read_bytes().decode("utf-8") if args.draft else None
                updated = revise_markdown(before, after, draft)
                with args.save.open("x", encoding="utf-8", newline="") as target:
                    target.write(updated)
        elif command == "install-skill":
            data = _install_skill(args.skills_directory, args.skill)
        elif command == "academic":
            from .academic_cli import execute as execute_academic

            data = execute_academic(args)
            if args.academic_action == "run-analysis" and data["status"] != "completed":
                status = 1
        elif command == "atlas":
            from .paper_cli import execute as execute_atlas
            data = execute_atlas(args)
        elif command in {"standards", "atlas2", "publication", "expression", "writing", "evidence-policy"}:
            from .cli_v1 import execute as execute_v1
            data = execute_v1(args)
            if command in {"writing", "evidence-policy"} and data.get("status") in {"WITHHELD", "INSUFFICIENT", "REJECTED"}:
                status = 1
        elif command == "verify":
            data = _summary(verify(args.study)) | {"integrity": "verified"}
        elif command == "literature":
            from .knowledge import search_literature
            data = search_literature(args.question, providers=tuple(args.provider or ["crossref", "arxiv"]),
                                     limit=args.limit)
        elif command == "acquire-paper":
            from .knowledge import acquire_paper
            data = acquire_paper(args.identifier, full_text=args.full_text, provider=args.provider)
            if args.out:
                if args.out.exists():
                    raise ValueError("Choose a new paper evidence path")
                write(args.out, data)
                data = {"paper": str(args.out), "sections": len(data["sections"]), "full_text": data["full_text"]}
        elif command == "extract-method":
            from .knowledge import paper_to_method
            data = paper_to_method(read(args.paper), read(args.mapping))
            args.output.mkdir(parents=True, exist_ok=False)
            for name in ("method", "evidence"):
                write(args.output / (name + ".json"), data[name])
        elif command == "verify-workflow":
            data = verify_workflow(args.workflow)
        elif command in {"compare", "calibrate"}:
            data = compare(args.study)
        elif command == "export":
            data = paperflow(args.study, args.output)
        elif command == "collect":
            data = _summary(collect(args.study))
            status = 0 if data["runtime"] == "passed" else 1
        else:
            registry = Registry(args.registry)
            if command == "doctor":
                data = {"python": sys.version.split()[0], "registry": str(registry.root),
                        "capabilities": registry.discover()}
            elif command == "discover":
                options = {key: value for key, value in vars(args).items()
                           if key not in {"registry", "command", "question"} and value is not None}
                data = registry.discover(options, question=args.question or "")
            elif command == "policy":
                data = _policy(args, registry)
            elif command == "routes":
                data = find_routes(registry, args.input, args.target, max_steps=args.max_steps)
            elif command == "workflow":
                data = run_workflow(args.definition, args.output, registry, jobs=args.jobs, resume=args.resume)
                status = 0 if data["status"] == "passed" else 1
            elif command == "method":
                data = registry.method(args.id) if args.id else list(registry.methods.values())
            elif command == "plan":
                data = plan_task(args.task, registry, args.out)
            elif command == "run":
                data = _summary(run(compile_plan(args.study, registry), args.output, registry))
                status = 0 if data["runtime"] == "passed" else 1
            elif command == "replay":
                data = _summary(replay(args.study, args.output, registry))
                status = 0 if data["runtime"] == "passed" else 1
            elif command == "handoff":
                previous = args.study.resolve() if args.replay else None
                plan = verify(previous)["plan"] if previous else compile_plan(args.study, registry)
                data = handoff(plan, args.output, registry, frozen_from=previous)
            elif command == "import-paper":
                data = registry.import_paper(args.method)
            elif command == "register":
                data = registry.register(args.extension, trust_local_code=args.trust_local_code)
            else:
                data = learn(args.study, args.replay, args.output, registry if args.register else None)
        print(json.dumps(data, ensure_ascii=True, indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"rde: {error}", file=sys.stderr)
        return 2
    return status


if __name__ == "__main__":
    raise SystemExit(main())
