"""Build, inspect, and publish the example's result-bound excerpt."""
import sys
from pathlib import Path

from rde.academic_evidence import inspect_evidence, task_fingerprint
from rde.io import digest, read, write
from rde.publication import publish_manuscript, verify_publication

run = Path(sys.argv[1])
target = Path(sys.argv[2])
root = Path.cwd()
task = read("task.json")
observations = read(run / "metrics.json")

def artifact(path):
    return {"path":Path(path).as_posix(), "sha256":digest(Path(path))}

data = {"id":"data","stage":"data","kind":"dataset","status":"completed",
        "summary":"NIST Michelso data and certified header","artifact":artifact("Michelso.dat")}
analysis = {"id":"analysis","stage":"analysis","kind":"data_analysis","status":"completed",
            "summary":"File-order analysis of Michelso","artifact":artifact(run / "analysis-manifest.json"),
            "inputs":["data"],"validator":"rde_analysis","checks":["Compare with the NIST certifications."],
            "software":{"name":"Python","version":read(run / "analysis-manifest.json")["python"],
                        "parameters":{"order":"original file"}}}
claims = []
for key, row in observations["metrics"].items():
    result = row | {"metric":key,"receipt":"analysis","decimals":8,"value":float(f"{row['value']:.8f}")}
    claims.append({"id":key,"kind":"computed_result","evidence":["analysis"],"measurement":result,
                   "statement":row["statistic"] + " was {value} {unit}."})
ledger = {"schema_version":1,"task_id":task["id"],"task_sha256":task_fingerprint(task),
          "receipts":[data,analysis],"claims":claims}
checked = inspect_evidence(task,ledger,root)
prose = " ".join(claim["statement"] for claim in checked["claims"])
if observations["within_frozen_tolerances"]:
    prose += " All three calculations agreed with the independent certified values within the declared tolerances."
else:
    prose += " This input did not reproduce the independent certified values within the declared tolerances."
start = "The numeric records in the NIST file were processed in their stored order. The sample standard deviation uses divisor n−1."
scope = "The lag-one statistic describes adjacency in the archive. We make no inference about the measurement schedule or the modern vacuum value."
manuscript = {"schema_version":1,"title":"Certified statistics for the NIST Michelso dataset",
              "abstract":"The archived measurements were used to examine arithmetic fidelity and file-order dependence.",
              "study":{"id":task["id"],"analysis_sha256":analysis["artifact"]["sha256"]},"sections":[
                  {"id":"methods","blocks":[{"text":start},{"equation":
                      r"r_1=\frac{\sum_{i=1}^{n-1}(y_i-\bar{y})(y_{i+1}-\bar{y})}{\sum_{i=1}^{n}(y_i-\bar{y})^2}"}]},
                  {"id":"results","blocks":[{"text":prose},{"figure":{"path":(run/"figure.svg").as_posix(),
                      "caption":"Speed in air in stored observation order. The dashed line marks the sample mean."}}]},
                  {"id":"discussion","blocks":[{"text":scope}]}]}
formats = sys.argv[3:] or ["markdown"]
receipt = publish_manuscript(manuscript,target,formats=formats,asset_root=root)
assert verify_publication(target) == receipt
figure = {"id":"figure","stage":"figure","kind":"figure","status":"completed","summary":"File-order figure",
          "artifact":artifact(run/"figure.svg"),"inputs":["analysis"],"checks":["Self-contained vector output."],
          "software":{"name":"Matplotlib","version":__import__("matplotlib").__version__,"parameters":{"format":"svg"}}}
paper = {"id":"paper","stage":"layout","kind":"publication","status":"completed","summary":"Editable manuscript",
         "artifact":artifact(target/"publication-manifest.json"),"inputs":["analysis","figure"],
         "validator":"rde_publication","software":{"name":"RDE","version":"source checkout","parameters":{"formats":formats}}}
ledger["receipts"].extend([figure,paper])
inspect_evidence(task,ledger,root)
write(root/(target.name+"-evidence.json"),ledger)
