"""Read verified native studies and produce paired full-paper experiments."""

import argparse
import csv
import importlib.metadata
import math
from pathlib import Path

from rde.engine import verify
from rde.io import digest, read, write
from rde.paper_output import render_paper, verify_paper
from rde.workflow import verify_workflow

FAMILIES = ("cfd", "cad", "control", "data")
PROJECT = "https://github.com/hengyuhang61-creator/research-decision-engine"


def read_csv(root):
    with root.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def close(value, stored, label, *, abs_tol=1e-8):
    if not math.isclose(value, stored, rel_tol=1e-8, abs_tol=abs_tol):
        raise ValueError(f"{label}: independently read {value}, manifest records {stored}")


def read_observations(root, family):
    science = root / "science" / family
    observations = read(science / "observations.json")
    if (index := science / "excluded-arms.json").is_file():
        observations[0]["excluded"] = read(index)
    verified = {}
    for observation in observations:
        folder = science / observation["study"]
        if folder not in verified:
            verified[folder] = verify(folder)
        study = verified[folder]
        branch = next(b for b in study["branches"] if b["id"] == observation["branch"])
        if digest(folder / "study.json") != observation["study_sha256"]:
            raise ValueError("Science changed from frozen observations")
        for key in ("decisions", "quantitative_checks"):
            exported = "checks" if key == "quantitative_checks" else key
            if branch[key] != observation[exported]:
                raise ValueError(f"Observation differs from the RDE manifest: {key}")
        metrics = observation["metrics"]
        if any(metrics[key] != value for key, value in branch["result"]["metrics"].items()):
            raise ValueError("Observation differs from verified native results")
        native = folder / "branches" / branch["id"]
        if family == "cfd":
            center = next(r for r in read_csv(native / "centerlines.csv")
                          if float(r["vertical_y_over_L"]) == 0.5 and float(r["horizontal_x_over_L"]) == 0.5)
            close(math.hypot(float(center["u_over_U"]) - (-0.20581),
                             float(center["v_over_U"]) - 0.05454), metrics["ghia_center_abs_l2"], "CFD discrepancy")
            observation["native_checks"] = ["RDE inventory", "independent exact-center CSV", "Ghia reference"]
        elif family == "cad":
            verify_workflow(science / observation["workflow"])
            inputs = read(native / "fe-inputs.json")
            cad = verify(science / observation["geometry"])
            length, width, height = inputs["dimensions_m"]
            close(cad["branches"][0]["result"]["metrics"]["volume_mm3"] / 1000, metrics["volume_cm3"], "CAD volume")
            theory = 1000 * inputs["force_n"] * length**3 / (3 * inputs["young_pa"] * (width * height**3 / 12))
            close(theory, metrics["symbolic_reference_mm"], "independent Euler-Bernoulli calculation")
            close(abs(metrics["tip_deflection_mm"] / theory - 1), metrics["beam_rel_discrepancy"], "structural discrepancy")
            close(1000 * width, metrics["width_mm"], "CAD width")
            displacement = read_csv(native / "node-displacements.csv")
            if not all(abs(float(row["uz_mm"])) <= 1e-12 for row in displacement if float(row["x_mm"]) == 0):
                raise ValueError("Node displacement CSV violates the clamp")
            observation["native_checks"] = ["workflow inventory and typed binding", "independent reference formula",
                                             "clamped nodal-displacement CSV"]
        elif family == "control":
            from scipy.integrate import solve_ivp

            traj = read_csv(native / "trajectory.csv")
            close(float(traj[-1]["t_model"]), 1.6, "Lorenz time")
            if len(traj) != metrics["steps"] + 1 or not (native / "rde_lorenz_benchmark.slx").is_file():
                raise ValueError("Expected full native MATLAB trajectory and editable model")
            model = solve_ivp(lambda _t, s: (10*(s[1]-s[0]), s[0]*(28-s[2])-s[1], s[0]*s[1]-(8/3)*s[2]),
                              (0, 1.6), (0, 1, 0), method="DOP853", rtol=1e-12, atol=1e-14)
            if not model.success:
                raise ValueError(model.message)
            close(math.dist([float(traj[-1][v]) for v in "xyz"], model.y[:, -1]),
                  metrics["endpoint_error_l2"], "Lorenz independent SciPy reference")
            observation["native_checks"] = ["RDE inventory", "trajectory CSV", "independent SciPy DOP853 reference"]
        else:
            source = (science / observation["source"]).read_text(encoding="ascii")
            data = [list(map(float, line.split())) for line in source.rsplit("\nData:", 1)[1].splitlines()[1:]
                    if line.strip()]
            if len(data) != 214:
                raise ValueError("Wrong number of NIST Chwirut1 observations")
            p, q, r = (float(row["fitted"]) for row in read_csv(native / "parameters.csv"))
            sse = math.fsum((math.exp(-p*x)/(q+r*x)-y)**2 for y, x in data)
            close(sse, metrics["sse"], "independent SSE on original observations")
            observation["native_checks"] = ["RDE inventory", "fitted-parameter CSV", "SSE recomputed on 214 NIST observations"]
    return observations


