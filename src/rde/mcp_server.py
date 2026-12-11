"""Model Context Protocol entry point using the official Python SDK."""
from importlib.metadata import PackageNotFoundError, version
import os
from pathlib import Path

from .cli import _summary
from .engine import compare, replay, run, verify
from .io import read, validate, write
from .registry import Registry
from .specification import compile_plan
from .task import plan_task
from .routes import find_routes
from .workflow import run_workflow, verify_workflow


def create_server(workspace, registry=None):
    from mcp.server.fastmcp import FastMCP
    from mcp.types import ToolAnnotations

    root = Path(workspace).resolve(strict=True)
    try:
        build = version("rde-science")
    except PackageNotFoundError:
        build = "source checkout"
    server = FastMCP("Research Decision Engine", instructions=(
        f"RDE {build}. "
        "Find paper passages, research standards and evidence for manuscript revisions. "
        "Discover available scientific methods before executing a calculation or producing an editable figure. "
        "Some operations require configured reference data or an installed scientific backend. "
        "Use workspace-relative paths and a fresh destination for each run. Adapters are locally trusted by the host."))
    read_only = ToolAnnotations(readOnlyHint=True)

    def location(relative):
        path = Path(relative)
        resolved = (root / path).resolve()
        if path.is_absolute() or not resolved.is_relative_to(root) or resolved == root:
            raise ValueError("Use a path inside the RDE MCP workspace")
        return resolved

    def reference_location(relative, setting):
        if relative:
            return location(relative)
        configured = os.environ.get(setting)
        if not configured:
            raise ValueError(f"No default source configured in {setting}. Supply a workspace-relative path.")
        return Path(configured).resolve(strict=True)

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

    @server.tool(annotations=read_only)
    def compare_manuscript_claims(before: str, after: str) -> dict:
        """Find reversed, withdrawn or redefined numerical conclusions after a rerun.

        Two workspace-relative JSON files map claim IDs to estimate and reference
        (numbers in one unit), unit, comparison, method and source (strings).
        Returns old/new sentences, changed fields and review flags per ID.
        Descriptive only. No inference about significance or unbound prose.
        """
        from .claims import compare_claims

        return compare_claims(read(location(before)), read(location(after)))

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

    @server.tool(annotations=read_only)
    def discover(operation: str = "", domain: str = "", method: str = "",
                 question: str = "", input_types: list[str] | None = None) -> list[dict]:
        """Find installed scientific methods by question, operation, domain or input type.

        Read the reported environment requirements before choosing an operation.
        """
        query = {key: value for key, value in locals().items() if key != "question" and value}
        return Registry(registry).discover(query, question=question)

    @server.tool()
    def search_papers(question: str, providers: list[str] | None = None, limit: int = 6) -> dict:
        """Search public literature indexes for research sources and locators."""
        from .knowledge import search_literature
        return search_literature(question, providers=tuple(providers or ["crossref", "arxiv"]), limit=limit)

    @server.tool()
    def acquire_paper_evidence(identifier: str, output: str, full_text: bool = True,
                               provider: str | None = None) -> dict:
        """Acquire a DOI or arXiv paper from public providers and save its evidence."""
        from .knowledge import acquire_paper
        target = location(output)
        if target.exists():
            raise ValueError("Choose a new paper evidence path")
        paper = acquire_paper(identifier, full_text=full_text, provider=provider)
        write(target, paper)
        return {"paper": target.relative_to(root).as_posix(), "metadata": paper.get("metadata", {}),
                "available_sections": len(paper.get("sections", []))}

    @server.tool()
    def check_paper_method(paper: str, mapping: dict, output: str) -> dict:
        """Check a structured method mapping against acquired paper evidence."""
        from .knowledge import paper_to_method
        result = paper_to_method(read(location(paper)), mapping)
        target = location(output)
        target.mkdir(parents=True, exist_ok=False)
        write(target / "method.json", result["method"])
        write(target / "evidence.json", result["evidence"])
        return result

    @server.tool()
    def inspect_decision_policy(method: str, context: dict | None = None) -> dict:
        """Inspect an active verified strategy and any suggestion for this scientific context."""
        from .evolution import active_policy, policy_hint
        local_registry = Registry(registry)
        return {"policy": active_policy(local_registry, method),
                "hint": policy_hint(local_registry, method, context) if context is not None else None}

    @server.tool()
    def route_artifacts(inputs: list[str], targets: list[str], max_steps: int = 4) -> dict:
        """Find available capabilities in the order needed to produce the requested artifacts."""
        return find_routes(Registry(registry), inputs, targets, max_steps=max_steps)

    def workflow_files(source, definition):
        validate("workflow", definition)
        for step in definition["steps"]:
            for recipe in (step["study"], *step.get("fallbacks", [])):
                plan_location((source.parent / recipe).relative_to(root))

    @server.tool()
    def prepare_workflow(definition: dict, output: str) -> dict:
        """Save a new typed workflow. Each step refers to an existing workspace study."""
        source = location(output)
        workflow_files(source, definition)
        with source.open("x", encoding="utf-8") as stream:
            import json
            json.dump(definition, stream, ensure_ascii=False, allow_nan=False, indent=2)
        return {"workflow": source.relative_to(root).as_posix()}

    @server.tool()
    def execute_workflow(definition: str, output: str, resume: bool = False) -> dict:
        """Run an existing workspace workflow with checked artifact bindings."""
        source = location(definition)
        workflow_files(source, read(source))
        return run_workflow(source, location(output), Registry(registry), resume=resume)

    @server.tool()
    def check_workflow(workflow: str) -> dict:
        """Validate the workflow checkpoint and all finalized scientific attempts."""
        return verify_workflow(location(workflow))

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


    @server.tool()
    def atlas_status(corpus: str) -> dict:
        """Read corpus counts and resumable acquisition status from the local workspace."""
        from .paper_corpus import corpus_status
        return corpus_status(location(corpus))

    @server.tool()
    def atlas_paper_evidence(corpus: str, key: str, output: str) -> dict:
        """Prepare local, hash-verified source passages for check_paper_method."""
        from .paper_corpus import corpus_paper
        target = location(output)
        if target.exists():
            raise ValueError("Choose a new paper evidence path")
        result = corpus_paper(location(corpus), key)
        write(target, result)
        return {"paper": target.relative_to(root).as_posix(),
                "sections": len(result["sections"]), "sha256": result["full_text"]["sha256"]}

    @server.tool()
    def atlas_parameters(config: dict | None = None, infer_method: bool = False) -> dict:
        """Return the decision registry or map a configuration to RDS and publication settings."""
        from .paper_decision import map_decisions, parameter_registry
        if config is None:
            return parameter_registry()
        config = config | {"inputs": {key: item | {"path": str(location(item["path"]).resolve(strict=True))}
                                     for key, item in config.get("inputs", {}).items()}}
        return map_decisions(config, Registry(registry) if infer_method else None)

    @server.tool()
    def atlas_verify_paper(output: str) -> dict:
        """Reopen and verify a local full paper and its artifact inventory."""
        from .paper_output import verify_paper
        return verify_paper(location(output))

    @server.tool()
    def research_standards(parameter: str | None = None, study: str | None = None) -> dict:
        """Inspect typed standards, source observations and optional verified run measurements."""
        from .research_standards import parameter_catalog, standard_observations
        catalog = parameter_catalog()
        if parameter or study:
            return {"parameter": catalog["parameters"].get(parameter),
                    **standard_observations(parameter, location(study) if study else None)}
        return catalog

    @server.tool(annotations=read_only)
    def paper_atlas_summary(index: str = "") -> dict:
        """Summarize a workspace Atlas or the host's configured Atlas. Exclude private records."""
        from .paper_atlas import atlas_summary
        return atlas_summary(reference_location(index, "RDE_PAPER_ATLAS"))

    @server.tool(annotations=read_only)
    def search_paper_atlas(query: str, index: str = "", discipline: str | None = None, limit: int = 8) -> list[dict]:
        """Find public Atlas records by title or search term without returning private documents."""
        from .paper_atlas import atlas_records
        return atlas_records(reference_location(index, "RDE_PAPER_ATLAS"), search=query,
                             discipline=discipline, limit=limit)

    @server.tool(annotations=read_only)
    def paper_atlas_reference(index: str = "", feature: str = "", discipline: str | None = None,
                              work_type: str | None = None, material: str | None = None) -> dict:
        """Query a public, deduplicated Atlas 2 reference cohort."""
        from .paper_atlas import atlas_reference
        return atlas_reference(reference_location(index, "RDE_PAPER_ATLAS"), feature,
                               discipline=discipline, work_type=work_type, material=material)

    @server.tool(annotations=read_only)
    def paper_depth_evidence(key: str, index: str = "", profile: str | None = None, review: str | None = None) -> dict:
        """Extract source-located observations and abstentions from a public Atlas record."""
        from .paper_depth import analyze_paper
        return analyze_paper(reference_location(index, "RDE_PAPER_ATLAS"), key, profile=profile,
                             review=location(review) if review else None)

    @server.tool(annotations=read_only)
    def journal_profiles(profile: str | None = None) -> list[dict] | dict:
        """Inspect source-linked publication profiles and supported output formats."""
        from .publication import journal_profile, list_journals
        return journal_profile(profile) if profile else list_journals()

    @server.tool()
    def publish_study_manuscript(manuscript: str, output: str, profile: str = "research-report",
                                 formats: list[str] | None = None, native_latex: bool = False) -> dict:
        """Publish a structured manuscript. Its assets must stay under the manuscript directory."""
        from .publication import publish_manuscript
        document = location(manuscript)
        return publish_manuscript(read(document), location(output), asset_root=document.parent,
                                  profile=profile, formats=formats, native_latex=native_latex)

    @server.tool()
    def verify_study_publication(output: str) -> dict:
        """Verify scientific content and publication artifact hashes."""
        from .publication import verify_publication
        return verify_publication(location(output))

    @server.tool()
    def measure_writing(sections: dict, policy: dict | None = None, discipline: str = "unspecified",
                        article_type: str = "unspecified", venue: str = "unspecified") -> dict:
        """Measure writing by section, or choose evidence-bound prose under a declared policy."""
        from .writing_atlas import analyze_writing, control_writing
        context = {"discipline": discipline, "article_type": article_type, "venue": venue}
        if policy is None:
            return analyze_writing(sections, **context)
        return control_writing(sections, policy, **context)

    @server.tool()
    def writing_policy(config: dict | None = None) -> dict:
        """Read writing controls or expand the measurable targets for a selected preset."""
        from .writing_standards import resolve_writing_policy, writing_catalog
        return writing_catalog() if config is None else resolve_writing_policy(config)

    @server.tool(annotations=read_only)
    def writing_reference(reference: str = "", section: str = "", metric: str | None = None,
                          discipline: str | None = None, venue: str | None = None,
                          source_format: str = "jats", article_type: str | None = None) -> dict:
        """Read an exact public writing cohort from a workspace file or the host's configured reference."""
        from .writing_calibration import lookup_writing_reference
        return lookup_writing_reference(reference_location(reference, "RDE_WRITING_REFERENCE"), section,
                                        metric=metric, discipline=discipline, venue=venue,
                                        source_format=source_format, article_type=article_type)

    @server.tool()
    def assess_numerical_evidence(configuration: dict, study: str, branches: list[str] | None = None,
                                  replay: str | None = None) -> dict:
        """Read a verified study and apply declared measurement and reproducibility requirements."""
        from .decision_evidence import evaluate_evidence_policy
        return evaluate_evidence_policy(configuration, location(study), branches=branches or (),
                                        replay=location(replay) if replay else None)

    @server.tool(annotations=read_only)
    def prepare_scientific_writing(request: str, evidence: list[dict] | None = None,
                                   strategies: list[str] | None = None, discipline: str | None = None) -> dict:
        """Select research strategies and paper practices, and return host-ready writing messages."""
        from .scientific_writing import writing_brief, writing_messages

        brief = writing_brief(request, evidence=evidence or (), strategies=strategies, discipline=discipline)
        return brief | {"messages": writing_messages(brief)}

    @server.tool(annotations=read_only)
    def search_scientific_cases(query: str = "", strategy: str | None = None,
                                discipline: str | None = None, limit: int = 4) -> list[dict]:
        """Find reviewed scientific practices, original-source URLs and section or figure locators."""
        from .scientific_writing import search_scientific_cases as search
        return search(query, strategy=strategy, discipline=discipline, limit=limit)

    @server.tool()
    def generate_evidence_manuscript(ledger: str, configuration: dict, output: str, seed: int = 42) -> dict:
        """Run the host-configured local writing model and return evidence-gate results."""
        from .study_writing import generate_manuscript
        endpoint = os.environ.get("RDE_WRITING_ENDPOINT")
        model = os.environ.get("RDE_WRITING_MODEL")
        if not endpoint or not model:
            raise ValueError("Host must configure a local writing endpoint and model")
        source = location(ledger)
        report = generate_manuscript(read(source), configuration, location(output), endpoint=endpoint,
                                     model=model, seed=seed, asset_root=source.parent)
        return {key: report[key] for key in ("status", "study_sha256", "ledger_sha256", "failures")}

    @server.tool()
    def render_scientific_figure(specification: dict, data: dict, output: str,
                                 backend: str = "matplotlib") -> dict:
        """Generate a native-tool scientific figure with data binding and readback."""
        if backend == "matlab":
            from .figure_matlab import prepare_matlab_figure
            prepare_matlab_figure(specification, data, location(output))
            return {"status": "prepared", "native_entry": "rde_render_figure", "directory": output}
        if backend != "matplotlib":
            raise ValueError("Choose matplotlib or matlab")
        from .figure_atlas import render_figure
        return render_figure(specification, data, location(output))

    @server.tool()
    def render_mathematical_object(specification: dict, output: str) -> dict:
        """Generate editable equation formats and report dimensional and symbolic checks."""
        from .math_objects import render_equation
        return render_equation(specification, location(output))


    @server.tool(annotations=read_only)
    def academic_standards(task_type: str | None = None) -> dict:
        """Read scoped institutional requirements, observed practice, rubrics and verified methods."""
        from .academic import academic_standards as academic_catalog

        atlas = academic_catalog()
        if task_type:
            atlas["records"] = [row for row in atlas["records"] if task_type in row["scope"]["task_types"]]
        return atlas


    @server.tool(annotations=read_only)
    def plan_academic_request(request: str, materials: str | None = None,
                              identifier: str = "academic-request") -> dict:
        """Plan from natural language and a workspace-relative folder of candidate materials."""
        from .academic import resolve_academic_task
        from .academic_request import academic_request

        task = academic_request(request, identifier=identifier, materials=location(materials) if materials else None)
        return {"task": task, "plan": resolve_academic_task(task, registry=Registry(registry), root=root)}

    @server.tool()
    def inspect_academic_impact(evidence: str) -> dict:
        """Find stale inputs, outputs and claims in a workspace-relative academic evidence ledger."""
        from .academic_evidence import inspect_impact

        return inspect_impact(read(location(evidence)), root)


    @server.tool(annotations=read_only)
    def plan_academic_task(task: dict, inventory: dict | None = None, evidence: str | None = None,
                           artifact_root: str | None = None, atlas: str | None = None) -> dict:
        """Resolve academic task types, official defaults, external options and evidence gaps.

        Pass an academic-task object and optionally the host's MCP tools/list or Agent Skills
        metadata in a capability inventory. Evidence paths are workspace-relative.
        """
        from .academic import resolve_academic_task

        return resolve_academic_task(
            task, registry=Registry(registry), inventory=inventory,
            atlas=read(location(atlas)) if atlas else None,
            ledger=read(location(evidence)) if evidence else None,
            root=location(artifact_root) if artifact_root else root,
        )

    return server


def main():
    workspace = os.environ.get("RDE_MCP_WORKSPACE")
    if not workspace:
        raise SystemExit("Set RDE_MCP_WORKSPACE to a dedicated research directory")
    create_server(workspace).run(transport="stdio")


if __name__ == "__main__":
    main()
