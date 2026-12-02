import json
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest
from scipy.optimize import check_grad
from scipy.spatial.distance import cdist

from heav8_phase1b.data import DEV, PROTOCOL_SHA, confirmation_guard, digest, group_recipes
from heav8_phase1b.models import ST, features, fit_scalar
from heav8_phase1b.mogp import covariance, fit_multi, objective
from heav8_phase1b.selection import Engine, Prediction, execute, improves, mixture, shared_configs, winner
from heav8_phase1b.splits import derive, folds, grouped_values, split_manifest


def toy(n=15):
    rng = np.random.default_rng(9)
    x = rng.normal(size=(n, 3))
    y = np.column_stack([5*x[:,0] + x[:,1], x[:,0]**2, x[:,1] - x[:,2]])
    return x, y, np.asarray([f"G{i:02}" for i in range(n)])


def test_frozen_protocol_bytes():
    assert digest("protocols/PHASE_IB_v1.1.md") == PROTOCOL_SHA


def test_fold_group_isolation_and_reproducibility():
    _,_,groups = toy()
    groups = np.repeat(groups, [1+(i%3==0) for i in range(len(groups))])
    parts = list(folds(groups,5,42))
    for train,test in parts:
        assert not set(groups[train]) & set(groups[test])
    assert sorted(np.concatenate([v for _,v in parts]).tolist()) == list(range(len(groups)))
    assert [set(groups[v]) for _,v in parts] == [set(groups[::-1][v]) for _,v in folds(groups[::-1],5,42)]


def test_known_batch_links_and_recipe_repeat():
    raw = pd.DataFrame({"row_id": ["r1","r2","r3","r4"],"power":[1.,1.,2.,3.],"speed":[1.]*4,"feed":[1.]*4,
                        "HV":[10.,18.,20.,30.],"dilution":[.2]*4,"aspect":[4.]*4,
                        "specimen_id":["S1","S1","S2","UNKNOWN"],"batch_id":["UNKNOWN","B","B","UNKNOWN"]})
    runs,recipe = group_recipes(raw,"D02")
    assert len(recipe)==3
    assert recipe.n_runs.tolist()==[2,1,1]
    assert recipe.HV.iloc[0]==14
    assert runs.split_group_id.tolist()[:3] == [runs.split_group_id.iloc[0]]*3


def test_scaler_fit_never_consumes_extreme_test():
    x,y,_ = toy()
    model = fit_scalar(x[:9],y[:9,0],("ridge",1),1,Path("."))
    model.predict(x[9:] * 1e6)
    np.testing.assert_allclose(model.x.mean_, x[:9].mean(axis=0))
    assert model.y.mean_[0] == pytest.approx(y[:9,0].mean())


def test_only_registered_process_fields_consumed():
    x,_,_ = toy()
    raw = pd.DataFrame(np.exp(x),columns=["power","speed","feed"])
    np.testing.assert_allclose(features(raw,"D02"),features(raw.assign(HV=123,porosity=99),"D02"))
    with pytest.raises(KeyError):
        features(raw.rename(columns={"feed":"hardness_leak"}),"D02")


def test_outer_label_no_prediction_interface_and_cascade_audit():
    x,y,g = toy()
    cfg = ("cascade",(1,2),("ridge",1),("ridge",1))
    engine = Engine(Path("."),"D02",False)
    actual = engine.predict(x[:11],y[:11],g[:11],x[11:],cfg,7,8,{"phase":"test"}).mean
    y[11:] = 1e10
    future = engine.predict(x[:11],y[:11],g[:11],x[11:],cfg,7,8,{"phase":"test"}).mean
    np.testing.assert_array_equal(actual,future)
    for record in engine.fit_log:
        scope = record["scope"]
        if scope.get("role")=="cross_fit":
            assert not set(scope["heldout"]) & set(record["groups"])
            assert not set(g[11:]) & set(record["groups"])


def test_inner_holdout_auxiliary_labels_do_not_leak():
    x,y,g = toy(12)
    val = next(iter(folds(g,3,derive(42,0,1))))[1]
    cfg = ("cascade",(1,2),("ridge",1),("ridge",1))
    a = Engine(Path("."),"D02",False).inner(x,y,g,[cfg],42,0,"test")
    y[val,1:] += 1e5
    b = Engine(Path("."),"D02",False).inner(x,y,g,[cfg],42,0,"test")
    np.testing.assert_array_equal(a[cfg][1][val],b[cfg][1][val])


def test_config_registry_and_aux_order():
    c,m = shared_configs([(1,),(1,2,3)])
    assert len(c)==8 and len(m)==10
    assert (1,2,3) in [cfg[1] for cfg in c]
    assert all(tuple(sorted(cfg[-1]))==cfg[-1] for cfg in m)