def case_cfd(rows, arm):
    m = arm["metrics"]
    mesh_list = ", ".join(str(int(row["metrics"]["mesh_nodes"])) for row in rows)
    excluded = rows[0].get("excluded", [])
    cutoff = excluded[0].get("diagnosis", {}).get("timeout_s") if excluded else None
    ratio = rows[-1]["metrics"]["ghia_center_abs_l2"] / rows[0]["metrics"]["ghia_center_abs_l2"]
    return {
        "title": f"Center-velocity verification of the lid-driven cavity on a {int(m['mesh_nodes'])} × {int(m['mesh_nodes'])} mesh",
        "subtitle": "A controlled mesh decision at Re = 100 in native SU2",
        "abstract": (f"We examine how uniform mesh refinement changes the geometric-center velocity discrepancy and computation cost "
                     f"in a steady incompressible square cavity. SU2 results at {mesh_list} nodes per side are compared with "
                     f"the same published numerical reference. The featured case with {arm['label']} per side converged in "
                     f"{int(m['iterations']):,} iterations and returned a center velocity discrepancy of {m['ghia_center_abs_l2']:.6g}. "
                     "The comparison retains the complete native field and both velocity residuals. The scope is numerical."),
        "introduction": [
            "The unit square cavity isolates a reproducible interaction between the moving lid, stationary side walls and a primary recirculation. "
            "Ghia, Ghia and Shin (1982) tabulated velocity components at the two centerlines. The shared center is a mesh-aligned point on odd "
            "uniform grids and permits a comparison without interpolating either component.",
            "The question is how far refinement shifts this metric at a fixed pseudo-time choice and what the shift costs in sampled mesh work. "
            "It concerns a single benchmark configuration and the center point of the flow.",
        ],
        "methods": [
            "The square has unit length, density and lid speed, with kinematic viscosity 0.01. Side and bottom walls are stationary. "
            "The density-based SU2 calculation uses FDS/MUSCL, one OpenMP thread and pseudo-CFL 11.5. Only the number of mesh nodes changes. "
            "A uniform n × n nodal mesh has (n − 1)² quadrilateral cells.",
            "The center difference e compares the two velocity components, screened by the log10 RMS residual for each component. "
            "The numerical reference uses u_G/U = −0.20581 and v_G/U = 0.05454. Both residual exponents must be at most −8. "
            "We read the exact center samples back from the native centerline export.",
        ],
        "equations": ["e = sqrt((u/U - u_g/U)^2 + (v/U - v_g/U)^2)"],
        "results": [
            f"The selected arm contains {int(m['cells']):,} quadrilaterals. Its normalized center components are u/U = {m['u_center']:.7f} "
            f"and v/U = {m['v_center']:.7f}. The final velocity residual exponents were {m['log10_rms_u']:.3f} and {m['log10_rms_v']:.3f}. "
            f"The finest arm's center discrepancy is {ratio:.1%} of the coarsest arm's, while its cell count is sixteen times as large.",
        ],
        "discussion": [
            "The mesh ordering quantifies center-point sensitivity under this frozen numerical setup. The Ghia tabulation itself is a numerical solution. "
            "The cross-comparison therefore incorporates reference-method and rounding differences along with the current discretization error.",
            "Work here is expressed through cell count and native pseudo-time iterations. Timing data depend on host and process setup. "
            "The cavity corners and whole-flow norms would require additional interrogation of the saved field. Experimental validation and a discretization uncertainty "
            "bound require separate evidence.",
            *(["The original 129-node arm reached the native adapter time cap at " + str(cutoff) + " seconds. "
               "A separate 17-node branch supplied the third mesh. The timed-out attempt supplied no final field."] if cutoff else []),
        ],
        "conclusion": [
            f"At pseudo-CFL 11.5 and Re = 100, the case with {arm['label']} per side produced a center difference of "
            f"{m['ghia_center_abs_l2']:.6g}. The three-level comparison gives a quantitative center-point cost trade-off for this specific setup."
        ],
        "plot": ("cells", "Quadrilateral cells", "Center discrepancy, e", [("ghia_center_abs_l2", "SU2 vs Ghia")], "log", "log", False),
        "columns": [("cells", "Cells"), ("iterations", "Iterations"), ("ghia_center_abs_l2", "Center error")],
        "reference": [
            ("Ghia, U., Ghia, K. N. & Shin, C. T. (1982). High-Re solutions for incompressible flow using the Navier–Stokes equations and a multigrid method. J. Comput. Phys. 48, 387–411.",
             "https://doi.org/10.1016/0021-9991(82)90058-4"),
            ("SU2 v8.6.0 native releases.", "https://github.com/su2code/SU2/releases/tag/v8.6.0"),
        ],
    }


