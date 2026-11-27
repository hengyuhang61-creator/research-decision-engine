"""SDK for running and checking decision-driven research."""
from .engine import collect, compare, handoff, learn, replay, run, verify
from .registry import Registry
from .specification import compile_plan
from .routes import find_routes
from .workflow import run_workflow, verify_workflow

from .academic import academic_standards, resolve_academic_task
from .paper_corpus import acquire_corpus, profile_corpus, export_corpus
from .paper_decision import map_decisions
from .research_standards import parameter_catalog, standard_observations

__all__ = ["Registry", "compile_plan", "run", "verify", "compare", "replay", "handoff", "collect", "learn",
           "find_routes", "run_workflow", "verify_workflow",
           "acquire_corpus", "profile_corpus", "export_corpus", "map_decisions",
           "parameter_catalog", "standard_observations", "academic_standards", "resolve_academic_task"]
