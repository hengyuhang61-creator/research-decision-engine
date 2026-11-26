"""Wrap the original published SolverFails replay as an RDE science adapter."""
import json
import platform
import shutil
import sys
from pathlib import Path

from outlet_traction_witness import replay


def main():
    request = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    gate = request["decisions"]["gate"]
    source = Path(__file__).with_name("outlet-traction.csv")
    record = replay(source)
    field = {"mass_only": "mass_only_accepts",
             "mass_and_momentum": "mass_and_local_balance_accept"}[gate]
    outputs = record["results"]
    accepted = sum(item[field] for item in outputs.values())
    false_acceptances = sum(item[field] and not item["mass_and_local_balance_accept"]
                            for item in outputs.values())
    shutil.copyfile(source, "outlet-traction.csv")
    Path("outlet-replay.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    result = {
        "metrics": {"accepted_count": accepted, "known_false_acceptances": false_acceptances,
                    "pressure_case_outlet_rate": outputs["pressure"]["min_transverse_rate_kg_m2_s2"]},
        "scientific_status": "archived_native_numerical_witness",
        "software": [{"name": "Python", "version": platform.python_version()}],
        "findings": [f"{gate} accepted {accepted} native cases, including {false_acceptances} "
                     "known balance failures."],
        "limitations": ["This is a replay of a single manufactured shear-state failure and two controls."],
        "evidence": {"known_false_acceptances": ["outlet-replay.json", "outlet-traction.csv"]},
    }
    Path("result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
