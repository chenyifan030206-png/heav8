# HEA_v8 Phase I reproduction

The immutable protocol is the root README at 395cc5b2f861285545821217fde146f5576360a1. The branch uses Python 3.12 on Windows with one BLAS thread. Reproduce from a clean checkout of this branch.

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.lock
$env:OMP_NUM_THREADS = "1"
$env:OPENBLAS_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
.venv/Scripts/python -m pytest -q
.venv/Scripts/python -m heav8 benchmark --out reports/phase1/run-reproduction --datasets HEA25 HEA16 --seeds 42 --models M6 M9
```

Select Python 3.12 when creating the environments. The archived official weights are fetched by verified revision and SHA-256 into the ignored raw directory. Review the official license documents under the links in the checkpoint manifest before downloading.

```powershell
.venv/Scripts/python scripts/fetch_sources.py --weights
python -m venv .venv-tabpfn
.venv-tabpfn/Scripts/python -m pip install -r requirements-tabpfn.lock --extra-index-url https://download.pytorch.org/whl/cpu
.venv-tabpfn/Scripts/python -m heav8 benchmark --out reports/phase1/run-tabpfn-reproduction --datasets HEA25 HEA16 --seeds 42 --models M8-Fast M8 M7
```

For the source audit, use `scripts/fetch_sources.py` without arguments, then `python -m heav8 audit` and `python -m heav8 freeze-splits` from a scratch copy with empty processed and split output directories. The audit uses Poppler's `pdftotext`; Figure 4 calibration uses `pdftoppm`. The numeric files and fold hashes are already frozen in the branch, so the primary reproducibility check does not need to fetch publisher pages. Source HTML may change even when the source tables are unchanged. The fetch script reports an exact byte mismatch if the live publisher version differs.

The following commands run distinct Phase I outputs. Use a new output directory each time. The benchmark accepts dataset, model, target, seed and fold filters to partition independent work.

```powershell
.venv/Scripts/python -m heav8 benchmark --out reports/phase1/run-aux-reproduction --datasets IN71820 SS316L45 --models M0 M1 M2 M3 M4 M5 M6 M9
.venv/Scripts/python -m heav8 learning-curves --out reports/phase1/run-curves-reproduction --models M1 M6 M9
.venv-tabpfn/Scripts/python -m heav8 learning-curves --out reports/phase1/run-curves-fast-reproduction --models M8-Fast
.venv/Scripts/python -m heav8 functional --out reports/phase1/run-functional-reproduction
.venv/Scripts/python -m heav8 active-replay --out reports/phase1/run-active-reproduction
.venv/Scripts/python -m heav8 null --out reports/phase1/run-null-reproduction --datasets HEA25
.venv/Scripts/python -m heav8 stress --out reports/phase1/run-stress-reproduction
.venv/Scripts/python -m heav8 report --out reports/phase1/reproduction-summary
```

The report reads both archived `run-*.zip` artifacts and local `run-*` directories. Preserve a single analysis cohort when reproducing a frozen report. Nested pipeline selection uses inner MAE and records the selected family per fold. Reported scientific comparisons require full outer track coverage. For exact run inputs, consult each archive's execution, predictions and trial files.