def test_gate_zero_is_identical_and_tie_threshold():
    p = Prediction(np.asarray([1.,2.]),np.ones(2),{})
    assert mixture(p,None,0) is p
    assert improves(97,100)
    assert not improves(97.001,100)
    assert winner([("simple",),("complex",)], {("simple",):(10.09,None,True),
                                               ("complex",):(10.,None,True)})==("simple",)


def test_rank_diagnostic_is_excluded_from_baseline_selection():
    ols=("ols",)
    ridge=("rsm",1)
    assert winner([ols,ridge], {ols:(1.,None,False),ridge:(2.,None,True)})==ridge


def test_mogp_no_shared_equivalence():
    x,y,_=toy(9)
    np.testing.assert_allclose(
        fit_multi(x[:7],y[:7],0,0,42,Path(".")).predict(x[7:])[0][:,0],
        fit_scalar(x[:7],y[:7,0],ST,42,Path(".")).predict(x[7:])[0],atol=1e-10)


def test_mogp_gradient_psd_and_small_noise():
    x,y,_=toy(6)
    rows,tasks=np.where(np.isfinite(y))
    distance=cdist(x[rows],x[rows])
    parameters=np.r_[0.,np.tile([0.,0.,np.log(1e-4)],3),[.1,-.2,.15]]
    cov = covariance(parameters,distance,tasks,3,1e-8)[0]
    assert np.allclose(cov,cov.T)
    assert np.min(np.linalg.eigvalsh(cov))>0
    np.linalg.cholesky(cov)
    result=check_grad(lambda t: objective(t,distance,tasks,3,y.ravel(),1e-8,1)[0],
                      lambda t: objective(t,distance,tasks,3,y.ravel(),1e-8,1)[1],parameters)
    assert result<2e-5


def test_mogp_duplicates_missing_labels_observational_variance():
    x,y,_=toy(8)
    x[2]=x[1]
    y[0,2]=np.nan
    model=fit_multi(x,y,.25,1,0,Path("."))
    mean, sd = model.predict(x)
    assert np.isfinite(mean).all() and (sd>0).all()


def test_confirmation_guard_sealed(tmp_path):
    with pytest.raises(PermissionError,match="sealed"):
        confirmation_guard(tmp_path)


def test_confirmation_guard_detects_changes(tmp_path):
    item=tmp_path/"test.json"
    item.write_text("{}")
    (tmp_path/"dev_freeze.json").write_text(json.dumps({"protocol_sha":PROTOCOL_SHA,
                                                    "files":{"test.json":digest(item)}}))
    confirmation_guard(tmp_path)
    item.write_text("[]")
    with pytest.raises(PermissionError,match="mismatch"):
        confirmation_guard(tmp_path)


def test_grouped_error_equal_weight_and_no_pseudoreplication():
    np.testing.assert_allclose(grouped_values([1.,3.,15.],np.array(["A","A","B"])),[2.,15.])


def test_split_scope_seed_and_infeasible():
    assert derive(42,0,2,0)!=derive(42,0,2,1)
    with pytest.raises(ValueError,match="INFEASIBLE"):
        list(folds(["a","b"],3,42))


def test_assignment_manifest_total():
    manifest=json.loads(Path("phase1b/configs/splits/dev.json").read_text())
    assert tuple(manifest)==DEV
    for assignment in manifest.values():
        assert len(assignment)==5
        for partitions in assignment.values():
            assert len(partitions)==5
            for p in partitions:
                assert set(p["train"]).isdisjoint(p["test"])
                for inner in p["inner"]:
                    assert set(inner["train"]).isdisjoint(inner["test"])
                    for final in inner["cascade_oof"]:
                        assert set(final["train"]).isdisjoint(final["test"])
                        assert set(final["train"]) | set(final["test"]) == set(inner["train"])


def test_toy_end_to_end_real_fit():
    x,y,g = toy(11)
    engine = Engine(Path("."),"D02",tab=False)
    out, selection = execute(engine,x[:8],y[:8],g[:8],x[8:],42,0)
    for name in ("BASE","C0","C1","C2","C3","SELECT"):
        assert np.isfinite(out[name].mean).all()
    assert len(engine.trials)>100 and len(engine.fit_log)>100
    assert "family" in selection["SELECT"]


def test_frozen_phase_one_core_hashes():
    hashes={"HEA25":"9a136137a6dda46ab2c0ad60c26b94114974ab4e7adfae6840b91b99d17b343c",
            "HEA16":"57f6e579da5c0ee6275a977d151b019218989be38931018f581975233374b48f"}
    for name,sha in hashes.items():
        assert digest("data/processed/"+name+".csv")==sha
