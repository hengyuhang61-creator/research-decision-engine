# Academic task examples

These examples exercise the decision layer with real public requirements and bounded evidence. Run from the repository root.

```sh
rde academic atlas --type course_paper
rde academic plan examples/academic/course-task.json
rde academic plan examples/academic/longley-task.json
rde academic plan examples/academic/lab-task.json
```

- The MIT plan applies the archived Spring 2025 assignment and adds its required PDF format. The primary source and course packet in the release evidence document the real planning work. The full paper remains pending.
- Longley uses the general PLOS ONE research article guide, a publicly available NIST dataset, two freshly executed numerical methods and a rendered example. The result is a benchmark demonstration for review, without an editorial or physical validation claim.
- The lab report identifies the missing original measurements and leaves the corresponding analysis and claims open.

Unpack the release evidence ZIP to a new directory and run `rde academic plan ROOT/longley/task.json --inventory ROOT/longley/inventory.json --evidence ROOT/longley/evidence.json` (replace `ROOT` with that directory). Use the analogous two inputs for `course` and `lab`. A ledger is task-revision specific. If the task changes, check applicability before issuing a new ledger with the returned fingerprint.

See the [academic protocol](../../docs/academic/README.md) for live host inventory and the scientific review boundary.
