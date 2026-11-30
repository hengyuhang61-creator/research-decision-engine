from rde.academic_analysis import run_analysis, verify_analysis
from rde.academic_evidence import inspect_evidence, inspect_impact, task_fingerprint
from rde.cli import main
from rde.io import digest
from rde.publication import publish_manuscript, verify_publication

import json
import pytest


def test_plain_language_and_profiles(tmp_path, capsys):
    (tmp_path / "study.csv").write_text("x\n0\n", encoding="utf-8")
    result = main(["academic", "plan", "--request", "请按这组数据撰写 SCI 论文",
                   "--materials", str(tmp_path), "--task-out", str(tmp_path / "task.json")])
    plan = json.loads(capsys.readouterr().out)
    assert result == 0
    assert plan["task_type"]["id"] == "journal_research_article"
    assert json.loads((tmp_path / "task.json").read_text(encoding="utf-8"))["available_inputs"][0]["kind"] == "dataset"
    assert main(["publication", "profiles"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["layout"]


def test_native_measurements_and_impact(tmp_path):
    data = tmp_path / "samples.txt"
    data.write_text("1.23456", encoding="utf-8")
    script = tmp_path / "compute.py"
    script.write_text(
        "import json, sys\nfrom pathlib import Path\n"
        "value = float((Path(sys.argv[1]) / 'samples.txt').read_text())\n"
        "Path('metrics.json').write_text(json.dumps({'metrics': {'mean':"
        " {'value': value, 'unit': 'm', 'statistic': 'sample mean'}}}))\n", encoding="utf-8")
    run = tmp_path / "run"
    manifest = run / "analysis-manifest.json"
    assert run_analysis(tmp_path, "compute.py", ["samples.txt"], run)["status"] == "completed"
    assert verify_analysis(tmp_path, manifest)["exit"] == 0
    task = {"schema_version": 1, "id": "local-study", "request": "Check measurement evidence"}
    analysis = {
        "id": "analysis", "stage": "analysis", "kind": "data_analysis", "status": "completed",
        "summary": "run", "artifact": {"path": "run/analysis-manifest.json", "sha256": digest(manifest)},
        "validator": "rde_analysis", "inputs": ["data"], "checks": ["Read native output"],
        "software": {"name": "Python", "version": "3.12", "parameters": {"quantity": "length"}},
    }
    claim = {
        "id": "mean-length", "kind": "computed_result", "statement": "The mean was {value} {unit}.",
        "evidence": ["analysis"], "measurement": {"receipt": "analysis", "metric": "mean",
        "value": 1.235, "unit": "m", "statistic": "sample mean", "decimals": 3},
    }
    ledger = {"schema_version": 1, "task_id": "local-study", "task_sha256": task_fingerprint(task),
              "receipts": [{"id": "data", "stage": "data", "kind": "dataset", "status": "completed",
                "summary": "source", "artifact": {"path": "samples.txt", "sha256": digest(data)}}, analysis],
              "claims": [claim]}
    assert inspect_evidence(task, ledger, tmp_path)["claims"][0]["statement"] == "The mean was 1.235 m."
    claim["measurement"]["unit"] = "s"
    with pytest.raises(ValueError, match="unit"):
        inspect_evidence(task, ledger, tmp_path)
    data.write_text("1.5", encoding="utf-8")
    result = inspect_impact(ledger, tmp_path)
    assert result["receipts"]["data"]["status"] == "stale"
    assert result["receipts"]["analysis"]["upstream"] == ["data"]
    assert result["claims"]["mean-length"]["status"] == "stale"


def test_fallback_retains_editable_equations_and_manifest(tmp_path, monkeypatch):
    monkeypatch.setattr("rde.publication.executable", lambda _: None)
    manuscript = {"schema_version": 1, "title": "Measurements", "abstract": "A bounded report.",
                  "study": {"id": "local-study"}, "sections": [{"id": "methods", "blocks": [
                      {"equation": r"\bar{x}=\frac{1}{n}\sum_i x_i"},
                      {"table": {"headers": ["Method", "Mean"], "rows": [["Original", 1.2]]}}]}]}
    path = tmp_path / "paper"
    result = publish_manuscript(manuscript, path, formats=["markdown"])
    assert verify_publication(path) == result
    assert r"\bar{x}" in (path / "paper.md").read_text(encoding="utf-8")
    assert "| Original | 1.2 |" in (path / "paper.md").read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="Pandoc"):
        publish_manuscript(manuscript, tmp_path / "word", formats=["docx"])
