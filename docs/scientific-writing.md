# Scientific writing

RDE Scientific Writing is an [Agent Skill](../skills/rde-scientific-writing/SKILL.md) for drafting or editing real research material. It teaches the host how to find the scientific comparison, use a publication as a model for a specific writing move, tie claims to supporting evidence, and preserve the author's technical meaning. Open only the references relevant to the task.

## Install in Codex

From your research project, run `npx skills add hengyuhang61-creator/research-decision-engine --skill rde-scientific-writing --agent codex -y` to install the current source Skill. This route uses Node.js and Git. The folder and ZIP options below work without Node.js.

Copy `skills/rde-scientific-writing` from this checkout into your project's `.agents/skills/` directory. The resulting file path is `.agents/skills/rde-scientific-writing/SKILL.md`. Alternatively, extract the release's Skill archive into `.agents/skills/`. With PowerShell, from your research project:

```powershell
New-Item -ItemType Directory -Force .agents/skills | Out-Null
Copy-Item -Recurse '<RDE checkout>/skills/rde-scientific-writing' .agents/skills/
```

Start a new Codex chat in that project. Use `$rde-scientific-writing` or ask for a scientific draft or revision. Provide the passage and supporting study material. Add an earlier article for author style or the target journal when appropriate. For an update, replace only the installed `rde-scientific-writing` folder with the same folder from the chosen version.

Codex also supports user-level `~/.agents/skills/`. Claude Code documents project-level `.claude/skills/` and user-level `~/.claude/skills/`. The folder follows the Agent Skills format. Local smoke testing covers Codex. [Codex discovery](https://learn.chatgpt.com/docs/skills) · [Claude Code discovery](https://code.claude.com/docs/en/skills) · [Agent Skills format](https://agentskills.io/specification)

Try the [airfoil writing case](../examples/scientific-writing-airfoil/README.md). It includes the original request and initial draft, the observations used by the edit, and a figure with its underlying values.

## Add research tools on demand

From an installed 1.3-series wheel, `rde install-skill .agents/skills --skill rde-scientific-writing` installs the same writing Skill. The [full Codex plugin](codex.md) packages both Skills plus the optional MCP server. When the plugin already supplies the writing Skill, select that entry in the host.

Start with the research request and the evidence the reader should be able to trace. A predictive study calls for a meaningful baseline and a split that matches what will be unseen. A mechanism claim calls for discriminating observations. RDE suggests research purposes, methods, and presentation priorities, and a host can combine these.

| Interface | Purpose |
| --- | --- |
| `rde writing strategies` | Source-linked options, provisional defaults, and full-text case locators |
| `rde writing brief REQUEST --evidence evidence.json` | Inspect strategy selection, available tools, retrieved examples, and host model messages |
| `rde writing draft REQUEST --evidence evidence.json` | Generate free Markdown with the configured loopback model and retain exact request and response |
| `rde writing review-draft DRAFT.md evidence.json` | Check explicit evidence-pointer coverage |
| MCP `prepare_scientific_writing` | Use the same brief in a host model without requiring a local inference server |
| `rde writing generate` | Materialize author-frozen claims using the existing evidence-bound writing policy |

`brief` and `draft` accept repeated `--strategy` options in the requested order and `--discipline`. Automatic selection recognizes a scoped English and Chinese cue list. Fluid-dynamics cues select corresponding cases when the author did not supply a discipline. Case retrieval is over the reviewed case catalog packaged with RDE. Use Paper Atlas or a source search when the question calls for additional cases. `--without-cases` disables retrieval for comparison runs.

### Evidence and publication

Supply an array of evidence entries. For example, a computed result may carry its quantitative value, unit, definition, uncertainty status, and locator in the execution output.

```json
[
  {
    "id": "experiment",
    "kind": "executed analysis",
    "locator": "analysis/metrics.json, mean-error",
    "content": "Use the stored estimate, units, comparator, sampling support and any applicable uncertainty."
  }
]
```

Factual claims may carry `[evidence:experiment]`. These pointers help an editor return to the source. The advisory checks pointer IDs. Use `rde academic plan --evidence` with an academic evidence ledger to verify declared result bindings, and `rde academic impact` after a source changes. Check scientific interpretation against the actual record. Publish a reviewed document through the [Manuscript Specification and Publication Engine](publication.md).

### Sources and scope

The strategy catalog distinguishes purpose, method, and presentation. REF uses originality, significance, and rigour in its assessment context. PLOS One applies its own publication criteria. DORA emphasizes the merits of specific research outputs. EQUATOR organizes guidelines by health-study design. Manchester Phrasebank describes communicative moves. The catalog preserves these scopes and uses the academic and journal atlases for applicable requirements.

The case catalog stores original-source locators, acquisition version and checksum, the observed practice, a transferable action, and its applicability limit. Raw publications remain with their respective sources or in licensed local acquisition records. The existing Writing Atlas estimates descriptive values separately by cohort and format. For example, in the v2 JATS fluid-dynamics Results training cell, the work-level mean sentence length had p10 18.39, median 23.20, and p90 29.60 words across 355 works. About 81% of 89 held-out works fell within those descriptive bounds. A PDF Results cohort of 48 training works had a median extracted section length of 1,902 words. PDF extraction and corpus inclusion shape the estimate. The free draft imposes no paragraph, word, or sentence targets, and retrieves up to two applicable cases by default. [Writing Atlas reference summary](../examples/expression/writing-reference-v2-summary.json)

### Local draft with an archived example

The [airfoil example](../examples/scientific-writing-airfoil/README.md) uses the same analysis, figure, and writing interfaces used in the local acceptance run. The goal is prediction across archive conditions. Its design and manuscript make the grouping, comparators, and transfer scope visible.
