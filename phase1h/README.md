# Phase I-H reproduction

Run from this worktree in Python 3.12. Install the exact requirements and place the Phase I-G checked Zenodo tables under the sibling phase1g_worktree/phase1g/local. Place Testing.zip and Ti_oa.xml in the corresponding sibling phase1e_worktree/phase1e/local. Phase I-G verifies Zenodo files and AIMEN and I-E verifies the Lee XML. No source values are fetched by CI.

```text
python -m pip install -r phase1h/requirements.txt
python -m unittest phase1h.test_phase1h -v
python -m phase1h.evaluate scalar
python -m phase1h.evaluate tab
python -m phase1h.evaluate aggregate
python -m phase1h.evaluate transformed
python -m phase1h.design
python -m phase1h.pressure
python -m phase1h.diagnostics
```

TabPFN uses the existing offline installation (tabpfn 10.3.0, torch 2.9.1+cpu) and checksum-verified 3.5 Fast checkpoint in the repository's main working folder at data/raw/weights. OPENBLAS_NUM_THREADS, MKL_NUM_THREADS and OMP_NUM_THREADS were set to 1 for the timed main fits. Aggregate can be reproduced from the supplied per-recipe files. Source files, per-recipe predictions, policy traces and manifests stay local. Model inputs and group membership correspond to declared pre-process conditions. Phase I-H never consumes post-build auxiliary response values as predictors.

The mathematical evaluation tests include only generic arrays and need neither data nor TabPFN weights. Formal fold-averaged results use per-response pooled OOF conditions and separate nested subset holdouts. The CSVs with per-fold latent/observed variance and process axes provide the auditable link from posterior to aggregate. Review the [research report](reports/phase1h_research_report_zh.md).
