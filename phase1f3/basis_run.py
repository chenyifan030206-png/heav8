"""Independent controlled basis comparison at matched variance and matched df."""
import numpy as np
from .common import CFG,write
from .simulation import generate,CASES
from .prior_ensemble import Basis
from .diagnostics import qr_predict
from .posterior_mixture import Mixture
def run():
    out=[]
    for j,case in enumerate(CASES):
        for run in range(8):
            seed=37071+j*100+run
            batch,y=generate(seed,case)
            base=np.arange(0,75,5)
            raw,phy=batch.raw[base],batch.physical[base]
            order=np.random.default_rng(seed).permutation(len(raw));test=order[8:]
            for shot in CFG["shots"]:
                i=order[:shot]
                for d in CFG["basis_dimensions"]:
                    a=Basis(raw[i],"P2",d)
                    candidates=[("generic_variance",a,raw),("process_variance",Basis(phy[i],"P3",d),phy),
                                ("process_df",Basis(phy[i],"P3",d,a.df()),phy)]
                    for name,b,x in candidates:
                        z=b.features(x)
                        z=np.column_stack([np.ones(len(z))*.45,z])
                        for t in (2,3,4):
                            center=y[i,t].mean();scale=max(y[i,t].std(),.05)
                            tmu,tc,_,_=qr_predict(z[i],(y[i,t]-center)/scale,z[test],np.zeros(z.shape[1]),
                                                  np.eye(z.shape[1]),np.eye(shot)*.15**2)
                            pred=Mixture([1],[tmu*scale+center],[(tc+np.eye(len(test))*.15**2)*scale**2])
                            vals=pred.scores(y[test,t])
                            out.append(dict(case=case,seed=seed,shot=shot,target=t,view=name,dimension=d,train_rank=z.shape[1]-1,
                                            effective_df=b.df(),kernel_mean_diag=np.mean(np.sum(z[i,1:]**2,axis=1)),**vals))
    write("basis_predictive_comparison.csv",out)
if __name__=="__main__":run()
