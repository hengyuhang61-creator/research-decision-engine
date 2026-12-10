"""Package the Python build and standalone writing Skill for GitHub Releases."""

from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import tomllib

ROOT = Path(__file__).resolve().parent.parent
project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
version = project["version"]
distribution = project["name"].replace("-", "_")
dist = ROOT / "dist"

wheel = dist / f"{distribution}-{version}-py3-none-any.whl"
sdist = dist / f"{distribution}-{version}.tar.gz"
if not (wheel.is_file() and sdist.is_file()):
    raise SystemExit(f"Build the {project['name']} {version} wheel and sdist in dist first.")

skill = ROOT / "skills" / "rde-scientific-writing"
archive = dist / f"{skill.name}-{version}.zip"
with ZipFile(archive, "w", compression=ZIP_DEFLATED) as output:
    for path in sorted(skill.rglob("*.md")):
        output.write(path, path.relative_to(skill.parent).as_posix())
    output.write(ROOT / "LICENSE", f"{skill.name}/LICENSE")

with (dist / "SHA256SUMS.txt").open("w", encoding="ascii", newline="\n") as manifest:
    for path in (wheel, sdist, archive):
        manifest.write(f"{sha256(path.read_bytes()).hexdigest()}  {path.name}\n")
