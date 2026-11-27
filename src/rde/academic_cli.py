"""CLI for the academic task protocol."""
from pathlib import Path

from .academic import academic_standards, resolve_academic_task
from .io import read, write
from .registry import Registry


def add_commands(commands):
    academic = commands.add_parser("academic", help="Resolve academic standards, capabilities and an evidence-gated path")
    actions = academic.add_subparsers(dest="academic_action", required=True)
    atlas = actions.add_parser("atlas", help="List source-scoped academic standards and observations")
    atlas.add_argument("--type", dest="task_type")
    plan = actions.add_parser("plan", help="Resolve an academic task and optionally check accumulated evidence")
    plan.add_argument("task", type=Path)
    plan.add_argument("--inventory", type=Path)
    plan.add_argument("--atlas", type=Path, help="Additional reviewed standards records")
    plan.add_argument("--evidence", type=Path)
    plan.add_argument("--root", type=Path, help="Root of the hashed evidence artifacts")
    plan.add_argument("--out", type=Path)


def execute(args):
    if args.academic_action == "atlas":
        catalog = academic_standards()
        if args.task_type:
            catalog["records"] = [row for row in catalog["records"] if args.task_type in row["scope"]["task_types"]]
        return catalog
    evidence = read(args.evidence) if args.evidence else None
    root = args.root or (args.evidence or args.task).resolve().parent
    result = resolve_academic_task(
        read(args.task), registry=Registry(args.registry), inventory=read(args.inventory) if args.inventory else None,
        atlas=read(args.atlas) if args.atlas else None, ledger=evidence, root=root,
    )
    if args.out:
        if args.out.exists():
            raise ValueError("Choose a new academic plan destination")
        write(args.out, result)
    return result
