# Research Paper Atlas

Research Paper Atlas (RPA) adds a repeatable full-text sample, versioned document profiles and empirical reference distributions to RDE. The same package also maps research controls to RDS and renders complete manuscripts from native observations.

## Install

```powershell
python -m pip install 'research_decision_engine-0.4.0-py3-none-any.whl[atlas,science,mcp]'
rde install-skill .agents/skills
rde atlas --help
```

Rendering also uses an installed Typst executable. Put it on PATH or set `RDE_TYPST`. Running SU2, build123d, scikit-fem, MATLAB or Simulink requires the respective native tools and, where applicable, licenses.

## Full-text acquisition and release contents

```powershell
rde atlas acquire C:\research\atlas --per-stratum 7
rde atlas acquire C:\research\atlas --per-stratum 92 --provider pmc
rde atlas profiles C:\research\atlas
rde atlas export C:\research\atlas C:\research\atlas-export
rde atlas review C:\research\atlas-export\calibration.json C:\research\atlas-review.json
```

The [sampling plan](../spec/paper-atlas-sampling.json) uses named subject queries, distinct publication epochs and explicit provider labels. Read `status.json` for actual yields and failed discovery calls. PMC search runs against ESearch and retrieves versioned PMC OA objects from AWS. It checks the provider MD5 when available and records a local SHA-256 for all accepted documents. arXiv and PLOS have independent search and transfer routes. Custom sampling plans can select Europe PMC, NASA NTRS or OpenAlex. OpenAlex may require `OPENALEX_API_KEY`, with current API costs controlled by that service. DOI and arXiv metadata search remain available through `rde literature`. `rde atlas resolve-oa <doi> --email <caller-contact>` provides an Unpaywall lookup that returns article-specific rights and locations.

The local SQLite database tracks candidate groups, failures, duplicates and profiles. Content-addressed files and atomic writes support resumption. DOI, normalized titles of sufficient length, arXiv identifiers without version suffixes and content digests catch distinct forms of duplication. A preprint with a different title and unrelated DOI can survive this filter. Provider ranking, title-query label noise, English availability and the weight of PMC affect coverage. Missing and censored records stay visible.

The release sample publishes only identifiers, bibliographic records, digests, statistical features and original calibration files. It omits raw article files and derived full text. The provenance for each item remains attached to its source. Use the publisher's license for reuse of its text and figures.

## Profiles and calibration

The [profile schema](../spec/paper-profile.schema.json) records an extraction method, source locator, confidence class, status, unit and revision. JATS element counts distinguish inline and display equations, editable TeX and MathML, figures and tables. PDF caption and formula candidates depend on the text layer. A [frozen parser comparison](atlas-parser-validation.md) counts the failures and format effects. The [upstream review](related-work/paper-atlas.md) records inspected code, licenses and comparisons.

Use calibration by discipline and parser format or by paper type and section role. `distribution` contains structured or direct measurements and `proxy_distribution` contains detector measurements. For each metric, the empirical percentile is 100 times the fraction of observations strictly below the input plus half of those tied at it. A deterministic DOI or stable-ID hash holds out about 20% of profiles. Quantile intervals condition on the observed convenience sample and offer no adjustment for selection or extraction error. A population or quality ranking does not follow from a high percentile. A missing observation is `UNKNOWN`.

## Decision configurations

```powershell
rde atlas parameters
rde atlas map-decisions examples/atlas/cavity-config.json C:\research\cavity-mapped.json
(Get-Content C:\research\cavity-mapped.json -Raw | ConvertFrom-Json).task |
  ConvertTo-Json -Depth 30 | Set-Content C:\research\cavity.rds.json -Encoding utf8
rde run C:\research\cavity.rds.json C:\research\cavity-run
```

The [registry](../spec/research-decision-parameters.json) distinguishes direct measurements, percentile references, execution controls, decision categories, experimental behavioral intents and aggregate presets. An aggregate numerical-precision setting expands to actual method decisions and allows user overrides. `configuration_budget_percent` allocates a share of candidate configurations and permits mechanical rounding. It provides no wall-time or error guarantee. Table significant digits, layout and Matplotlib figure controls affect the edited publication. The scientific observations retain their recorded precision. The representative measured responses and retest instructions are in [the Stage 3 evidence](stage3/README.md).

The browser can inspect reference data and export a configuration. Use the actual execution tools for studies requiring local STEP inputs, MATLAB sessions or other native assets. Automatic method selection uses the existing local capability registry.

## From source to method to paper

```powershell
rde atlas paper-evidence C:\research\atlas pmc:pmc1234567 C:\research\paper-input.json
rde extract-method C:\research\paper-input.json mapping.json C:\research\candidate
rde atlas render manuscript.json C:\research\manuscript --config examples/atlas/cavity-config.json
rde atlas verify-paper C:\research\manuscript
```

Replace the sample PMCID and supply a grounded mapping. The paper-evidence command checks raw bytes and obtains passages before the existing verbatim claim check. A candidate needs compatible native artifacts, execution and independent replay before an executable Skill is qualified.

The renderer takes a typed record of scientific observations, equations, figure configuration, references and paper sections. It emits editable Typst source, PDF, a source-linked CSV, figure script, vector SVG and a manifest. Integrity and numerical table verification cover the produced files. They do not certify the scientific methodology or factual claims in user-supplied prose. Atlas holdout findings enter the existing evolution system as review signals. Native evaluation and promotion gates still decide whether a strategy can be activated.
