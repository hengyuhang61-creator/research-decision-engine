# Native CAD to 3D elasticity

The example carries an editable build123d beam into an independent scikit-fem solve through a native STEP file and a geometry receipt. The beam is a single 200 × 20 × 20 mm prism. OpenCASCADE checks six faces, one valid solid and a volume of 80,000 mm³. FEA checks SHA-256, independently reimports the STEP, and checks dimensions, origin, topology and volume before meshing the qualified rectangular solid. Each finite-element branch consumes the same STEP and receipt. [Native STEP](model.step) · [Dimensioned drawing](drawing.svg) · [Geometry receipt](geometry.json) · [Editable model source](../../../extensions/cad/model.py)

![Dimensioned front and plan views of the beam](drawing.svg)

## Experiment

Clamp all displacement components at x = 0. Apply uniform transverse traction on the opposite face with a total force of 100 N. Use homogeneous small-strain isotropic elasticity with Young's modulus 70 GPa and Poisson ratio 0.33. All meshes use trilinear hexahedra with the same material, load, solver and CAD input. Every cell length halves between levels in all three directions.

The benchmark quantity is the downward displacement averaged over the loaded tip face. The tip center probe supplies a separate coordinate-based readback. Use a bending reference of $\delta = FL^3/(3EI)$ with $I = bh^3/12$. This follows by integrating the constant-$EI$ beam equation for end force with zero deflection and slope at the clamp. The reference assumes Euler–Bernoulli behavior. An illustrative shear term $FL/(\kappa Gbh)$ with $\kappa=5/6$ gives 0.287994 mm. It does not model local clamp warping. [MIT Structural Mechanics lecture 5, pp. 1–4](https://ocw.mit.edu/courses/2-080j-structural-mechanics-fall-2013/resources/mit2_080jf13_lecture5/) · [scikit-fem trilinear elasticity example](https://github.com/kinnala/scikit-fem/blob/a9c43abbc3b17c36a059132c9f571447b755920e/docs/examples/ex11.py)

| Mesh | Cells | Degrees of freedom | Tip-face deflection | Relative difference from 0.285714 mm bending reference |
| --- | ---: | ---: | ---: | ---: |
| 16 × 2 × 2 | 64 | 459 | 0.235910 mm | 17.431% |
| 32 × 4 × 4 | 512 | 2,475 | 0.270565 mm | 5.302% |
| 64 × 8 × 8 | 4,096 | 15,795 | 0.281433 mm | 1.498% |

All three solve branches passed the 10⁻⁷ thresholds on relative force and moment imbalance and the normalized free residual. The maxima were 9.03 × 10⁻¹², 1.12 × 10⁻¹¹ and 1.73 × 10⁻¹⁰, respectively. The fine tip-center displacement was 0.281426 mm. The observed medium-to-fine change was 0.010869 mm. Three nested levels give an apparent order of 1.673, Richardson estimate 0.286399 mm, and a 1.25-factor GCI-style scale of 0.006208 mm. This is a one-case discretization estimate with unestablished coverage. Material, load and model-form uncertainties were outside this experiment. [Run summary](summary.json)

## Reproduce

From the source checkout, use a fresh Python environment and install the application followed by the optional engineering dependencies.

```sh
python -m pip install .
python -m pip install -r examples/stage2/requirements-cad-fea.txt
rde workflow examples/stage2/cantilever.workflow.json runs/cantilever
rde verify-workflow runs/cantilever
```

The CAD branch writes `model.py`, `model.step`, `geometry.json` and `drawing.svg`. Change the source dimensions or the RDE decisions to generate a different valid prism. The FEA study writes a native VTK unstructured mesh and displacement field, a nodal displacement CSV and the inputs with the exact imported STEP hash. VTK point coordinates are in metres and `displacement_mm` values are in millimetres.

The file handoff uses two typed bindings from the CAD branch. A changed STEP with the original geometry receipt fails at the hash check before mesh generation. To recompute the mesh sensitivity summary, pass the qualified FEA study directory to `python examples/stage2/cantilever_summary.py`.

The finite-element adapter qualifies this structured mesh only for the axis-aligned rectangular prism. The three settings support a pointwise numerical comparison for the stated ideal clamp and material. Full-field stress verification, arbitrary STEP meshing and experimental validation remain open.

The tested stack was build123d 0.13.0 (Apache-2.0), its OpenCASCADE Python binding 8.0.1.1.0 and scikit-fem 12.0.2 (BSD-3-Clause), with SciPy 1.18.1. This example uses standard native procedures without bundling third-party binaries. [build123d STEP export source](https://github.com/gumyr/build123d/blob/38effd343e1508964673faf59300a5cc68fbedc1/src/build123d/exporters3d.py) · [STEP import source](https://github.com/gumyr/build123d/blob/38effd343e1508964673faf59300a5cc68fbedc1/src/build123d/importers.py)
