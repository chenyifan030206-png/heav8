"""Frozen generation replay and stage-separated oracle scoring."""
import gzip,json
import numpy as np
from scipy.spatial.distance import cdist
from phase1f4.synthetic import CASES,task,make,DIRECTIONS,NODE
from phase1f4.common import CFG as F4
from phase1f4.models import Model
from phase1f4.contracts import Query,Context,QueryEvidence
from phase1f4.metrics import merge
from phase1f3.posterior_mixture import Mixture
from phase1f2.structured_inference.covariance_reference import condition
from .information import information,stratum,logdet
from .common import CFG,LOCAL,write

CONTROLS=("strict_zero","strength_only","elongation_only","different_directions","known_high_noise",
          "unknown_high_noise","local_mismatch","global","strong_support_control")

def make_task(seed,case,suite):
    rng=np.random.default_rng(seed)
    if suite=="frozen":
        q,y,d,pair,rho=task(seed,case)
        x=rng.normal(0,.65,(15,3))
        if case=="collinear":x[:,2]=x[:,0]+1e-5*x[:,1]
        if case=="extrapolation":x[-7:]+=1.5
        global_corr=False
    else:
        x=rng.normal(0,.65,(15,3))
        if case=="strong_support_control":
            x[:8]=np.r_[np.eye(3)*2.,-np.eye(3)*2.,[[2,2,0],[-2,-2,0]]]
            x[8:]=np.linspace(-.45,.45,7)[:,None]*DIRECTIONS[2]
        q=Query(np.repeat(x,5,axis=0),np.repeat(np.arange(15),5),np.tile(np.arange(5),15))
        d=np.eye(3)[1] if case=="local_mismatch" else DIRECTIONS[2] if case=="strong_support_control" else DIRECTIONS[seed%3]
        pair=(1,4) if case=="elongation_only" else (0,2)
        rho=0. if case=="strict_zero" else .6
        global_corr=case=="global"
    h=q.take(q.recipe<8)
    world=Model().fit(Context(h,np.zeros(len(h.x))),"POST_BUILD",
                      dict(nodes=[NODE],direction=d,rhos=[rho],pairs=[pair],joint_t=True,**{"global":global_corr}))
    k=world._kernel(q,q,NODE,rho,pair)
    if case=="different_directions":
        # Add an orthogonal response block for an EL direction; half amplitudes keep the operator contract.
        world=Model().fit(Context(h,np.zeros(len(h.x))),"POST_BUILD",dict(nodes=[NODE],direction=d,rhos=[rho/2],pairs=[pair],joint_t=True))
        other=Model().fit(Context(h,np.zeros(len(h.x))),"POST_BUILD",dict(nodes=[NODE],direction=DIRECTIONS[1],rhos=[-.3],pairs=[(1,4)],joint_t=True))
        k=world._kernel(q,q,NODE,rho/2,pair)+other._kernel(q,q,NODE,-.3,(1,4))-world._kernel(q,q,NODE,0,pair)
    sd=np.repeat(.40 if case in ("high_noise","known_high_noise","unknown_high_noise") else .15,len(q.x))
    obs=k+np.diag(sd**2)
    simulated=rng.multivariate_normal(np.zeros(len(q.x)),obs)
    if suite=="frozen" and case=="held_function":
        simulated[2::5]=np.sign(x[:,1]+x[:,0]*x[:,2])+rng.standard_t(4,len(x))*.24
        # The replacement channel is independent of the Gaussian block conditional on fixed x.
        ii=q.response==2
        k[ii,:]=0;k[:,ii]=0
        obs=k+np.diag(sd**2)
    if suite=="frozen":
        np.testing.assert_array_equal(q.x,np.repeat(x,5,axis=0))
        np.testing.assert_allclose(y,simulated,atol=1e-12,rtol=0)
    else:y=simulated
    return q,y,k,sd,d,pair,rho,world

def oracle_dist(q,idx,y,k,noise):
    a=k+np.diag(noise**2)
    m,c=condition(y[idx],np.zeros(len(idx)),np.zeros(len(q)),a[np.ix_(idx,idx)],a[np.ix_(q,idx)],a[np.ix_(q,q)])
    return Mixture([1],[m],[c])