def case_cad(rows, arm):
    m = arm["metrics"]
    delta = 1 - rows[-1]["metrics"]["tip_deflection_mm"] / rows[0]["metrics"]["tip_deflection_mm"]
    return {
        "title": f"Tip compliance of a rectangular cantilever with a {int(m['width_mm'])} mm section width",
        "subtitle": "A hash-bound CAD, 3D finite-element and analytical design comparison",
        "abstract": (f"Three solid models with equal span and depth were built and solved for equal downward end load. "
                     f"The {arm['label']} width produced {m['tip_deflection_mm']:.6f} mm of traction-weighted tip deflection "
                     f"at {m['volume_cm3']:.6g} cm³. Its Euler–Bernoulli reference was {m['symbolic_reference_mm']:.6f} mm. "
                     f"Moving from the 16 mm to the 24 mm option reduced the computed displacement by {delta:.1%}. "
                     "The result quantifies a width–material trade-off within the linear elasticity model."),
        "introduction": [
            "Beam section width couples bending stiffness to material volume. The underlying inverse-width trend from elementary beam theory "
            "provides a comparison for a three-dimensional simulation with a directly reimported CAD solid and a distributed traction.",
            "We vary width over 16, 20 and 24 mm while holding the material, span, depth and total load fixed. Performance is assessed using "
            "the end-face average deflection, measured along the loading direction, and the modeled material volume.",
        ],
        "methods": [
            "A rectangular solid of span 200 mm and section depth 20 mm is generated by build123d and transferred by STEP to the scikit-fem adapter. "
            "The adapter checks the received file hash and reimports the solid using OpenCASCADE. Each simulation uses 64 × 8 × 8 "
            "trilinear hexahedra on its own section. Young's modulus is 70 GPa and Poisson's ratio is 0.28.",
            "The full x = 0 face is clamped. A uniform downward traction on the end face integrates to 100 N for every width. Other faces are free. "
            "Linear equilibrium is checked by a free-DOF residual and by the total force and bending moment at the clamp. "
            "In beam theory, E is Young's modulus, L the span, F the load and I the rectangular second moment of area with width b and depth h. "
            "SymPy solves the four one-dimensional boundary conditions independently.",
        ],
        "equations": ["I = b h^3 / 12", "delta = F L^3 / (3 E I)"],
        "results": [
            f"The {arm['label']} arm used {int(m['hex_elements']):,} elements and yielded a difference from the corresponding beam "
            f"reference of {100*m['beam_rel_discrepancy']:.3f}%. Relative force and moment imbalances were "
            f"{m['vertical_force_rel_imbalance']:.3g} and {m['clamp_moment_rel_imbalance']:.3g}. The FE result and "
            "the independent Euler–Bernoulli reference are plotted for all three CAD variants.",
        ],
        "discussion": [
            "Widening this section raises the moment of area and volume in direct proportion. The measured reduction in compliance across the width range "
            "is consistent with the analytical trend. The displacement quantity averages over the entire loaded face, making the comparison less dependent "
            "on a single finite-element node.",
            "The fixed element count exposes an intended design effect, though stretching the transverse cells changes their aspect ratios. "
            "The comparison does not bound the 3D continuum error. Shear deformation, clamp end effects and discretization may contribute to the difference. "
            "Failure, fatigue, mass without a material density and experimental behavior lie outside this linear-elastic design comparison.",
        ],
        "conclusion": [
            f"The {arm['label']} design with 70 GPa Young modulus trades {m['volume_cm3']:.6g} cm³ of material volume for "
            f"{m['tip_deflection_mm']:.6f} mm of tip displacement in the present model. A stiffness limit can be applied to these measured design arms."
        ],
        "plot": ("width_mm", "Width (mm)", "Downward tip displacement (mm)",
                 [("tip_deflection_mm", "3D FE"), ("symbolic_reference_mm", "Euler–Bernoulli")], "linear", "linear", False),
        "columns": [("volume_cm3", "Volume (cm³)"), ("tip_deflection_mm", "3D FE (mm)"),
                    ("symbolic_reference_mm", "Beam (mm)")],
        "reference": [
            ("MIT 2.080J Structural Mechanics. Lecture 5 established the Euler–Bernoulli beam-deflection formulation.",
             "https://ocw.mit.edu/courses/2-080j-structural-mechanics-fall-2013/resources/mit2_080jf13_lecture5/"),
            ("scikit-fem. Example 11, three-dimensional elasticity on trilinear hexahedra.",
             "https://github.com/kinnala/scikit-fem/blob/a9c43abbc3b17c36a059132c9f571447b755920e/docs/examples/ex11.py"),
        ],
    }


