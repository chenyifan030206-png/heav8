"""Offline policies and abstract design budgets. No equipment settings."""
import itertools
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.special import ndtri
from scipy.spatial.distance import cdist
from .evaluate import datasets, exact_pairs, write, LOCAL
from .model import CONFIG, Trend, logged, physical, standard_scale

POLICIES=("random","maximin","D_optimal","c_optimal","GP_multiobjective","target_contrast")


def hypervolume(points, ref):
    active=points[(points>ref).all(axis=1)]
    highest=ref[1]
    volume=0.
    for a,b in active[np.argsort(-active[:,0])]:
        if b>highest:
            volume+=(a-ref[0])*(b-highest)
            highest=b
    return volume


def score_policy(policy, z, a, c, goals, fits, train_targets, operator, rng):
    if policy=="random":
        return rng.random(len(c))
    if policy=="maximin":
        return cdist(z[c],z[a]).min(axis=1)
    if policy in {"D_optimal","c_optimal"}:
        linear=np.column_stack([np.ones(len(z)),z])
        cov=cho_solve(cho_factor(np.eye(linear.shape[1])+linear[a].T@linear[a]),linear[c].T)
        leverage=np.einsum("ij,ji->i",linear[c],cov)
        if policy=="D_optimal":
            return np.log1p(leverage)
        goal_linear=np.column_stack([np.ones(len(goals)),goals])
        return ((operator@goal_linear@cov)**2).mean(axis=0)/(1+leverage)
    if policy=="GP_multiobjective":
        moments=[fit.posterior(query,observation=True).moments() for fit,query in fits]
        mean=np.stack([m for m,_ in moments],axis=1)
        sd=np.stack([np.sqrt(np.diag(v)) for _,v in moments],axis=1)
        ref=train_targets.min(0)-.5*np.maximum(train_targets.std(0),1e-8)
        old=hypervolume(train_targets,ref)
        normal=ndtri(np.array([.125,.375,.625,.875]))
        trial=np.array(list(itertools.product(normal,normal)))
        return np.array([np.mean([hypervolume(np.vstack([train_targets,new]),ref)-old
                                  for new in (m+s*trial)]) for m,s in zip(mean,sd)])
    scores=np.zeros(len(c))
    for fit,query in fits:
        full=np.vstack([goals,query])
        p=fit.posterior(full)
        for w,V,node in zip(p.weights,p.covariances,fit.nodes):
            cross=operator@V[:len(goals),len(goals):]
            noisy=np.diag(V[len(goals):,len(goals):])+(fit.y_scale*node.noise)**2
            scores+=w*(cross*cross).mean(axis=0)/noisy/fit.y_scale**2
    return scores/len(fits)


def acquisition_coordinates(x,domain):
    return x if domain=="synthetic" else physical(logged(x,domain),domain)


