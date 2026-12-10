# RDE in Codex

## Writing Skill or full tools

For writing guidance alone, install the [standalone Scientific Writing Skill](scientific-writing.md#install-in-codex). It needs ordinary file access.

For the CLI, use a wheel from this repository's GitHub Releases or build one from the source checkout. Python 3.11+ is required. The public package index has a project under the old distribution name. Use a direct URL or a local wheel so the installer gets this RDE. For the v1.3.0 CLI and stdio server:

```sh
uv tool install "rde-science[mcp] @ https://github.com/hengyuhang61-creator/research-decision-engine/releases/download/v1.3.0/rde_science-1.3.0-py3-none-any.whl"
rde doctor
```

To add the scientific and paper dependencies from a matching local wheel:

```text
uv tool install "rde-science[mcp,science,atlas] @ <absolute v1.3.0 wheel path or URL>"
```

The [previous v1.2.0 release](https://github.com/hengyuhang61-creator/research-decision-engine/releases/tag/v1.2.0) has a separate wheel. Its feature set predates the standalone Scientific Writing entry. Version 1.3 changes the distribution name to `rde-science`. Its commands remain `rde` and `rde-mcp`, and Python code still imports `rde`. Install the new wheel in a fresh environment or uninstall the previous RDE wheel from its existing environment first. Confirm the old package through `python -m pip show research-decision-engine` and its recorded project URL before removing it; both distributions should not share one environment.

## Install from the MCP Registry

Use the [official MCP Registry entry](https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.hengyuhang61-creator%2Fresearch-decision-engine) to find the public GitHub release and bundle checksum. For a client that accepts MCP Bundles and supports the uv runtime, open the [v1.3.0 bundle](https://github.com/hengyuhang61-creator/research-decision-engine/releases/download/v1.3.0/rde-science-1.3.0.mcpb) in the client. Keep `uv` on the client's PATH and choose a dedicated research directory when prompted. The bundle supplies the same wheel as the GitHub release.

For a stdio client with no bundle support, install the public wheel above and configure the `rde-mcp` executable with `RDE_MCP_WORKSPACE` set to the absolute path of a dedicated research directory.

## Install or update the full Windows plugin

Run the installer from a source checkout using PowerShell 7, `uv`, and Codex on PATH.

```powershell
./scripts/install-codex.ps1 -InstallRoot <dedicated-install-directory>
```

The installer builds a wheel or accepts one from the same version with `-Wheel`. The plugin includes the Scientific Writing and general research Skills. It installs a dedicated Python environment under `runtime/<version>` and registers `research-decision-engine@rde-local` using Codex's plugin commands. Codex launches the plugin's contained Windows executable, which uses the installed Python environment. Keep that environment alongside the marketplace registration. Re-run the installer on a newer checkout to update. `-RemoveLegacyStandaloneMcp` removes the installation's own old `rde` entry if it points to the legacy runtime. A separate stdio client can use the CLI entry point under the installed runtime.

Choose `-PaperAtlas` with an existing directory containing `atlas2.sqlite` and `-WritingReference` with an existing Writing Atlas `reference.json` to enable local cohort and source lookup. RDE serves public Atlas records through this plugin. File-based MCP tools accept paths relative to the installer-created `codex-workspace`. Put project materials in a task directory under that workspace and start a new Codex chat there.

## Use it in a new Codex chat

A request such as “Use these PIV measurements and the source report to write Results and Discussion for the Mach 3 interaction and produce the figure” gives the host a question and deliverables. The Skill explains how to choose the comparison, read the original methods, check sample support, and carry the resulting calculation into editable files. Its references are available locally without the server.

- Ask for a paper case or cohort reference. `search_scientific_cases` returns exact source locations and a transferable technique. Use it to decide which sections, equations or figures to read.
- `search_paper_atlas` finds public records. Use a returned key with `paper_depth_evidence` for candidate methods and results, then check the original. `paper_atlas_reference` and `writing_reference` report cohort scope, source format and missing measurements.
- `render_scientific_figure` and `publish_study_manuscript` can produce editable research outputs when the host authorizes writes. Hosts can also use their own scientific tools. See [the runnable analysis and publication example](../examples/academic-michelso/README.md).

## Access and recovery

Read-only tool metadata lets the host distinguish lookups from operations that write files. Codex approval still applies. When it reports `MCP tool call requires approval, but approval policy is never`, use a new interactive Codex session with permission to approve the specific operation. Follow managed policy. If basic shell execution fails with a provisioning error, use `codex doctor` and the [Windows sandbox recovery guidance](https://developers.openai.com/codex/windows/windows-sandbox).

Use `codex plugin remove research-decision-engine@rde-local` to remove the plugin registration. Research files are outside the plugin cache. Keeping an earlier source revision and its matching wheel allows an installer rollback. The [standalone writing Skill](scientific-writing.md#install-in-codex) is available separately. The CLI can install either Skill from the wheel using `rde install-skill`.

GitHub distribution and directory submission have distinct requirements. The official desktop-only process requires organization allowlisting for local MCP submissions and a self-contained package prepared for review. [OpenAI desktop-only submission](https://developers.openai.com/plugins/deploy/desktop-only)
