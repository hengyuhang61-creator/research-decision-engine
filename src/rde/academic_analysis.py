"""Capture and verify the evidence from an explicitly approved local Python analysis."""
import math
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from .io import digest, inside, inventory, read, valid_id, write


def measurements(path):
    """Read typed measurements emitted by the analysis's metrics.json."""
    data = read(path).get("metrics")
    if not isinstance(data, dict) or not data:
        raise ValueError("metrics.json must contain a nonempty metrics object")
    for key, item in data.items():
        valid_id(key)
        if (not isinstance(item, dict) or type(item.get("value")) not in (int, float)
                or not -math.inf < item["value"] < math.inf
                or any(not isinstance(item.get(field), str) or not item[field].strip()
                       for field in ("unit", "statistic"))):
            raise ValueError(f"{key}: expected finite value, unit and statistic in metrics.json")
    return data


def run_analysis(root, script, inputs, output, *, arguments=(), timeout=30):
    """Run reviewed Python code against copies. The process has the caller's permissions."""
    root = Path(root).resolve(strict=True)
    output = Path(output).resolve()
    if output.exists() or not output.is_relative_to(root) or output == root:
        raise ValueError("Choose a new analysis output directory inside the evidence root")
    if not 1 <= timeout <= 600:
        raise ValueError("Analysis timeout must be 1 to 600 seconds")
    source = inside(root, script)
    if source.suffix.lower() != ".py":
        raise ValueError("An analysis requires a reviewed Python script")
    files = [inside(root, item) for item in inputs]
    if not files or len({file.name.casefold() for file in files}) != len(files) or source in files:
        raise ValueError("Declare input files with unique basenames, separate from the script")
    digests = {file.relative_to(root).as_posix(): digest(file) for file in [source, *files]}
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".rde-analysis-") as directory:
        work = Path(directory) / "run"
        snapshots = work / "inputs"
        snapshots.mkdir(parents=True)
        entry = work / "analysis.py"
        shutil.copyfile(source, entry)
        for file in files:
            shutil.copyfile(file, snapshots / file.name)
        copied = [entry, *(snapshots / file.name for file in files)]
        if [digest(file) for file in copied] != list(digests.values()):
            raise ValueError("Input changed during analysis setup")
        status, error = "failed", None
        try:
            process = subprocess.run([sys.executable, str(entry), *arguments, str(snapshots)],
                                     cwd=work, timeout=timeout, capture_output=True)
        except subprocess.TimeoutExpired as exc:
            stdout, stderr, code = exc.stdout or b"", exc.stderr or b"", None
            error = f"Analysis exceeded {timeout} seconds"
        else:
            stdout, stderr, code = process.stdout, process.stderr, process.returncode
            if code:
                error = f"Analysis exited {code}"
            else:
                try:
                    measurements(work / "metrics.json")
                    if [digest(file) for file in copied] != list(digests.values()):
                        raise ValueError("Analysis modified a staged input")
                    if any(digest(inside(root, name)) != value for name, value in digests.items()):
                        raise ValueError("Source input changed during analysis")
                except (OSError, ValueError, AttributeError) as exc:
                    error = str(exc)
                else:
                    status = "completed"
        (work / "stdout.txt").write_bytes(stdout)
        (work / "stderr.txt").write_bytes(stderr)
        manifest = {"schema_version": 1, "status": status, "exit": code, "error": error,
                    "python": platform.python_version(), "arguments": list(arguments), "timeout": timeout,
                    "script": source.relative_to(root).as_posix(), "source_files": digests,
                    "input_files": [file.relative_to(root).as_posix() for file in files],
                    "files": inventory(work, excluded=("analysis-manifest.json",))}
        write(work / "analysis-manifest.json", manifest)
        if output.exists():
            raise FileExistsError(f"Analysis output already exists: {output}")
        work.rename(output)
    return manifest


def verify_analysis(root, manifest):
    """Reopen an executed result and check inputs, snapshots and outputs."""
    manifest = Path(manifest)
    data = read(manifest)
    if data.get("schema_version") != 1 or data.get("status") != "completed" or data.get("exit") != 0:
        raise ValueError("Analysis receipt does not record completed execution")
    if inventory(manifest.parent, excluded=(manifest.name,)) != data["files"]:
        raise ValueError("Analysis output or snapshot hash changed")
    for name, expected in data["source_files"].items():
        if digest(inside(root, name)) != expected:
            raise ValueError(f"Analysis input changed: {name}")
    snapshots = {data["script"]: "analysis.py"} | {
        name: f"inputs/{Path(name).name}" for name in data["input_files"]}
    if set(snapshots) != data["source_files"].keys() or any(
            data["files"].get(path) != data["source_files"][name] for name, path in snapshots.items()):
        raise ValueError("Analysis snapshots do not match declared inputs")
    return data
