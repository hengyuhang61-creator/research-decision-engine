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
- If the host configures Atlas access, search public records with MCP `search_paper_atlas` using a title fragment or DOI. A public result's key can go straight into `paper_depth_evidence` to locate candidate methods and results in the source. Check the promising passages and figures in the actual paper. Use `paper_atlas_reference` and `writing_reference` for a concrete cohort question. Supply a workspace-relative index or reference file on hosts without those defaults.
- Plan a study and verify its outputs before writing. Use `rde expression figure SPEC DATA OUTPUT` for a data-bound figure and `rde expression equation SPEC OUTPUT` for a typed mathematical object. Keep the manifests, native data and editable artifacts.
- Build a Manuscript Specification JSON with a frozen `study` identifier and evidence, sections, figures, equations and citations. Use `rde publication profiles`, `rde publication render MANUSCRIPT OUTPUT --profile PROFILE` and `rde publication verify OUTPUT`. MCP provides `journal_profiles`, `publish_study_manuscript` and `verify_study_publication`.
- Use `rde expression writing SECTIONS --policy POLICY` or MCP `measure_writing` for measured section targets and authored variants. Preserve numeric literals and declared evidence links. Distinguish official outlet requirements, publisher templates, and measured published practice. Qualify submission-format claims using the actual output and outlet.
- For generated drafts, build a study-writing ledger from verified measurements. Use `rde writing generate` and `writing verify`. Use `writing resume` for withheld sections. For semantic issues, record independent review excerpts and use `writing revise` before re-reviewing the changed portions. Report mechanical checks and scientific support separately.
- Check prespecified numerical claims with `rde evidence-policy assess` and explicitly declared metric bounds, branch scope and repeat-run requirements. Treat measured rejections and missing evidence distinctly.
- Use `rde writing reference` for an exact cohort and `writing align` to target a supported sentence interval. Use `rde atlas2 analyze-depth` for source-located structured observations. A machine candidate, a source-checked observation and a scientifically validated transfer have distinct approval requirements.

## Scientific writing from source-located evidence

Use `rde writing strategies` to inspect the choices. Use `rde writing brief "Explain the SWBLI mechanism and write the discussion" --evidence evidence.json` or MCP `prepare_scientific_writing` to obtain task-specific guidance and model messages. Pass repeated `--strategy` options or the MCP `strategies` array to control the priorities. Supply a discipline when the task needs discipline-specific examples. Each evidence entry has `id`, `kind`, `locator`, and `content` strings. Identify original material, completed calculations, archives, hypotheses, and proposals by provenance.

Use the brief with the host model or send the request directly to a configured loopback model with `rde writing draft`. The latter returns editable Markdown and the exact request and response. Use `rde writing review-draft DRAFT.md EVIDENCE.json` to inspect explicit evidence pointers. Review scientific meaning and values at the cited locators, and use the academic evidence ledger and execution receipts for typed quantities. For revised inputs, use `rde academic impact` to scope edits. Convert an approved draft to the existing Manuscript Specification to publish.