def case_control(rows, arm):
    m = arm["metrics"]
    improvement = rows[0]["metrics"]["endpoint_error_l2"] / rows[-1]["metrics"]["endpoint_error_l2"]
    return {
        "title": f"{arm['label']} integration of the Lorenz equations under a matched stage budget",
        "subtitle": "Short-horizon work–precision evidence from native Simulink",
        "abstract": (f"Fixed-step integrators were compared on the same Lorenz trajectory with 480 nominal right-hand-side stages per arm. "
                     f"{arm['label']} took {int(m['steps'])} advances and produced an endpoint Euclidean state error of "
                     f"{m['endpoint_error_l2']:.6g}. We used two adaptive MATLAB references and independently "
                     "checked the native endpoint against SciPy DOP853. Errors are conditional on this initial state and final time."),
        "introduction": [
            "The Lorenz equations offer a compact three-dimensional autonomous initial-value problem with nonlinear cross terms. "
            "The model can separate the observed short-horizon integration error from numerical setup overhead and expose the cost of increasing the number of stages.",
            "We compare Euler, Heun and classical fourth-order Runge–Kutta with equal nominal right-hand-side work. "
            "An equal work count gives each lower-stage method more steps. This tests the resulting algorithm-and-step configurations jointly.",
        ],
        "methods": [
            "The equations are solved at σ = 10, ρ = 28 and β = 8/3 from (x, y, z) = (0, 1, 0) over dimensionless time t ∈ [0, 1.6]. "
            "An editable Simulink block model implements the state equations. MATLAB R2025b saves and reopens the model before producing the trajectory data.",
            "The explicit Euler, Heun and RK4 configurations use one, two and four stages per fixed step. The common budget therefore yields "
            "480, 240 and 120 advances. The primary observable is the endpoint L2 state discrepancy relative to the adaptive reference. "
            "MATLAB ode113 and ode45 cross-check the sampled adaptive solution, and SciPy DOP853 independently checks the final state."
        ],
        "equations": ["(d x)/(d t) = sigma (y - x)", "(d y)/(d t) = x (rho - z) - y", "(d z)/(d t) = x y - beta z"],
        "results": [
            f"In the selected {arm['label']} arm, the fixed step is {m['step_model']:.6g} and the maximum sampled state discrepancy is "
            f"{m['max_error_l2']:.6g}. The two MATLAB reference trajectories agree to {m['reference_spread_l2']:.3g} at the logged times. "
            f"The Euler-to-RK4 endpoint discrepancy ratio across arms is {improvement:.2f}.",
        ],
        "discussion": [
            "The large response at equal nominal stage work comes from a combination of stability and accuracy differences along one nonstationary trajectory. "
            "The measured ordering is an endpoint comparison. An asymptotic integration-order estimate would require step-size series within each solver.",
            "The stage counter is a transparent operation proxy for this small autonomous system. The observed errors should be interpreted "
            "on the frozen horizon and initial state. Model fidelity for the atmosphere, later-time predictability and run-time equivalence were not evaluated.",
        ],
        "conclusion": [
            f"{arm['label']} used {int(m['steps'])} accepted fixed advances and gave an endpoint error of {m['endpoint_error_l2']:.6g} at the "
            "same nominal work as its alternatives. The saved native model and independent reference make the decision reproducible."
        ],
        "plot": ("order", "Fixed-step integrator", "Endpoint state error (L2)",
                 [("endpoint_error_l2", "Simulink vs adaptive reference")], "linear", "log", True),
        "columns": [("steps", "Advances"), ("nominal_rhs_evaluations", "Stages"), ("endpoint_error_l2", "State error")],
        "reference": [
            ("Lorenz, E. N. (1963). Deterministic nonperiodic flow. J. Atmos. Sci. 20, 130–141.",
             "https://doi.org/10.1175/1520-0469%281963%29020%3C0130%3ADNF%3E2.0.CO%3B2"),
            ("MathWorks. Fixed-step solvers in Simulink.",
             "https://www.mathworks.com/help/simulink/ug/fixed-step-solvers-in-simulink.html"),
        ],
    }


