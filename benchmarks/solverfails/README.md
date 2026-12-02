# SolverFails regression casebook

Portable regression evidence for research workflows, imported from [SolverFails at 72b0ece32603](https://github.com/hengyuhang61-creator/solverfails/tree/72b0ece326037fcd3ca2e8977b5dcfe20ffa5220).

## Run the original independent checks

From this directory, use Python 3.12 and Node.js 24:

```sh
node --test checks.test.mjs
python replay/test_witness.py
python replay/outlet_traction_witness.py
python challenge/verify.py
```

Read the [replay guide and limitations](replay/README.md), [frozen design](replay/DESIGN.md), [sampling challenge protocol](challenge/PROTOCOL.md), [coordinate witness](replay/COORDINATE_WITNESS.md), and [sources and rights](THIRD_PARTY_NOTICES.md). The [local casebook](site/index.html) is preserved for offline reading; its original historical repository links intentionally remain. Some source-reconstruction commands use the explicitly pinned historical upstream projects.

The [RDE outlet-traction example](../../examples/outlet-traction.json) is the existing executable adapter. Full native solver archives remain in [MachAtlas](https://github.com/hengyuhang61-creator/machatlas/tree/main/research/viscous-outlet), rather than being duplicated here.

## Provenance and boundaries

45 files (replay scripts, tests, fixtures, skills, offline casebook, license and notices) were copied byte for byte and checked against original Git blob SHAs. The original independent marketing README, promotion files, media and repository deployment configuration were not imported; they remain in the historical repository. This is a selective pinned snapshot, not a Git-history merge or a new release. The [MIT license](LICENSE) and original attribution apply. RDE's root CI tests the standalone replays; no separate Pages deployment is introduced. Integrated CI must be verified before merging.
