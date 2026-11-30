# Optional research tools

Use the host's existing tools, or use RDE where a supported operation fits.

| Need | RDE entry and action |
| --- | --- |
| Find usable practices and defaults | Call MCP `search_scientific_cases`, or run `rde writing strategies`. Open the returned paper at the suggested location and check the applicability limit. For a mixed task, `prepare_scientific_writing` or `rde writing brief REQUEST` selects among the packaged research strategies. |
| Deep-read a paper | In a configured Paper Atlas, search with `search_paper_atlas`; use the returned key with `paper_depth_evidence` and check the original. With no Atlas, find the primary text through the host's library or search tools. |
| Understand the norms of a section | With a Writing Atlas reference configured, use `writing_reference`. Inspect cohort, sample counts, format, and missing measurements. Use the data as context. Consult the actual source and relevant journal or academic standards for requirements. |
| Run an analysis or make an editable figure | Use a suitable scientific tool or `rde academic run-analysis` with a reviewed script and explicit inputs. Use `render_scientific_figure` or Figure Spec with Matplotlib or MATLAB as applicable. Carry the script, values, units, and editable result into the manuscript. |
| Review results after inputs change | RDE's academic evidence ledger can bind a declared numeric claim to a specific executed receipt. Use `rde academic impact` to find dependent outputs. For a prose edit, read changed sentences in context. |
| Compare a LaTeX/Markdown revision | The separate [Academic Humanizer checker](https://github.com/junbolian/Academic-Humanizer/tree/62b0a02627e063015466c70f0a4dd4929a9f7f5b) compares number and citation inventories, math, formal environments, and sentence changes. Run its `check_revision.py compare OLD NEW --changes` only if available and appropriate. Review the diffs for scientific meaning. |
| Publish editable or formatted files | Use an appropriate native tool or RDE's publication engine with the requested format and venue. Reopen the deliverable to verify cited figures, formulas, tables and the actual text. |
