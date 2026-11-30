"""CLI for the academic task protocol."""
from pathlib import Path

from .academic import academic_standards, resolve_academic_task
from .academic_request import academic_request
from .io import read, write
from .registry import Registry


def add_commands(commands):
    academic = commands.add_parser("academic", help="Resolve academic standards, capabilities and an evidence-gated path")
    actions = academic.add_subparsers(dest="academic_action", required=True)
    atlas = actions.add_parser("atlas", help="List source-scoped academic standards and observations")
    atlas.add_argument("--type", dest="task_type")
    plan = actions.add_parser("plan", help="Plan from plain language or an academic task file")
    source = plan.add_mutually_exclusive_group(required=True)
    source.add_argument("task", type=Path, nargs="?")
    source.add_argument("--request", help="Research request in the user's words")
    plan.add_argument("--materials", type=Path, help="Directory of candidate papers, datasets and scripts")
    plan.add_argument("--id", default="academic-request", help="Identifier when planning from a request")
    plan.add_argument("--task-out", type=Path, help="Save the resolved request for subsequent evidence updates")
    plan.add_argument("--inventory", type=Path)
    plan.add_argument("--atlas", type=Path, help="Additional reviewed standards records")
    plan.add_argument("--evidence", type=Path)
    plan.add_argument("--root", type=Path, help="Root of the hashed evidence artifacts")
    plan.add_argument("--out", type=Path)
    analysis = actions.add_parser("run-analysis", help="Run an explicitly reviewed Python script against copied inputs")
    analysis.add_argument("script", help="Script path relative to the evidence root")
    analysis.add_argument("output", type=Path, help="Fresh output directory inside the evidence root")
    analysis.add_argument("--input", required=True, action="append", help="Input path relative to the evidence root")
    analysis.add_argument("--arg", action="append", default=[], help="Argument placed before the copied-input directory")
    analysis.add_argument("--root", type=Path, default=Path("."))
    analysis.add_argument("--timeout", type=int, default=30)
    impact = actions.add_parser("impact", help="Find stale artifacts and dependent claims")
    impact.add_argument("evidence", type=Path)
    impact.add_argument("--root", type=Path)


def execute(args):
    if args.academic_action == "atlas":
        catalog = academic_standards()
        if args.task_type:
            catalog["records"] = [row for row in catalog["records"] if args.task_type in row["scope"]["task_types"]]
        return catalog
    if args.academic_action == "run-analysis":
        from .academic_analysis import run_analysis

        return run_analysis(args.root, args.script, args.input, args.output,
                            arguments=args.arg, timeout=args.timeout)
    if args.academic_action == "impact":
        from .academic_evidence import inspect_impact

        return inspect_impact(read(args.evidence), args.root or args.evidence.resolve().parent)
    if args.task and args.materials:
        raise ValueError("--materials accompanies --request")
    task = read(args.task) if args.task else academic_request(args.request, identifier=args.id, materials=args.materials)
    evidence = read(args.evidence) if args.evidence else None
    base = args.evidence or args.task
    root = args.root or (base.resolve().parent if base else args.materials or Path.cwd())
    if args.out and args.task_out and args.out.resolve() == args.task_out.resolve():
        raise ValueError("Choose different destinations for the task and plan")
    for destination in (args.task_out, args.out):
        if destination and destination.exists():
            raise ValueError(f"Choose a new destination: {destination}")
    result = resolve_academic_task(
        task, registry=Registry(args.registry), inventory=read(args.inventory) if args.inventory else None,
        atlas=read(args.atlas) if args.atlas else None, ledger=evidence, root=root,
    )
    if args.task_out:
        write(args.task_out, task)
    if args.out:
        write(args.out, result)
    return result
