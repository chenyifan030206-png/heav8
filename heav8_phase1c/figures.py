"""Plot only from delivered CSV sources."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def figures(out):
    d=out/"figures"
    d.mkdir(exist_ok=True)
    def save(fig,name,rows):
        rows.to_csv(d/(name+".csv"),index=False)
        svg = d / (name + ".svg")
        fig.savefig(svg, metadata={"Date": None})
        lines = svg.read_text(encoding="utf-8").splitlines()
        svg.write_text("\n".join(line.rstrip() for line in lines) + "\n", encoding="utf-8", newline="\n")
        fig.savefig(d/(name+".png"),dpi=180)
        plt.close(fig)
    plt.rcParams.update({"font.size":9,"axes.spines.top":False,"axes.spines.right":False})
    s=pd.read_csv(out/"model_selection_stability.csv")
    hv=s[(s.target=="HV")&s.model.isin(["L3","C0","SELECT"])]
    studies=["HEA25","HEA16","D02","D04"]
    fig,axs=plt.subplots(1,4,figsize=(8.6,3.4),layout="constrained",sharey=True)
    for ax,g in zip(axs,studies):
        b=hv[hv.domain==g].set_index("model").loc[["L3","C0","SELECT"]]
        y=b.gain_vs_mean_median
        ax.errorbar(range(3),y,yerr=[y-b.gain_vs_mean_min,b.gain_vs_mean_max-y],fmt="o",color="#0072B2",capsize=3)
        ax.axhline(0,ls="--",color="gray")
        ax.set(title=g,xticks=range(3),xticklabels=["Fixed","Tuned","SELECT"])
    axs[0].set_ylabel("MAE improvement vs mean (%)\nMedian and full seed range")
    save(fig,"01_hardness_stability",hv)
    o=pd.read_csv(out/"information_gain_audit.csv")
    o=o[o.variant.isin(list("BCD"))]
    fig,axs=plt.subplots(1,4,figsize=(8.6,3.4),layout="constrained")
    for ax,g in zip(axs,studies):
        b=o[o.domain==g]
        for i,k in enumerate("BCD"):
            v=b[b.variant==k].delta_MAE.to_numpy()
            ax.scatter(i+np.linspace(-.06,.06,len(v)),v,color=["#0072B2","#C04B00","#00754F"][i],marker=["o","s","^"][i])
        ax.axhline(0,ls="--",color="gray")
        ax.set(title=g,xticks=range(3),xticklabels=list("BCD"))
    axs[0].set_ylabel("Change in MAE vs fixed process GP (HV)")
    save(fig,"02_measured_information",o)
    p=pd.read_csv(out/"normalized_design_points.csv")
    fig,axs=plt.subplots(2,3,figsize=(8,5),layout="constrained",sharex=True,sharey=True)
    for row,(name,b) in zip(axs,p.groupby("method",sort=False)):
        for ax,(x,y) in zip(row,[("log_power","log_speed"),("log_power","log_feed"),("log_speed","log_feed")]):
            for role,m,c in [("initial","o","#0072B2"),("independent_repeat","+","#00754F"),("sealed_validation","x","#C04B00")]:
                z=b[b.role==role]
                ax.scatter(z[x],z[y],marker=m,c=c,label=role)
            ax.set(title=name.replace("_"," "),xlabel=x.replace("_"," "),ylabel=y.replace("_"," "),
                   xlim=(-1.13,1.13),ylim=(-1.13,1.13))
    axs[0,2].legend(fontsize=7,loc="lower right")
    save(fig,"03_normalized_design",p)


if __name__=="__main__":
    figures(Path("phase1c/reports"))
