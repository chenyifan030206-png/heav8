"""Same generator, seeds, held recipes and stage as F3. Model is the corrected interface."""
import numpy as np
from scipy.spatial.distance import cdist
from phase1f3.simulation import generate,CASES
from phase1f3.common import CFG as PREVIOUS
from phase1f3.sharing_guard import guarded
from .common import write
from .contracts import Context,Query,QueryEvidence
from .models import Model
from .synthetic import NODE
from .metrics import merge

def run():
    out=[]
    for j,case in enumerate(CASES):
        for i in range(PREVIOUS["stress_replicates"]):
            seed=PREVIOUS["stress_seed"]+j*100+i
            raw,_=generate(seed,case)
            order=np.random.default_rng(seed).permutation(15);test=order[8:]
            q=Query(raw.raw,raw.recipe,raw.response)
            for shot in (4,8):
                train=order[:shot];a=np.isin(q.recipe,train)
                b=np.isin(q.recipe,test)&(q.response>=2)
                t=q.take(b)
                ca=np.isin(q.recipe,test)&(q.response<2)
                e=QueryEvidence(Context(q.take(ca),raw.y[ca]),raw.mode[ca],np.ones(ca.sum(),bool))
                for mode in PREVIOUS["stress_modes"]:
                    def model(which,h):
                        return Model().fit(h,mode,dict(nodes=[NODE],joint_t=True,rhos=[which],direction=np.eye(q.x.shape[1])[0],
                                                      global_=False,**{"global":True}))
                    history=Context(q.take(a),raw.y[a])
                    m=[model(r,history) for r in (0.,.6,-.6)]
                    pp=[z.predict_observation(t,e) for z in m]
                    ee=[]
                    for g in train:
                        tr=a&(q.recipe!=g);ts=(q.recipe==g)&(q.response>=2)&np.isfinite(raw.y)
                        if not ts.any():continue
                        tc=(q.recipe==g)&(q.response<2)
                        eh=QueryEvidence(Context(q.take(tc),raw.y[tc]),raw.mode[tc],np.ones(tc.sum(),bool))
                        h=Context(q.take(tr),raw.y[tr]);qq=q.take(ts)
                        ee.append([model(r,h).predict_observation(qq,eh).log_density(raw.y[ts])/ts.sum() for r in (0.,.6,-.6)])
                    trainx=q.x[a]
                    scale=np.maximum(trainx.std(0),1e-7)
                    # For the F3 replay only, reproduce its batch-wide support rule.
                    dist=cdist(t.x/scale,trainx/scale).min(1).max()
                    w,why=guarded(np.asarray(ee).reshape(-1,3),dist)
                    from scipy.special import softmax
                    cw=softmax([z.diagnose()["conditional_log_evidence"][0] for z in m])
                    variants={"zero":pp[0],"W0_matched_corrected":merge(pp,cw),"W2_global_corrected":merge(pp,w)}
                    for name,distx in variants.items():
                        for resp in (2,3,4):
                            ix=t.response==resp;truth=raw.y[b][ix]
                            out.append(dict(case=case,seed=seed,shot=shot,mode=mode,model=name,target=resp,reason=why,**distx.marginal(ix).scores(truth)))
    write("f3_matched_replay.csv",out)
if __name__=="__main__":run()
