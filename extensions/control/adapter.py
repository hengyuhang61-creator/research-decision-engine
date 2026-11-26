"""Run the Lorenz decision branch in installed MATLAB and Simulink."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def main(request_path: str) -> None:
    request = Path(request_path).resolve(strict=True)
    source = Path(__file__).resolve().parent
    payload = json.loads(request.read_text(encoding="utf-8-sig"))
    matlab = payload.get("executables", {}).get("matlab") or os.environ.get("RDE_MATLAB") or shutil.which("matlab")
    if matlab is None:
        raise SystemExit("MATLAB is required and must be on PATH (with Simulink licensed).")
    decision = payload["decisions"]
    if decision["solver"] not in {"ode1", "ode2", "ode4"}:
        raise SystemExit("solver must be ode1, ode2, or ode4")
    if type(decision["steps"]) is not int or not 50 <= decision["steps"] <= 8000:
        raise SystemExit("steps must be an integer from 50 through 8000")

    for filename in ("rde_lorenz.m", "benchmark.json", "lorenz-table1.csv"):
        shutil.copyfile(source / filename, filename)
    environment = os.environ | {
        "RDE_CONTROL_REQUEST": str(request),
        "RDE_CONTROL_BRANCH": str(Path.cwd()),
    }
    command = [matlab]
    if os.name == "nt":
        command.append("-wait")
    command += [
        "-logfile", str(Path.cwd() / "matlab-native.log"),
        "-batch", "cd(getenv('RDE_CONTROL_BRANCH')); rde_lorenz(getenv('RDE_CONTROL_REQUEST'));",
    ]
    timeout = max(1, int(payload.get("timeout_seconds", 300)) - 2)
    process = subprocess.run(command, check=False, timeout=timeout, env=environment,
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    sys.stdout.buffer.write(process.stdout)
    if process.returncode:
        raise SystemExit(f"MATLAB exited {process.returncode}. Inspect the native log and adapter output.")
    for filename in ("result.json", "rde_lorenz_benchmark.slx", "trajectory.csv", "trajectory.mat", "lorenz.fig", "lorenz.png"):
        if not Path(filename).is_file() or Path(filename).stat().st_size == 0:
            raise RuntimeError(f"MATLAB exited without writing {filename}")


if __name__ == "__main__":
    main(sys.argv[1])