def case_data(rows, arm):
    m = arm["metrics"]
    matched = sum(row["metrics"]["certified_match"] for row in rows)
    return {
        "title": f"Budgeted {arm['label']} calibration against the NIST Chwirut1 regression reference",
        "subtitle": "A controlled optimizer comparison on 214 original observations",
        "abstract": (f"Chwirut1 contains 214 ultrasonic calibration observations with NIST-certified nonlinear regression parameters. "
                     f"Three SciPy optimization configurations were evaluated at one published start and a 120-call limit. "
                     f"{arm['label']} used {int(m['residual_calls'])} residual-vector calls. The independent SSE check returned "
                     f"{m['sse']:.9f}; the maximum relative parameter departure was {m['max_parameter_relative_error']:.3g}. "
                     f"{matched} of the three configurations passed the specified certified-fit thresholds."),
        "introduction": [
            "Numerical reproducibility of a fitted model is distinct from whether the model predicts new observations. "
            "NIST's Statistical Reference Datasets pair source regressions with certified coefficients and residual sums of squares, "
            "allowing optimization error to be assessed on a fixed data and model definition.",
            "This study compares the trust-region reflective, Levenberg–Marquardt and dogleg-box configurations for Chwirut1. "
            "The data comprise ultrasonic responses and metal distances. The aim is to measure numerical fitting cost under a controlled budget."
        ],
        "methods": [
            "The official Chwirut1 ASCII file was retrieved from NIST and checked against its pinned SHA-256 digest. We fit the three-parameter "
            "exponential rational response published with the observations. All arms use the first certified starting point for initialization "
            "(0.1, 0.01, 0.02). Each residual-vector evaluation, including finite-difference calls, counts toward the 120-call limit.",
            "The SciPy TRF and Dogbox arms have unit parameter scale. The LM arm uses Jacobian-based rescaling. The reported fit is the finite parameter "
            "vector with the lowest evaluated sum of squared errors (SSE). A fit passes when its absolute SSE difference is within max(10⁻¹², "
            "10⁻⁶ × certified SSE) and its largest relative parameter difference is at most 1%. We independently evaluate the stored parameters on all 214 rows.",
        ],
        "equations": ["hat(y) = exp(-b_1 x) / (b_2 + b_3 x)", "S = sum_(i=1)^214 (y_i - hat(y)_i)^2"],
        "results": [
            f"The selected configuration used {int(m['residual_calls'])} calls. Its certified SSE difference is "
            f"{m['sse_delta']:.3g} and its relative parameter discrepancy is {m['max_parameter_relative_error']:.3g}. "
            "The table gives the fit criterion and empirical operation counts for all configurations."
        ],
        "discussion": [
            "Small residual differences at a common certified target make call count relevant to the comparison. "
            "The LM configuration changes the optimizer and scaling together, so its effect cannot be attributed to scaling alone. "
            "The call count is an evaluation proxy and has no direct equivalence to wall time.",
            "This benchmark uses one previously studied dataset, one initialization and one loss. It estimates neither optimizer superiority "
            "on unrelated data nor predictive calibration uncertainty. Parameter confidence intervals and residual model checks would address different questions.",
        ],
        "conclusion": [
            f"{arm['label']} completed the {int(m['residual_calls'])}-call observed fit on the Chwirut1 starting point, with a "
            f"maximum relative certified-parameter gap of {m['max_parameter_relative_error']:.3g}. The original-data SSE is independently reproducible."
        ],
        "plot": ("index", "SciPy configuration", "Maximum relative parameter error",
                 [("max_parameter_relative_error", "Against NIST certified parameters")], "linear", "log", True),
        "columns": [("residual_calls", "Residual calls"), ("max_parameter_relative_error", "Max. rel. error"),
                    ("certified_match", "Pass (1/0)")],
        "reference": [
            ("NIST/ITL. Chwirut1 observations, nonlinear model and certified parameters.",
             "https://www.itl.nist.gov/div898/strd/nls/data/LINKS/DATA/Chwirut1.dat"),
            ("SciPy. least_squares API and algorithm configuration reference.",
             "https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.least_squares.html"),
        ],
    }


