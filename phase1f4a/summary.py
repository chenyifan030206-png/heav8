import pandas as pd,numpy as np
from .common import OUT,ROOT,CFG,write

def run():
    src=OUT/"oracle_error_decomposition.csv"
    e=pd.read_csv(src)
    key=["suite","case","seed","shot","response","stratum"]
    a=e.pivot(index=key,columns="model",values=["CRPS","MAE"])
    r=np.random.default_rng(CFG["bootstrap_seed"])
    group=[]
    for (s,b),x in a.groupby(level=["suite","stratum"]):
        for m in [k[1] for k in a.columns if k[0]=="CRPS"]:
            g=x["CRPS"][[m] if m=="O0" else ["O0",m]].dropna()
            if g.empty:continue
            delta=g[m]-g["O0"]
            original=x["MAE"].loc[g.index]
            diff=original[m]-original["O0"]
            seeds=delta.groupby(level=["case","seed"]).mean().to_numpy()
            boot=r.choice(seeds,(CFG["bootstrap_n"],len(seeds))).mean(1)
            actual_gain=-delta.mean()
            oracle_gain=float((x["CRPS"].O0-x["CRPS"].O1).mean())
            group.append(dict(suite=s,stratum=b,model=m,n=len(g),n_tasks=len(seeds),mean_CRPS=g[m].mean(),
                              paired_CRPS_delta=delta.mean(),ci_low=np.quantile(boot,.025),ci_high=np.quantile(boot,.975),
                              oracle_empirical_gain=oracle_gain,
                              fraction_retained=actual_gain/oracle_gain if oracle_gain>0 else None,
                              severe_MAE_rate=(diff>.1*original.O0).mean(),
                              worst10_MAE_delta=diff.nlargest(max(1,int(np.ceil(.1*len(diff))))).mean()))
    write("information_stratified_metrics.csv",group)
    r=pd.read_csv(OUT/"joint_tensile_comparison.csv")
    p=pd.read_csv(OUT/"joint_probability_calibration.csv")
    result=[]
    p0=p[p.model=="T0"].set_index(["domain","seed","shot"])
    for (domain,shot,model),g in p.groupby(["domain","shot","model"]):
        a=g.set_index(["domain","seed","shot"])
        b=p0.loc[a.index]
        result.append(dict(domain=domain,shot=shot,model=model,n_splits=len(a),ES_median=a.energy_score.median(),
                           paired_ES_delta_median=(a.energy_score-b.energy_score).median(),
                           paired_NLL_delta_median=(a.nll_physical-b.nll_physical).median(),
                           joint_coverage=a.coverage_joint_ellipsoid90.mean(),
                           marginal_intersection_coverage=a.coverage_intersection_of_marginal90.mean()))
    write("joint_summary_by_shot.csv",result)
    def median_or_empty(s):
        x=s.dropna()
        return x.median() if len(x) else None
    result=[]
    for key,g in r.groupby(["domain","shot","response","model"]):
        result.append(dict(zip(("domain","shot","response","model"),key),n_splits=len(g),MAE=g.MAE.median(),CRPS=median_or_empty(g.CRPS),width90=median_or_empty(g.width90)))
    write("marginal_summary_by_shot.csv",result)
    historical=pd.read_csv(ROOT.parent/"phase1f4/reports/joint_tensile_metrics.csv")
    assert len(historical)==78
    benchmark=pd.read_csv(ROOT.parent/"phase1f4/reports/matched_baselines.csv")
    keys=["case","seed","shot","target"]
    x=benchmark[benchmark.model.isin(["oracle","physical"])].rename(columns={"model":"old_model","CRPS":"f4_CRPS"})
    yy=e[(e.suite=="frozen")&(e.model.isin(["O2","O3"]))].rename(columns={"response":"target"})
    ng=pd.read_csv(OUT/"non_gaussian_oracle_scores.csv")
    yy=pd.concat([yy,ng[ng.model.isin(["O2","O3"])].rename(columns={"response":"target"})],ignore_index=True)
    yy["old_model"]=yy.model.map({"O2":"oracle","O3":"physical"})
    d=x.merge(yy,on=[*keys,"old_model"],validate="one_to_one")
    d["absolute_delta"]=abs(d.CRPS-d.f4_CRPS)
    write("f4_scalar_replay_audit.csv",d[[*keys,"old_model","f4_CRPS","CRPS","absolute_delta"]].to_dict("records"))
if __name__=="__main__":run()
