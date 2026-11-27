# Scientific artifacts

## Research Paper Atlas

Install the `atlas` extra for public full-text acquisition and the `science` extra for native plotting. For PDF manuscripts install Typst and set `RDE_TYPST` or put `typst` on PATH.

- Use `rde atlas acquire <corpus-directory>` and increase `--per-stratum` in the same directory to extend the sample. Keep raw full text, local evidence and the SQLite index outside source control. Use `rde atlas profiles`, `status` and `export` to count distinct documents and preserve unavailable fields.
- Use `rde atlas paper-evidence <corpus> <key> <fresh-json>` or MCP `atlas_paper_evidence` to recover verified source passages. Use the existing `extract-method` and independent native study/replay qualification before assigning executable capability.
- `rde atlas parameters` and MCP `atlas_parameters` distinguish observed distributions, heuristic proxies, native decisions, manuscript controls and experimental agent intents. Reference counts and analyst review do not qualify a policy.
- Use `rde atlas map-decisions CONFIG MAPPING --study-out STUDY --infer-method` to write a runnable RDS and independent output preferences. Run `rde standards` or MCP `research_standards` for sourced units, scopes, direct mappings and limits. Read back a verified run with `rde standards PARAMETER --study RUN`.
- Use `rde atlas render <manuscript.json> <new-output-directory> --config <config>` with already verified observations. Verify with `rde atlas verify-paper <directory>` or MCP `atlas_verify_paper`. Keep source artifacts and separate scientific changes from presentation changes.

## Research evidence and edited manuscripts

- Use `rde atlas2 build INDEX --corpus CORPUS` to overlay existing corpora. Use `rde atlas2 records INDEX --layer deep`, `reference` or `evidence` to inspect source locators and compare within a declared cohort. Private library and Factory bridge imports require explicit local inputs and stay local.
- Plan a study and verify its outputs before writing. Use `rde expression figure SPEC DATA OUTPUT` for a data-bound figure and `rde expression equation SPEC OUTPUT` for a typed mathematical object. Keep the manifests, native data and editable artifacts.
- Build a Manuscript Specification JSON with a frozen `study` identifier and evidence, sections, figures, equations and citations. Use `rde publication profiles`, `rde publication render MANUSCRIPT OUTPUT --profile PROFILE` and `rde publication verify OUTPUT`. MCP provides `journal_profiles`, `publish_study_manuscript` and `verify_study_publication`.
- Use `rde expression writing SECTIONS --policy POLICY` or MCP `measure_writing` for measured section targets and authored variants. Preserve numeric literals and declared evidence links. Distinguish official outlet requirements, publisher templates, and measured published practice. Qualify submission-format claims using the actual output and outlet.
- For generated drafts, build a study-writing ledger from verified measurements. Use `rde writing generate` and `writing verify`. Use `writing resume` for withheld sections. For semantic issues, record independent review excerpts and use `writing revise` before re-reviewing the changed portions. Report mechanical checks and scientific support separately.
- Check prespecified numerical claims with `rde evidence-policy assess` and explicitly declared metric bounds, branch scope and repeat-run requirements. Treat measured rejections and missing evidence distinctly.
- Use `rde writing reference` for an exact cohort and `writing align` to target a supported sentence interval. Use `rde atlas2 analyze-depth` for source-located structured observations. A machine candidate, a source-checked observation and a scientifically validated transfer have distinct approval requirements.
