#set page(paper: "a4", margin: (x: 19mm, y: 15mm), numbering: "1")
#set text(size: 10pt, font: "Libertinus Serif", fill: rgb("#173344"))
#set par(justify: true, leading: 0.55em)
#show heading: set text(fill: rgb("#0f5d78"))
#let study = json("cfl-study-data.json")
#let rows = study.rows

#text(size: 10pt, weight: "bold", fill: rgb("#0f5d78"))[RESEARCH DECISION ENGINE / DECISION LAB]
#v(3mm)
#text(size: 25pt, weight: "bold")[Cost response to pseudo-time CFL]
#v(1mm)
#text(size: 11pt)[A controlled SU2 experiment on the Re = 100 lid-driven cavity]

= Experimental design

The experiment holds the 17-node-per-side mesh, Reynolds number, physical boundary conditions, density-based flux formulation, MUSCL setting and residual targets fixed. RDE draws five stratified levels on $[5, 15]$ and runs each level twice using the same executable and one OpenMP thread.

The geometric-center discrepancy uses the tabulated Ghia velocity components $u_g/U=-0.20581$ and $v_g/U=0.05454$:

$ e_c = sqrt(((u - u_g)/U)^2 + ((v - v_g)/U)^2). $

The workflow accepts only runs whose two final velocity residuals satisfy the method's numerical bound. The iteration count measures algorithmic work at this fixed mesh.

= Observations

#figure(
  image("cfl-response.png", width: 100%),
  caption: [Iterations against pseudo-time CFL. Points are means of two deterministic runs.],
)
#table(
  columns: (1fr, 1fr, 1fr, 2fr),
  inset: (x: 8pt, y: 4pt),
  stroke: (bottom: 0.35pt + rgb("#dce6eb")),
  table.header([*CFL*], [*Runs*], [*Iterations*], [*Center discrepancy*]),
  ..rows.map(row => (
    [#row.cfl], [#row.repetitions], [#row.iterations], [#calc.round(row.error, digits: 8)],
  )).flatten(),
)
#v(2mm)
The endpoints differ by 253 iterations (54.1% of the low-CFL cost). This result quantifies pseudo-time convergence in the stated setup. The coarse-grid center discrepancy remains near 0.0831. The repeat pairs assess numerical repeatability at these inputs. Other meshes, formulations and physical flows require separate evidence.

= Reproduce

Use the repository study `examples/workflows/cavity-continuous.json` with SU2 8.6.0 and the release's RDE installation. Regenerate the table and chart using `examples/workflows/render_cfl.py`.

#link("https://doi.org/10.1016/0021-9991(82)90058-4")[Ghia et al. (1982), numerical benchmark] · #link("https://github.com/su2code/SU2/releases/tag/v8.6.0")[SU2 8.6.0]
