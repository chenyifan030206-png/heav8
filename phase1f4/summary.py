import numpy as np,pandas as pd
from .common import OUT,write,CFG

def run():
    d=pd.read_csv(OUT/"risk_benefit_frontier.csv")
    r=np.random.default_rng(CFG["bootstrap_seed"]); summaries=[]
    for label,g in d.groupby("model"):
        x=g.groupby(["case","seed"]).delta_MAE.mean().to_numpy()
        boot=r.choice(x,size=(CFG["bootstrap_n"],len(x))).mean(1)
        good=g.signal
        oracle=g.loc[good,"oracle_gain"].sum()
        summaries.append(dict(model=label,n=len(g),tasks=len(x),mean_delta=g.delta_MAE.mean(),
                              CI_low=np.quantile(boot,.025),CI_high=np.quantile(boot,.975),
                              severe_rate=g.severe.mean(),enabled=g.enabled.mean(),
                              false_positive_activation=g.loc[~g.signal,"enabled"].mean(),
                              false_negative_activation=1-g.loc[g.signal,"enabled"].mean(),
                              oracle_mean_gain=g.loc[good,"oracle_gain"].mean(),
                              oracle_benefit_retention=-g.loc[good,"delta_MAE"].sum()/oracle if oracle>0 else None,
                              signal_gain=-g.loc[g.signal,"delta_MAE"].mean(),
                              active_gain=-g.loc[g.enabled,"delta_MAE"].mean(),
                              worst10_delta=g.delta_MAE.nlargest(int(np.ceil(.1*len(g)))).mean(),
                              mean_CRPS_gain=1-g.CRPS.mean()/g.zero_CRPS.mean()))
    write("risk_benefit_summary.csv",summaries)
    h=pd.read_csv(OUT/"f3_matched_replay.csv")
    h=h.pivot(index=["case","seed","shot","mode","target"],columns="model",values="MAE")
    p=[]
    for k in ("W0_matched_corrected","W2_global_corrected"):
        s=h[k]-h.zero
        p.append(dict(model=k,n=len(s),median=s.median(),severe=(s>.1*h.zero).mean(),
                      worst10=s.nlargest(int(np.ceil(.1*len(s)))).mean()))
    write("f3_replay_summary.csv",p)
if __name__=="__main__":run()
