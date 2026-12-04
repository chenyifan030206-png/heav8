"""Fixed-budget comparisons in normalized coordinates. No alloy response data."""
import csv
from itertools import combinations, product
from pathlib import Path
import numpy as np

OUT = Path(__file__).resolve().parent / "budget"
ZERO = np.zeros((1, 3))
AXES = np.eye(3)
CORNERS = np.array(list(product((-.75, .75), repeat=3)))
CORE = np.vstack([ZERO, .5*AXES, -.5*AXES])
TRACK_VALIDATION = .8*CORNERS[[1, 4, 6, 7]]
POOL = np.array(list(product((-.75,-.375,0.,.375,.75), repeat=3)))
INTERIOR = np.array(list(product(np.linspace(-.675,.675,11), repeat=3)))
NOISE = (.1,.3,.6)


def basis(z):
    e,m,s = z.T
    return np.c_[np.ones(len(z)),z,z*z,e*m,e*s,m*s]


def greedy(method):
    points = CORE.copy()
    remaining = [p for p in POOL if not np.any(np.all(points==p,axis=1))]
    for _ in range(5):
        if method == "maximin":
            scores = [np.linalg.norm(points-p,axis=1).min() for p in remaining]
        else:
            a = basis(points)
            info = a.T@a + 1e-6*np.eye(10)
            scores = [np.linalg.solve(info,f)@f for f in basis(np.array(remaining))]
        # Symmetric candidates are tied up to numerical linear-algebra error.
        # A fixed coordinate order makes the selected design platform-independent.
        best = np.max(scores)
        tied = np.flatnonzero(np.isclose(scores,best,rtol=1e-8,atol=1e-12))
        points = np.vstack([points, remaining.pop(int(tied[0]))])
    return points


def describe(design):
    a = basis(design)
    rank = np.linalg.matrix_rank(a)
    return dict(linear_rank=np.linalg.matrix_rank(a[:,:4]),
                linear_condition=np.linalg.cond(a[:,:4]), quadratic_rank=rank,
                quadratic_condition=np.linalg.cond(a) if rank==10 else "INF",
                quadratic_logdet=np.linalg.slogdet(a.T@a)[1] if rank==10 else "NA")


def track_budget():
    summaries, points = [], []
    for method,initial in (("phase1h",np.vstack([CORE,CORNERS[[0,2,3,5,7]]])),
                           ("maximin",greedy("maximin")),("D_optimal",greedy("D_optimal"))):
        repeats=np.repeat(initial[[0,1]],2,axis=0)
        train=np.vstack([initial,repeats])
        pair_dist=[np.linalg.norm(a-b) for a,b in combinations(initial,2)]
        coverage=np.linalg.norm(INTERIOR[:,None]-initial[None],axis=2).min(axis=1)
        clear=set(map(tuple,train)).isdisjoint(map(tuple,TRACK_VALIDATION))
        endpoint=[sum(np.count_nonzero(a-b)==1 and a[j]!=b[j] for a,b in combinations(initial,2)) for j in range(3)]
        summaries.append(dict(design=method,n_initial=len(initial),additional_repeats=len(repeats),
                              prospective=len(TRACK_VALIDATION),dev_independent_recipes=len(initial),
                              validation_disjoint=clear,reference_initial_plus_repeats=3,matched_E=endpoint[0],
                              matched_M=endpoint[1],matched_S=endpoint[2],min_pair_distance=min(pair_dist),
                              interior_mean_distance=coverage.mean(),interior_p90_distance=np.quantile(coverage,.9),
                              interior_max_distance=coverage.max(),**describe(train)))
        for name,group in (("DEV_INITIAL",initial),("DEV_REPEAT",repeats),("PROSPECTIVE",TRACK_VALIDATION)):
            for i,p in enumerate(group,1):
                points.append(dict(design=method,role=name,slot=i,E=p[0],M=p[1],S=p[2]))
    return summaries,points


def multilayer_budget():
    """Fixed-effects cell means and optional two-batch intercept, no response labels."""
    rows=[]
    for mode in ("two_by_two","four_by_one"):
        prospective = [6,6,7,7] if mode=="two_by_two" else [6,7,8,9]
        for block in ("same_block","separate_unbridged","pre_freeze_reference_bridge","prospective_reference_replacement"):
            dev_batches=[0]*8
            val_batches=[int(block!="same_block")]*4
            val=prospective.copy()
            if block=="pre_freeze_reference_bridge":
                dev_batches[2]=1
            elif block=="prospective_reference_replacement":
                val[-1]=0
            dev=[0,0,0,1,2,3,4,5]
            ids,batches=np.array(dev+val),np.array(dev_batches+val_batches)
            k=np.max(ids)+1
            a=np.eye(k)[ids]
            if np.any(batches):
                a=np.c_[a,batches]
            contrasts=[]
            for recipe in sorted(set(val)-{0}):
                c=np.zeros(a.shape[1]);c[0],c[recipe]=-1,1
                weights=np.linalg.lstsq(a.T,c,rcond=None)[0]
                estimable=np.linalg.norm(a.T@weights-c)<1e-10
                contrasts.append((recipe,weights@weights if estimable else np.inf))
            labels=np.array([f"{i}-{b}" for i,b in zip(ids,batches)])
            d=np.arange(len(dev))
            dev_cells=len(set(labels[d]))
            for sigma in NOISE:
                for i,var in contrasts:
                    rows.append(dict(validation_design=mode,block_design=block,assumed_manufacturing_sd=sigma,
                       n_builds=len(ids),n_tensile_slots=2*len(ids),dev_reference_builds=3,
                       prefreeze_dev_reference_within_block_df=3-len(set(batches[:3])),
                       development_within_cell_pure_error_df=len(dev)-dev_cells,prospective_reference_builds=val.count(0),
                       prospective_target_builds=4-val.count(0),prospective_target_recipes=len(set(val)-{0}),
                       prospective_within_target_cell_df=4-val.count(0)-len(set(val)-{0}),
                       fixed_effect_rank=np.linalg.matrix_rank(a),fixed_effect_columns=a.shape[1],
                       target_recipe=f"V{i-5}",target_builds=val.count(i),contrast_estimable=bool(np.isfinite(var)),
                       contrast_variance_per_sigma2=var,contrast_se=float(np.sqrt(var)*sigma)))
    return rows


def write(name, rows):
    OUT.mkdir(exist_ok=True)
    with (OUT/name).open("w",newline="",encoding="utf-8") as handle:
        file=csv.DictWriter(handle,fieldnames=list(rows[0]))
        file.writeheader()
        file.writerows(rows)


if __name__=="__main__":
    summary,points=track_budget()
    write("single_track_design_comparison.csv",summary)
    write("single_track_abstract_points.csv",points)
    write("multilayer_block_sensitivity.csv",multilayer_budget())
