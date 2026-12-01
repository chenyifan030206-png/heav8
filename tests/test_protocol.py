import numpy as np
import pandas as pd
import pytest
from sklearn.base import clone

from heav8.active import acquisition, initial_groups, normalize
from heav8.benchmark import fit_event, load_dataset, select
from heav8.data import connected_groups
from heav8.features import transform, inverse_f2
from heav8.functional import U, predict, score
from heav8.models import configurations, fit, gp_kernel
from heav8.splits import TARGETS, partition

@pytest.mark.parametrize("dataset",TARGETS)
def test_all_frozen_folds_group_safe(dataset):
    frame, targets = load_dataset(dataset)
    for target, repeats in targets.items():
        for outer in repeats.values():
            expected = set(frame.index[frame[target].notna()])
            covered = []
            for split in outer:
                train,test = (frame.loc[split[key]] for key in ("train","test"))
                assert set(train.split_group_id).isdisjoint(test.split_group_id)
                covered.extend(test.index)
                for inner in split["inner"]:
                    tr,va = (train.loc[inner[key]] for key in ("train","test"))
                    assert set(tr.split_group_id).isdisjoint(va.split_group_id)
                    assert set(tr.index)|set(va.index)==set(train.index)
            assert set(covered)==expected
            assert len(covered)==len(expected)

def test_units():
    f,_=load_dataset("HEA25")
    r=f.iloc[0]
    assert r.v_mm_s==480/60
    assert r.W_mm==pytest.approx(2539.11/1000)
    assert r.H_mm==pytest.approx(518.05/1000)
    assert r.dilution_fraction==pytest.approx(36.96/100)
    f,_=load_dataset("HEA16")
    r=f.iloc[0]
    assert r.P_W==2100
    assert r.feed_g_s==pytest.approx(9.76/60)

def test_duplicate_injection_connected_and_shuffle_stable():
    frame=pd.DataFrame({"track_id":list("abcdef"),"recipe":[1,1,2,3,4,5],
        "coupon_id":["a","b","b",None,None,None],"batch_id":[None]*6})
    frame["split_group_id"]=connected_groups(frame,["recipe"])
    assert frame.split_group_id[:3].nunique()==1
    assert partition(frame,3,42)==partition(frame.sample(frac=1,random_state=7),3,42)

@pytest.mark.parametrize("dataset",["HEA25","HEA16","IN71820"])
def test_invertibility_and_allowlist(dataset):
    frame,_=load_dataset(dataset)
    original=transform(frame,"F2")
    altered=frame.copy()
    for column in frame.columns.difference(["P_W","v_mm_s","feeder_rpm","feed_g_s"]):
        altered[column]="POISON"
    assert np.array_equal(original,transform(altered,"F2"))
    np.testing.assert_allclose(inverse_f2(original),np.exp(transform(frame,"F1")))

def test_fold_local_scaling():
    x=np.array([[1.,2],[2,2],[3,2]])
    y=np.array([1.,2,4])
    fitted=fit(x,y,"M1",{"alpha":1},42)
    assert fitted.x_scaler.mean_.tolist()==[2,2]
    assert fitted.y_scaler.mean_[0]==pytest.approx(7/3)
    assert fitted.keep.tolist()==[True,False]
    fitted.predict(np.array([[900.,800]]))
    assert fitted.x_scaler.mean_.tolist()==[2,2]

def software_only_records():
    """Deterministic records for CI only."""
    track_ids=[f"SOFTWARE_ONLY_{i:02}" for i in range(20)]
    i=np.arange(len(track_ids))
    frame=pd.DataFrame({"track_id":track_ids,"split_group_id":track_ids,
                        "P_W":800+20*i,"v_mm_s":7+i%4,"feeder_rpm":3+i%3,
                        "HV":300+3*i+i%5},index=track_ids)
    outer=partition(frame,5,42)[0]
    from heav8.splits import inner_seed
    outer["inner_seed"]=inner_seed(42,0)
    outer["inner"]=partition(frame.loc[outer["train"]],3,outer["inner_seed"])
    return frame,outer

def test_outer_label_poison_invariant():
    frame,split=software_only_records()
    def run(data):
        train=data.loc[split["train"]]
        query=data.loc[split["test"]]
        params,idx,_=select(train,"HV","M1","F2",split["inner"],42,lambda _:None)
        return idx,fit_event(train,query,"HV","M1","F2",params,42)[0]
    a,base=run(frame)
    frame.loc[split["test"],"HV"]=1000000000
    b,poison=run(frame)
    assert a==b
    np.testing.assert_array_equal(base,poison)