def replay_one(x, y, truth, name, domain, seed, noise, group=None):
    config=CONFIG["replay"]
    rng=np.random.default_rng(seed)
    group=np.arange(len(x)).astype(str) if group is None else group
    n=len(x)
    order=rng.permutation(n)
    n_test=min(max(3,n//5),n-config["budget"])
    if n_test<2:
        return [],[]
    if domain=="synthetic":
        # Repeat slots share x=0 and have independent pre-generated noise.
        # All copies stay in the acquisition pool, outside test.
        n_test=12
        non_ref=order[np.any(x[order]!=0,axis=1)]
        q=non_ref[-n_test:]
        reference=np.flatnonzero(np.all(x==0,axis=1))[0]
        available=non_ref[:-n_test]
        initial=np.r_[reference,available[:config["initial"]-1]]
        pool=np.setdiff1d(np.arange(n),q)
    else:
        q,available=order[-n_test:],order[:-n_test]
        initial=available[:config["initial"]]
        pool=available
    assert not set(q)&set(pool)
    z=acquisition_coordinates(x,domain)
    z=(z-z[initial].mean(0))/standard_scale(z[pool])
    pair_pool=list(itertools.combinations(range(len(q)),2))
    exact=[] if domain=="synthetic" else [(list(q).index(a),list(q).index(b))
            for a,b,_,_ in exact_pairs(x,domain) if a in q and b in q]
    if exact:
        pairs=exact
        contrast_type="exact_matched"
    else:
        rank=np.argsort([np.linalg.norm(z[q[a]]-z[q[b]]) for a,b in pair_pool])
        pairs=[pair_pool[i] for i in rank[:min(6,len(rank))]]
        contrast_type="nearby_not_single_axis"
    operator=np.zeros((len(pairs),len(q)))
    for i,(a,b) in enumerate(pairs):
        operator[i,a],operator[i,b]=-1,1
    # Goals are fixed before evaluation and never chosen from the test pool.
    directions=[0,1,3] if domain=="AIMEN" else list(range(min(3 if domain=="synthetic" else 2,z.shape[1])))
    goals=np.repeat(z[initial[0]][None],len(directions)+1,axis=0)
    for i,j in enumerate(directions,1):
        goals[i,j]+=.5
    goal_op=np.column_stack([-np.ones(len(directions)),np.eye(len(directions))])
    # Same initial response units across all policies. Optional true synthetic
    # noise is never used for acquisition or fitting.
    scale=standard_scale(y[initial])
    # In synthetic controls, linearly independent targets use comparable units.
    out,trace=[],[]
    for policy in POLICIES:
        a=initial.copy()
        policy_rng=np.random.default_rng(seed+177)
        for step in range(config["initial"],config["budget"]+1):
            candidates=np.setdiff1d(pool,a)
            fits=[Trend().fit(z[a],y[a,j],"synthetic","physical_anchored",anchor=z[a[0]]) for j in range(2)]
            point=[]; difference=[]; variance=[]
            for fit in fits:
                post=fit.posterior(z[q])
                point.append(post.moments()[0])
                mean,cov=post.linear(operator).moments()
                difference.append(mean)
                variance.append(np.diag(cov))
            target=truth[q]
            diff_rmse=np.sqrt(np.mean(((np.column_stack(difference)-operator@target)/scale)**2))
            train_keys=";".join(group[a])
            out.append(dict(world=name,domain=domain,seed=seed,noise=noise,policy=policy,budget=step,
                            train_groups=train_keys,test_groups=";".join(group[q]),target_kind=contrast_type,
                            pair_count=len(pairs),contrast_std_RMSE=diff_rmse,
                            point_std_RMSE=np.sqrt(np.mean(((np.column_stack(point)-target)/scale)**2)),
                            contrast_standardized_variance=np.mean(np.column_stack(variance)/scale**2)))
            if step==config["budget"] or not len(candidates):
                break
            acquisition_fits=([Trend().fit(z[a],y[a,j],"synthetic","GP_fixed",anchor=z[a[0]])
                               for j in range(2)] if policy=="GP_multiobjective" else fits)
            score=score_policy(policy,z,a,candidates,goals,[(fit,z[candidates]) for fit in acquisition_fits],
                               y[a],goal_op,policy_rng)
            chosen=candidates[np.argmax(score)]
            same=np.any(np.all(np.isclose(z[a],z[chosen],atol=1e-12,rtol=0),axis=1))
            matrix=np.column_stack([np.ones(len(a)),z[a]])
            next_matrix=np.vstack([matrix,np.r_[1,z[chosen]]])
            action=("reference_repeat" if same and np.array_equal(x[chosen],x[a[0]])
                    else "direction_rank_increase" if np.linalg.matrix_rank(next_matrix)>np.linalg.matrix_rank(matrix)
                    else "candidate_learning")
            trace.append(dict(world=name,seed=seed,noise=noise,policy=policy,new_budget=step+1,
                              recipe=group[chosen],action=action,score=float(np.max(score))))
            a=np.r_[a,chosen]
    return out,trace


def run_replay():
    result,trace=[],[]
    for name,x,y,g in datasets():
        valid=np.isfinite(y[:,1:]).all(axis=1)
        x,y,g=x[valid],y[valid,1:],g[valid]
        for seed in CONFIG["replay"]["seeds"]:
            rows,picks=replay_one(x,y,y,name,name,seed,np.nan,g)
            result+=rows
            trace+=picks
    for family in CONFIG["replay"]["synthetic_families"]:
        for seed in CONFIG["replay"]["seeds"]:
            rng=np.random.default_rng(seed+63281)
            x=np.vstack([np.zeros((4,3)),rng.uniform(-1,1,(36,3))])
            slopes=rng.normal(0,.6,(3,2))
            if family=="weak_direction":
                slopes[1:]*=.1
            truth=x@slopes
            if family=="curved":
                truth+=np.c_[np.sin(3*x[:,0])*x[:,1],x[:,2]**2-.5*x[:,0]*x[:,1]]
            for noise in CONFIG["replay"]["noise_sds"]:
                y=truth+rng.normal(0,noise,truth.shape)
                rows,picks=replay_one(x,y,truth,family,"synthetic",seed,noise)
                result+=rows
                trace+=picks
    write("offline_replay_metrics.csv",result)
    write("offline_replay_selections.csv",trace,LOCAL)


def features(z):
    a,b,c=z.T
    return np.c_[np.ones(len(z)),z,z*z,a*b,a*c,b*c]


def conditioned(train, query, noise, variance):
    a,b=features(train),features(query)
    prior=np.diag(variance)
    cross=b@prior@a.T
    factor=cho_factor(a@prior@a.T+noise**2*np.eye(len(a)))
    return b@prior@b.T-cross@cho_solve(factor,cross.T)


def run_budget():
    e=np.eye(3)
    center=np.zeros((1,3))
    local=np.vstack([.5*e,-.5*e[:2]])
    development=np.vstack([np.repeat(center,3,axis=0),local])
    geom=np.array(list(itertools.product((-.75,.75),repeat=3)))
    track_initial=np.vstack([center,.5*e,-.5*e,geom[[0,2,3,5,7]]])
    track_repeat=np.repeat(track_initial[[0,1]],2,axis=0)
    paired=np.repeat(geom[[1,6]],2,axis=0)
    wide=geom[[1,4,6,7]]
    variance=np.array([1]+[1]*3+[.3**2]*6)
    rows=[]
    for scope,train in (("multilayer",development),("single_track",np.vstack([track_initial,track_repeat]))):
        for validation,held in (("two_recipes_two_builds",paired),("four_recipes_one_build",wide)):
            if scope=="single_track" and validation=="two_recipes_two_builds":
                continue
            if set(map(tuple,held))&set(map(tuple,train)):
                # Use reserved interior corners for the track holdout.
                held=.8*held
            z=np.vstack([center,.5*e,held])
            op=np.column_stack([-np.ones(3),np.eye(3),np.zeros((3,4))])
            linear=features(train)[:,:4]
            full=features(train)
            for noise in (.1,.3,.6):
                prior=features(z)@np.diag(variance)@features(z).T
                post=conditioned(train,z,noise,variance)
                prior_diff=np.diag(op@prior@op.T)
                diff=np.diag(op@post@op.T)
                h=np.column_stack([-np.ones(4),np.zeros((4,3)),np.eye(4)])
                cv=h@post@h.T
                n_unique=len(np.unique(held,axis=0))
                obs_var=np.mean(np.diag(cv))+noise**2
                grouped_var=np.mean(np.diag(cv))+noise**2/(4/n_unique)
                for i,axis in enumerate(("E","M","S")):
                    rows.append(dict(scope=scope,validation=validation,n_development=len(train),
                        n_development_recipes=len(np.unique(train,axis=0)),
                        n_validation=len(held),n_validation_recipes=n_unique,axis=axis,noise_sd=noise,
                        linear_rank=np.linalg.matrix_rank(linear),linear_condition=np.linalg.cond(linear),
                        quadratic_rank=np.linalg.matrix_rank(full),
                        quadratic_condition=np.linalg.cond(full) if np.linalg.matrix_rank(full)==10 else np.inf,
                        exact_axis_design_matches=sum(np.count_nonzero(a-b)==1 and a[i]!=b[i]
                          for a,b in itertools.combinations(np.unique(train,axis=0),2)),
                        reference_variance=post[0,0],direction_variance=diff[i],
                        direction_reduction=1-diff[i]/prior_diff[i],future_candidate_vs_latent_ref_variance=obs_var,
                        future_candidate_vs_future_ref_variance=obs_var+noise**2,
                        validation_recipe_mean_variance=grouped_var,
                        validation_max_distance=cdist(geom,np.unique(held,axis=0)).min(axis=1).max(),
                        validation_mean_distance=cdist(geom,np.unique(held,axis=0)).min(axis=1).mean(),
                        known_noise_reference_average_variance=noise**2/(np.all(train==0,axis=1).sum()),
                        validation_coordinates_normalized=";".join(",".join(map(str,a)) for a in held)))
    write("design_budget_comparison.csv",rows)

if __name__=="__main__":
    run_budget()
    run_replay()
