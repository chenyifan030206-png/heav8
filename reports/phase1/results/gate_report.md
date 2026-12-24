# Phase I gates

**EXPLORATORY_NUMERIC_FAIL**

| Gate | Status | Evidence |
|---|---|---|
| G0 | PASS | Audited core tables, 28 offline tests, clean reproduction PASS. |
| G1 | FAIL | Mean within-dataset relative MAE and group-subset gates evaluated at predeclared thresholds. |
| G2 | FUNCTIONAL_UNPROVEN | Best functional GP improvement vs independent-location GP is 0.86%. Geometry proxy only. |
| G3 | FAIL | Finite-pool replay. Entropy plus variance compared with the matched random and maximin policies. |

| Dataset / comparison | Seed 42 gain | Five-repeat median | Complete repeats |
|---|---:|---:|---:|
| HEA25/M6/F1 | -5.71% | -6.42% | 5 |
| HEA25/M6/F2 | 2.31% | -8.97% | 5 |
| HEA16/M6/F1 | -81.07% | -56.71% | 5 |

Learning-curve gain vs GP F1 at 8 and 10 groups

- 8 groups. -6.09% on 200/200 matched evaluations.
- 10 groups. -2.43% on 200/200 matched evaluations.

G3 replay accounting

- entropy vs random median gain = -0.01483253633622561
- entropy vs maximin median gain = -0.007000665439951925
- both joint classes = True
- matched replays = 100

Review this report before any Phase II decision.
