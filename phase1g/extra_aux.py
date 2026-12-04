"""Does extra Q-only training improve a fixed tensile-label budget?"""
import numpy as np
from sklearn.model_selection import KFold
from .data import load,X,Y,CONFIG,write
from .analysis import grouped,model,summary

def run():
    frames,*_=load()
    rows=[]
    for domain,f in frames.items():
        for target in Y:
            d=grouped(f,X[domain],[target,"HV"])
            x=d[X[domain]].to_numpy();y=d[target].to_numpy();q=d.HV.to_numpy()
            for seed in CONFIG["seeds"]:
                order=np.random.default_rng(seed).permutation(len(d))
                held=min(max(3,len(order)//5),len(order)-4)
                test=order[-held:];avail=order[:-held]
                for shot in CONFIG["shots"]:
                    if shot>len(avail):continue
                    tr=avail[:shot];extra=avail[shot:]
                    for mode,plus in (("paired_only",np.array([],dtype=int)),("plus_hardness_only",extra)):
                        aux_train=np.r_[tr,plus]
                        z=np.empty(len(tr))
                        for a,b in KFold(3,shuffle=True,random_state=seed).split(tr):
                            train=np.r_[tr[a],plus]
                            z[b]=model("Ridge").fit(x[train],q[train]).predict(x[tr[b]])
                        test_aux=model("Ridge").fit(x[aux_train],q[aux_train]).predict(x[test])
                        pred=model("Ridge").fit(np.c_[x[tr],z],y[tr]).predict(np.c_[x[test],test_aux])
                        rows.append(dict(domain=domain,seed=seed,target=target,shot=shot,
                                         aux_train_groups=len(aux_train),n_test=held,scenario=mode,
                                         tensile_train_groups=";".join(d.group.iloc[tr]),
                                         held_groups=";".join(d.group.iloc[test]),**summary(y[test],pred)))
    write("extra_auxiliary_budget.csv",rows)
if __name__=="__main__":run()