def manuscript(family, rows, index, variant):
    arm = rows[index]
    case = {"cfd": case_cfd, "cad": case_cad, "control": case_control, "data": case_data}[family](rows, arm)
    if variant:
        case["methods"] += [
            "The acceptance thresholds and the sequence of operations are preserved from the standard presentation. "
            "The supplement records the frozen inputs, the hash of the native run and a separate read-back of the measured quantity.",
        ]
        case["results"] = [case["results"][0], "The measured values in the supplement retain their full precision. Table values are rounded for this presentation."]
    width, height, font, line = (75, 53, 7.5, 1.05) if variant else (126, 60, 9, 1.65)
    x, xl, yl, series, xs, ys, named = case.pop("plot")
    columns = [{"key": key, "label": text} for key, text in case.pop("columns")]
    refs = [{"label": text, "url": url} for text, url in case.pop("reference")]
    refs.append({"label": "Research Decision Engine. Execution protocol, adapters and paper reproduction recipe.",
                 "url": f"{PROJECT}/tree/main/examples/stage3-papers"})
    measurements = []
    for i, row in enumerate(rows):
        value = {"label": row["label"], **row["metrics"]}
        value["index"] = i
        if family == "control":
            value["order"] = (1, 2, 4)[i]
        measurements.append(value)
    return case | {
        "family": family, "featured": arm["label"],
        "references": refs,
        "reproducibility": [
            "The accompanying data bundle contains the measured values without manuscript rounding, the editable Typst source, a figure script and its "
            "editable SVG output. The science receipt names the exact RDE study and branch manifest. Native software inputs, outputs and program versions "
            "remain with the respective study. Run the RDE repository's stage3-papers recipe to regenerate the science and paper.",
            f"The independent artifact checks are {', '.join(arm['native_checks'])}. "
            f"Featured branch {arm['branch']}. Study SHA-256 prefix {arm['study_sha256'][:16]}.",
        ],
        "layout": {"columns": 2 if variant else 1, "text_pt": 9.6 if variant else 10.75, "digits": 4 if variant else 6,
                   "experimental_evidence": "controlled presentation comparison; corpus percentile not inferred"},
        "science": {"rows": measurements, "study_receipts": rows, "family": family},
        "table": {"columns": columns},
        "figure": {"x": x, "x_label": xl, "y_label": yl, "x_scale": xs, "y_scale": ys, "named_x": named,
                   "series": [{"key": key, "label": text} for key, text in series],
                   "grid": not variant, "width_mm": width, "height_mm": height, "font_pt": font, "line_pt": line,
                   "caption": ("Observed response across the three measured configurations. "
                               f"The point for the featured {arm['label']} configuration is shown in orange.")},
    }


