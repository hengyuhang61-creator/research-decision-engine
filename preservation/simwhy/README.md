# Historical SimWhy preservation (2026-12-02)

This Git bundle preserves the complete reachable Git history of the public main branch and both unmerged PR heads, without promoting their code into RDE main. Original repo: https://github.com/yuhangheng/simwhy

- main: 5abfda58c973454b473d077fe5ebc0c7b22682a7
- PR #5: 5eb1bfeabd038574b419cd55c8461d95db5ed431 https://github.com/yuhangheng/simwhy/pull/5
- PR #6 (stacked on #5): a9c1578d043418ba1871030189d4067fe904401e https://github.com/yuhangheng/simwhy/pull/6

Bundle SHA256: 215b23b46b2e531d45ee4748065e86c953307701f2524f0e2c6bc0877ddf5094

Verified with git bundle verify and exact source ref comparison. Not a scientific validation or a merge approval. Restore using git clone simwhy-main-pr5-pr6.bundle recovered-simwhy, then inspect branches.