def execute():
    LOCAL.mkdir(exist_ok=True)
    ceiling=[];errors=[];projections=[];mechanisms=[]
    with gzip.open(LOCAL/"oracle_metadata.jsonl.gz","wt",encoding="utf-8") as file:
        for suite,cases,n in (("frozen",CASES,F4["development_per_mechanism"]),
                              ("controls",CONTROLS,CFG["control_replicates"])):
            for j,case in enumerate(cases):
                for i in range(n):
                    if suite=="frozen":
                        seed=(F4["held_family_seed"] if case=="held_function" else F4["seed_families"][i%3])+j*1009+i
                    else:seed=CFG["control_seed"]+(CONTROLS.index("known_high_noise") if case=="unknown_high_noise" else j)*101+i
                    q,y,k,sd,d,pair,rho,world=make_task(seed,case,suite)
                    low=q.response<2
                    meta=dict(suite=suite,case=case,seed=seed,input_center=world.center.tolist(),input_scale=world.scale.tolist(),
                              anchors_standard=world.anchors.tolist(),kernel=repr(NODE),response_mean=[0]*5,response_variance=[1]*5,
                              marginal_response_correlation=world.r.tolist(),rho=rho,pair=pair,direction=d.tolist(),
                              observation_noise_sd=sd.tolist(),x=q.x.tolist(),recipe=q.recipe.tolist(),response=q.response.tolist(),
                              latent_covariance=k.tolist(),observation_covariance=(k+np.diag(sd**2)).tolist(),noise_family="Gaussian")
                    if case=="held_function":
                        meta.update(noise_family="UTS replacement: .24 Student-t(df=4); other channels Gaussian",
                                    response_mean=np.where(q.response==2,np.sign(q.x[:,1]+q.x[:,0]*q.x[:,2]),0).tolist(),
                                    response_variance=np.where(q.response==2,.24**2*2,np.diag(k)+sd**2).tolist(),
                                    observation_covariance=(k+np.diag(np.where(q.response==2,.24**2*2,sd**2))).tolist(),
                                    simulated_response_sd_rule="t(df=4) times .24, no additional measurement error for replacement")
                    if case=="different_directions":
                        meta["association_components"]=[dict(rho=.3,pair=pair,direction=d.tolist()),dict(rho=-.3,pair=[1,4],direction=DIRECTIONS[1].tolist())]
                    file.write(json.dumps(meta,separators=(",",":"))+"\n")
                    mechanisms.append(dict(suite=suite,case=case,seed=seed,noise=sd[0],rho=rho,
                                           recovered=suite=="frozen",gaussian_world=case!="held_function",
                                           note="same recipe as positive; generator branches identical conditional on seed"
                                                if case=="strength_only" and suite=="frozen" else ""))
                    t=np.flatnonzero((q.recipe>=8)&~low)
                    for shot in F4["shots"]:
                        h=np.flatnonzero(q.recipe<shot)
                        hT=h[~low[h]]
                        qa=np.flatnonzero(low&((q.recipe<shot)|(q.recipe>=8)))
                        aux=np.flatnonzero(low&(q.recipe>=8))
                        ev=QueryEvidence(Context(q.take(aux),y[aux]),np.where(q.response[aux]==0,"POST_TRACK","POST_BUILD"),np.ones(len(aux),bool))
                        history=Context(q.take(h),y[h]);query=q.take(t)
                        o2=make(history,"oracle",d,pair,rho).predict_observation(query,ev)
                        o3=merge([make(history,jj,dd).predict_observation(query,ev) for jj,dd in zip(("E","M","S"),DIRECTIONS)],np.ones(3)/3)
                        if suite=="controls":
                            probes={}
                            for mass in (.25,.75):
                                fresh=[]
                                for dd in DIRECTIONS:
                                    mm=Model().fit(history,"POST_BUILD",dict(nodes=[NODE],joint_t=True,pairs=[(0,2),(1,4)],
                                                   rhos=F4["rho"],rho_prob=[mass]+[(1-mass)/4]*4,direction=dd))
                                    fresh.append(mm.predict_observation(query,ev))
                                probes[mass]=merge(fresh,np.ones(3)/3)
                        # Controls with known noise disclose the true SD; others deliberately use the historical assumed node.
                        if case=="known_high_noise":
                            from phase1f3.hyperparameter_quadrature import Node
                            o2=Model().fit(history,"POST_BUILD",dict(nodes=[Node("P0",1.,1.,.4,1.5)],joint_t=True,
                                    rhos=[rho],direction=d,pairs=[pair])).predict_observation(query,ev)
                        keep=(query.response!=2) if case=="held_function" else np.ones(len(t),bool)
                        ix=t[keep]
                        a,b,c,p,delta,az,pz=information(k,sd,ix,hT,qa)
                        if case=="held_function":
                            assert np.max(abs(c))==0
                        idx=np.r_[hT,qa]
                        o0=oracle_dist(ix,hT,y,k,sd)
                        o1=oracle_dist(ix,idx,y,k,sd)
                        np.testing.assert_allclose(o1.c[0],p,atol=1e-10)
                        measured=dict(O0=o0,O1=o1,O2=o2.marginal(keep),O3=o3.marginal(keep))
                        if suite=="controls":
                            measured.update({f"O3_zero_mass_{mass}":dist.marginal(keep) for mass,dist in probes.items()})
                        if sd[0]!=.15:measured["O1_wrong_noise"]=oracle_dist(ix,idx,y,k,np.full(len(sd),.15))
                        ref=1-np.sqrt(np.diag(p)/np.diag(a))
                        latent_ref=1-np.sqrt(np.diag(pz)/np.diag(az))
                        assert np.linalg.eigvalsh(delta).min()>=-1e-10
                        std=k[np.ix_(ix,qa)]/np.sqrt(np.outer(np.diag(k)[ix],np.diag(k)[qa]))
                        kcov=np.linalg.norm(k[np.ix_(ix,qa)])
                        proj=cdist((q.x[ix]-world.center)/world.scale,world.anchors).min(1).mean()
                        scale=world.scale
                        support=cdist(q.x[ix]/scale,q.x[h]/scale).min(1).mean()
                        hist=make(history,"oracle",d,pair,rho)
                        anchor_shift=np.linalg.norm(world.center+world.anchors*world.scale-(hist.center+hist.anchors*hist.scale))
                        per=np.unique(q.response[ix])
                        for resp in per:
                            z=q.response[ix]==resp
                            vs=np.diag(a)[z]; ps=np.diag(p)[z]
                            # Relative reduction in Bayes-optimal expected absolute loss.
                            mae_gain=1-np.sqrt(ps).mean()/np.sqrt(vs).mean()
                            idxr=np.flatnonzero(z)
                            fd=np.zeros(len(ix))
                            if len(idxr)>=2:fd[idxr[:2]]=[-1,1]
                            theoretical=float(ref[z].mean())
                            base=dict(suite=suite,case=case,seed=seed,shot=shot,response=int(resp),theory=theoretical,
                                      stratum=stratum(theoretical),rho=rho,noise_sd=sd[0])
                            ceiling.append(dict(**base,latent_crps_gain=latent_ref[z].mean(),
                                                expected_MAE_gain=mae_gain,expected_MAE_absolute=np.sqrt(2/np.pi)*(np.sqrt(vs)-np.sqrt(ps)).mean(),
                                                V_T=vs.mean(),V_Q=np.trace(b)/len(b),C_TQ_norm=np.linalg.norm(c[z]),
                                                V_T_given_Q=ps.mean(),DeltaV_mean=np.diag(delta)[z].mean(),
                                                joint_information_nats=.5*(logdet(a[np.ix_(z,z)])-logdet(p[np.ix_(z,z)])),
                                                contrast_variance=float(fd@az@fd),contrast_variance_reduction=float(fd@delta@fd),
                                                contrast_kind="first held endpoint difference; not necessarily pure E/M/S"))
                            projections.append(dict(**base,direction="|".join(map(str,d)),anchor_distance=proj,support_distance=support,
                                                    anchor_refit_shift=anchor_shift,aux_count=len(qa),K_QT_norm=kcov,
                                                    standardized_K_QT_max=np.max(abs(std[z])),conditional_K_QT_norm=np.linalg.norm(c[z]),
                                                    mean_reduction=np.diag(delta)[z].mean()))
                            for label,m in measured.items():
                                errors.append(dict(**base,model=label,**m.marginal(z).scores(y[ix][z])))
                        if case=="held_function":
                            # Exact strict independence establishes zero information for the non-Gaussian replacement.
                            ceiling.append(dict(suite=suite,case=case,seed=seed,shot=shot,response=2,theory=0.,
                                                stratum="none",rho=0.,noise_sd=.24,
                                                status="non-Gaussian Student-t; closed-form Gaussian CRPS ratio not applied"))
    write("oracle_information_ceiling.csv",ceiling);write("oracle_error_decomposition.csv",errors)
    write("effective_direction_projection.csv",projections);write("mechanism_validity_audit.csv",mechanisms)
    print(len(mechanisms),len(ceiling),len(errors),flush=True)
if __name__=="__main__":execute()
