"""Model Context Protocol entry point using the official Python SDK."""
import os
from pathlib import Path

from .cli import _summary
from .engine import compare, replay, run, verify
from .io import read, validate, write
from .registry import Registry
from .specification import compile_plan
from .task import plan_task


def create_server(workspace, registry=None):
    from mcp.server.fastmcp import FastMCP

    root = Path(workspace).resolve(strict=True)
    server = FastMCP("Research Decision Engine", instructions=(
        "Discover eligible scientific capabilities, read source-bound methods, and run decision studies. "
        "Use workspace-relative paths and a fresh destination for each run. Adapters are locally trusted by the host."))

    def location(relative):
        path = Path(relative)
        resolved = (root / path).resolve()
        if path.is_absolute() or not resolved.is_relative_to(root) or resolved == root:
            raise ValueError("Use a path inside the RDE MCP workspace")
        return resolved

    def plan_location(relative, stack=()):
        path = location(relative)
        if path in stack or len(stack) >= 32:
            raise ValueError("Specification inheritance cycle or depth limit")
        content = read(path)
        for item in content.get("inputs", {}).values():
            location((path.parent / item["path"]).relative_to(root))
        if content.get("extends"):
            parent = (path.parent / content["extends"]).relative_to(root)
            plan_location(parent, (*stack, path))
        return path

    @server.tool()
    def prepare_task(task: dict, specification: str) -> dict:
        """Save a new typed research task and resolve it without requiring a shell.

        Task object: schema_version=1, id, question, optional method, requirements
        (for example {"operation": "simulate"}), fixed decisions and design
        (for example {"kind": "factorial", "axes": {"parameter": [1, 2]}}).
        Return the resolved study path for run_study.
        """
        validate("rds", task)
        if task.get("extends"):
            raise ValueError("Use plan to compile an existing inherited specification")
        target = location(specification)
        if target.exists():
            raise ValueError("Choose a new specification path")
        for item in task.get("inputs", {}).values():
            location((target.parent / item["path"]).relative_to(root)).resolve(strict=True)
        if "method" in task:
            write(target, task)
            compiled = plan_task(target, Registry(registry))
        else:
            draft = target.with_name(target.name + ".task.json")
            if draft.exists():
                raise ValueError("Choose a new task path")
            write(draft, task)
            compiled = plan_task(draft, Registry(registry), target)
        return {"study": target.relative_to(root).as_posix(), "compiled": compiled}

    @server.tool()
    def discover(operation: str = "", domain: str = "", method: str = "",
                 question: str = "", input_types: list[str] | None = None) -> list[dict]:
        """List supported research operations and their environment readiness."""
        query = {key: value for key, value in locals().items() if key != "question" and value}
        return Registry(registry).discover(query, question=question)

    @server.tool()
    def inspect_method(method: str) -> dict:
        """Read a method's public source locators, decisions and verification requirements."""
        return Registry(registry).method(method)

    @server.tool()
    def plan(study: str, output: str = "") -> dict:
        """Resolve an existing task or study JSON into candidate branches."""
        return plan_task(plan_location(study), Registry(registry), location(output) if output else None)

    @server.tool()
    def run_study(study: str, output: str) -> dict:
        """Run a saved specification with a locally reviewed adapter."""
        reg = Registry(registry)
        return _summary(run(compile_plan(plan_location(study), reg), location(output), reg))

    @server.tool()
    def verify_study(study: str) -> dict:
        """Verify artifact identities and report branch execution status."""
        return _summary(verify(location(study))) | {"integrity": "verified"}

    @server.tool()
    def compare_study(study: str) -> dict:
        """Summarize qualified observations, Pareto choices and controlled contrasts."""
        return compare(location(study))

    @server.tool()
    def replay_study(study: str, output: str) -> dict:
        """Replay the same decisions, data and adapter bytes in a new directory."""
        return _summary(replay(location(study), location(output), Registry(registry)))

    return server


def main():
    workspace = os.environ.get("RDE_MCP_WORKSPACE")
    if not workspace:
        raise SystemExit("Set RDE_MCP_WORKSPACE to a dedicated research directory")
    create_server(workspace).run(transport="stdio")


if __name__ == "__main__":
    main()