def build(evidence, name, families, smoke=False):
    output = evidence / name
    output.mkdir(exist_ok=False)
    summary = []
    for family in families:
        rows = read_observations(evidence, family)
        profiles = [(0, False)] if smoke else [(0, False), (1, False), (2, False), (1, True)]
        family_runs = []
        for i, variant in profiles:
            identifier = f"{family}-{i+1}" + ("-compact" if variant else "")
            paper = output / identifier
            print(identifier, flush=True)
            specification = manuscript(family, rows, i, variant)
            receipt = render_paper(specification, paper)
            verify_paper(paper)
            family_runs.append({"id": identifier, "title": specification["title"], "observation": rows[i],
                                "profile": receipt["publication_profile"], "format": receipt["observed"],
                                "figure_profile": receipt["figure_profile"], "measurements_sha256": receipt["science_sha256"],
                                "pdf_sha256": receipt["files"]["paper.pdf"]})
        pair = {}
        if not smoke:
            standard = family_runs[1]
            compact = family_runs[-1]
            standard_root = output / standard["id"]
            compact_root = output / compact["id"]
            pair = {"same_science": standard["measurements_sha256"] == compact["measurements_sha256"],
                    "same_csv": digest(standard_root / "results.csv") == digest(compact_root / "results.csv"),
                    "different_pdf": standard["pdf_sha256"] != compact["pdf_sha256"],
                    "different_svg": digest(standard_root / "figure.svg") != digest(compact_root / "figure.svg"),
                    "different_text": standard["format"]["pdf_text_words"] != compact["format"]["pdf_text_words"],
                    "different_display_table": read(standard_root / "document.json")["table"]["rows"]
                    != read(compact_root / "document.json")["table"]["rows"]}
            if not all(pair.values()):
                raise ValueError(f"Control response was not observed on {family}: {pair}")
        summary.append({"family": family, "runs": family_runs, "presentation_response": pair})
    write(output / "comparison.json", {
        "families": summary, "count": sum(len(case["runs"]) for case in summary),
        "software": {name: importlib.metadata.version(name) for name in ("matplotlib", "pypdf", "scipy")},
        "scope": "Native numerical evidence, benchmark comparisons and output fidelity. Formal publication and physical validation were outside the scope.",
    })
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--family", choices=FAMILIES, action="append")
    parser.add_argument("--output-name", default="papers")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    build(args.evidence.resolve(strict=True), args.output_name, args.family or FAMILIES, args.smoke)


if __name__ == "__main__":
    main()