@pytest.mark.parametrize(("model","count"),[("M1",5),("M2",5),("M3",24),("M4",18),("M5",24),("M6",6),("M9",6)])
def test_locked_count(model,count):
    assert len(configurations(model))==count

def test_structured_kernel_clone_gradient():
    x=np.random.default_rng(42).normal(size=(6,3))
    k=clone(gp_kernel("M9",{"w":.25,"interaction":True},3))
    matrix,gradient=k(x,eval_gradient=True)
    assert gradient.shape==(6,6,5)
    assert np.linalg.eigvalsh(matrix).min()>0
    np.testing.assert_allclose(np.diag(matrix),k.diag(x))

def test_profile_heldout_geometry_poison():
    frame,_=load_dataset("IN71820")
    train,query=frame.iloc[:10],frame.iloc[10:12].copy()
    x=transform(train,"F1")
    # SOFTWARE_ONLY test response, confined to this test.
    y=np.outer(np.arange(10),1-4*U**2)
    pred,sd=predict("separable",x,y,transform(query,"F1"),42,.5)
    query.loc[:,["W_mm","H_mm","A_add_mm2"]]=1000000000
    altered,_=predict("separable",x,y,transform(query,"F1"),42,.5)
    np.testing.assert_array_equal(pred,altered)
    assert sd.shape==pred.shape
    assert score(pred,pred).max()==0

def test_active_initial_and_policy_deterministic():
    x=normalize(np.arange(30).reshape(10,3))
    a,d=initial_groups(x,300)
    b,_=initial_groups(x,300)
    assert a==b and len(set(a))==6
    p=np.array([[.5,.5],[.99,.99]])
    sd=np.ones(p.shape)
    scores=acquisition(p,sd,np.ones(2),"entropy_variance",np.random.default_rng(1))
    assert scores.argmax()==0
    assert (d.diagonal()==0).all()


def test_structured_constant_coordinate_does_not_enter_prediction():
    x=np.array([[1.,2,0],[2,3,0],[3,1,0],[4,4,0]])
    model=fit(x,[1,3,2,4],"M9",{"interaction":False,"w":.5},42)
    mean,sd=model.predict([[2.,3,1000],[2.,3,-1000]])
    assert mean[0]==mean[1]
    assert sd[0]==sd[1]

def test_stress_purges_known_shared_groups():
    from heav8.diagnostics import stress_splits
    data=pd.DataFrame({"power":[1,2,2,3],"split_group_id":["a","a","b","c"]})
    split={level:(tr,te) for level,tr,te in stress_splits(data,"power")}
    assert set(split[1][0].split_group_id)=={"b","c"}
    assert set(split[2][0].split_group_id)=={"c"}

def test_residual_branch_requires_independently_sourced_density():
    from heav8.residual import eligibility
    frame,_=load_dataset("IN71820")
    assert "rho_g_mm3" in eligibility(frame)

@pytest.mark.parametrize(("model","params"),[
    ("M6",{"ard":False,"shape":"m32"}),("M9",{"interaction":False,"w":.5})])
def test_active_unqueried_label_poison_does_not_change_acquisition(model,params):
    from heav8.active import fit_revealed,probability
    rng=np.random.default_rng(42)
    x=rng.normal(size=(10,3))
    y=rng.normal(size=(10,1))
    observed=[0,1,3,5,6,7]
    hidden=[2,4,8,9]
    def policy(values):
        gp,=fit_revealed(x,values,observed,model,params,100)
        mean,sd=gp.predict(x[hidden])
        probs=probability(mean,sd,-.5,.5)[:,None]
        return acquisition(probs,sd[:,None],np.ones(4),"entropy_variance",rng)
    scores=policy(y)
    y[hidden]+=1_000_000
    np.testing.assert_array_equal(policy(y),scores)

def test_frozen_split_and_processed_manifests():
    import json
    from pathlib import Path
    from heav8.data import digest
    for filename in ("data/manifests/processed.json","configs/splits/manifest.json"):
        for path,sha in json.loads(Path(filename).read_text()).items():
            assert digest(Path(path))==sha

def test_learning_inner_seed_is_frozen_outer_fold_seed(monkeypatch,tmp_path):
    import pandas as pd
    from heav8 import learning
    frame,split=software_only_records()
    spec = {"HV":{"42":[split]}}
    monkeypatch.setattr(learning,"load_dataset",lambda dataset:(frame,spec))
    learning.learning(tmp_path/"curve",["HEA25"],["M1"])
    log=pd.read_csv(tmp_path/"curve"/"outer_fits.csv")
    assert set(log.seed)=={spec["HV"]["42"][0]["inner_seed"]}
    assert set(log.subset_seed)==set(range(100,110))
    assert log.reused_identical_fit.any()

