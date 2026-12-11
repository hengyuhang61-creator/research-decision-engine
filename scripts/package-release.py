"""Package the Python build, standalone Skill and MCP bundle for GitHub Releases."""

import json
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

bundle = dist / f"rde-science-{version}.mcpb"
repository = project["urls"]["Repository"]
homepage = project["urls"]["Documentation"]
mcp_args = [arg for dependency in project["optional-dependencies"]["mcp"] for arg in ("--with", dependency)]
server = {
    "manifest_version": "0.4",
    "name": "rde-science",
    "display_name": "Research Decision Engine",
    "version": version,
    "description": "Check manuscript claims after data changes, find paper evidence and export editable reports.",
    "author": {"name": "Research Decision Engine contributors", "url": repository},
    "homepage": homepage,
    "license": "MIT",
    "compatibility": {"platforms": ["darwin", "linux", "win32"], "runtimes": {"python": ">=3.11"}},
    "user_config": {
        "research_workspace": {
            "type": "directory",
            "title": "Research workspace",
            "description": "Dedicated directory for RDE research inputs and outputs.",
            "required": True,
        },
    },
    "server": {
        "type": "uv",
        "entry_point": wheel.name,
        "mcp_config": {
            "command": "uv",
            "args": [
                "run", "--no-project", "--with", "${__dirname}/" + wheel.name,
                *mcp_args,
                "rde-mcp",
            ],
            "env": {"RDE_MCP_WORKSPACE": "${user_config.research_workspace}"},
        },
    },
}
with ZipFile(bundle, "w", compression=ZIP_DEFLATED) as output:
    output.writestr("manifest.json", json.dumps(server, indent=2) + "\n")
    output.write(wheel, wheel.name)
    output.write(ROOT / "LICENSE", "LICENSE")

metadata = dist / "server.json"
metadata.write_text(json.dumps({
    "$schema": "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json",
    "name": "io.github.hengyuhang61-creator/research-decision-engine",
    "title": "Research Decision Engine",
    "description": "Check manuscript claims after data changes, find paper evidence and export editable reports.",
    "repository": {"url": repository, "source": "github"},
    "websiteUrl": homepage,
    "version": version,
    "packages": [{
        "registryType": "mcpb",
        "identifier": f"{repository}/releases/download/v{version}/{bundle.name}",
        "fileSha256": sha256(bundle.read_bytes()).hexdigest(),
        "transport": {"type": "stdio"},
    }],
}, indent=2) + "\n", encoding="utf-8")


with (dist / "SHA256SUMS.txt").open("w", encoding="ascii", newline="\n") as manifest:
    for path in (wheel, sdist, archive, bundle, metadata):
        manifest.write(f"{sha256(path.read_bytes()).hexdigest()}  {path.name}\n")
