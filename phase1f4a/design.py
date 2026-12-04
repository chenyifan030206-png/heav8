"""Theory-only fixed virtual pool; evaluates each auxiliary measurement individually."""
import numpy as np
from .common import write,CFG
from .oracle import make_task
from .information import information
from phase1f4.contracts import Query,Context
from phase1f4.models import Model,physical_directions
from phase1f4.synthetic import NODE

def run():
    rows=[]
    labels=("strict_zero","strong_support_control","global")
    for j,mechanism in enumerate(labels):
        # x is the registered abstract log-P / log-speed / log-feed coordinate.
        q,y,k,noise,d,pair,rho,world=make_task(CFG["control_seed"]+500+j,mechanism,"controls")
        history=np.flatnonzero((q.recipe<4)&(q.response>=2))
        anchors=[(-.25*v/np.linalg.norm(v),.25*v/np.linalg.norm(v)) for v in physical_directions()]
        x=np.vstack([q.x, *[np.vstack([a,a,b,b]) for a,b in anchors],np.zeros((2,3))])
        r=np.r_[q.response,np.tile([2,4,2,4],3),[2,4]]
        full=Query(x,np.arange(len(x)),r)
        k=world._kernel(full,full,NODE,rho,pair)
        noise=np.repeat(noise[0],len(x))
        candidates=np.flatnonzero((q.recipe>=8)&(q.response<2))
        all_tr=np.arange(len(q.x),len(x))
        for c in candidates:
            a,_,_,p,d,lat,_=information(k,noise,all_tr,history,np.array([c]))
            for i,axis in enumerate(("E","M","S","center")):
                for resp in ("UTS","EL"):
                    ix=0 if resp=="UTS" else 1
                    w=np.zeros(len(all_tr))
                    if axis=="center":w[12+ix]=1
                    else:w[4*i+ix]=-1/.5;w[4*i+ix+2]=1/.5
                    before=w@lat@w
                    delta=w@d@w
                    rows.append(dict(mechanism=mechanism,candidate=f"virtual-{c}",aux_response=q.response[c],
                                     target=resp,functional=axis,latent_prior_to_candidate_variance=before,
                                     variance_reduction=delta,relative_reduction=delta/before))
    write("virtual_information_design.csv",rows)
if __name__=="__main__":run()
