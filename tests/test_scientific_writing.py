import pytest
import json

from rde.cli import main
from rde.scientific_writing import draft_scientific_writing, writing_brief


def test_writing_routes_scoped_cases_and_respects_explicit_priorities():
    brief = writing_brief("SWBLI 论文，优先物理机制、数值证据和图注")
    assert list(brief["strategies"]) == ["explain", "computation", "argument", "figures"]
    assert brief["cases"][0]["id"] == "friedlander-matched-observables"
    explicit = writing_brief("Explain the mechanism", strategies=["predict", "theory"])
    assert list(explicit["strategies"]) == ["predict", "theory"]
    assert writing_brief("Improve prediction", include_cases=False)["cases"] == []
    with pytest.raises(ValueError, match="Unknown scientific strategies"):
        writing_brief("Study design", strategies=["unknown"])


def test_free_draft_keeps_quantities_and_reports_advisory(monkeypatch):
    evidence = [{"id": "test", "kind": "computed", "locator": "metrics.json", "content": "Error was 3.5 dB."}]
    brief = writing_brief("Write the results", evidence=evidence)
    raw = "<think>\n\n</think>\nError was 3.5 dB for this set [evidence:test]. Check [evidence:absent]."
    reply = {"choices": [{"message": {"content": raw}, "finish_reason": "stop"}]}
    monkeypatch.setattr("rde.scientific_writing._post_chat", lambda endpoint, body: (reply, 1))
    result = draft_scientific_writing(brief, endpoint="http://127.0.0.1:4000/v1/chat/completions", model="model")
    assert result["status"] == "DRAFT"
    assert result["draft"].startswith("Error was 3.5 dB")
    assert result["advisory"]["unknown"] == ["absent"]
    assert result["advisory"]["referenced"] == ["test"]
    assert result["model_response"] == reply
    with pytest.raises(ValueError, match="local HTTP"):
        draft_scientific_writing(brief, endpoint="http://192.0.2.1:4000/v1/chat/completions", model="model")


def test_case_search_uses_the_real_cli_output(capsys):
    assert main(["writing", "cases", "result lineage", "--strategy", "reproduction"]) == 0
    response = json.loads(capsys.readouterr().out)
    assert [case["id"] for case in response["cases"]] == ["sandve-result-lineage"]
