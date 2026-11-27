"""Compare two claim scopes and a replay requirement on frozen native observations."""
import argparse
from pathlib import Path

from rde.decision_evidence import evaluate_evidence_policy
from rde.io import write


def compare(root):
    narrow = {"schema_version": 1, "tier": "measured",
              "claim": "The designated branch agrees with the certified residual sum of squares.",
              "gates": {"sse_relative_error": {"max": 1e-6}}}
    broader = narrow | {"tier": "source-linked",
                        "claim": "Residual sum of squares and every original-unit coefficient agree with certification.",
                        "gates": narrow["gates"] | {"max_coefficient_relative_error": {"max": 1e-6},
                                                     "rank": {"min": 7}}}
    repeated = broader | {"tier": "independently-replayed"}
    factor = root / "factorial"
    recovered = root / "recovery/steps/fit/attempt-002"
    reports = {
        "scaled_single_precision_sse": evaluate_evidence_policy(narrow, factor, branches=["b0004-r1"]),
        "scaled_single_precision_coefficients_and_sse": evaluate_evidence_policy(broader, factor, branches=["b0004-r1"]),
        "singular_branch_missing_observables": evaluate_evidence_policy(broader, factor, branches=["b0003-r1"]),
        "accepted_branch_no_replay": evaluate_evidence_policy(repeated, recovered),
        "accepted_branch_with_replay": evaluate_evidence_policy(repeated, recovered, replay=root / "verified-replay"),
    }
    expected = ["MET", "REJECTED", "INSUFFICIENT", "INSUFFICIENT", "MET"]
    if [row["status"] for row in reports.values()] != expected:
        raise ValueError("Observed assessment differs from the frozen contrast")
    return reports


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Choose a new evidence output")
    report = compare(args.source)
    write(args.output, report)
    print({key: row["status"] for key, row in report.items()})
