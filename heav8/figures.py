"""Figures use the row-level files delivered with the analytical report."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .metrics import UNITS

COLORS=("#0072B2","#D55E00","#009E73","#CC79A7")
MARKERS=("o","s","^","D")
MODELS={"F1":"GP F1","F2":"GP F2","M9":"PROXY-GP"}

def output(fig,path):
    for fmt in ("svg","pdf","png"):
        fig.savefig(path.with_suffix("."+fmt),dpi=600)
    plt.close(fig)

def read(out,name):
    path=out/f"{name}.csv"
    if path.is_file() and path.stat().st_size>2:
        return pd.read_csv(path,low_memory=False)
    return pd.DataFrame()

def draw(out):
    root=out/"figures"
    root.mkdir()
    pred=read(out,"oof_predictions")
    pred=pred.query("dataset=='HEA25' and repeat==42 and ((model=='M6' and feature in ['F1','F2']) or model=='M9')").copy()
    pred["series"]=np.where(pred.model=="M9","M9",pred.feature)
    pred["residual"]=pred.yhat-pred.y
    pred.to_csv(root/"oof_parity_source.csv",index=False)
    fig,ax=plt.subplots(2,2,figsize=(7.2,6.4),layout="constrained")
    for axis,target in zip(ax.flat,("W_mm","H_mm","dilution_fraction","HV"),strict=True):
        case=pred.loc[pred.target==target]
        if case.empty:
            axis.set_axis_off()
            continue
        lo=min(case.y.min(),case.yhat.min())
        hi=max(case.y.max(),case.yhat.max())
        axis.plot([lo,hi],[lo,hi],color="#555555",ls="--",lw=1)
        for j,(m,grp) in enumerate(case.groupby("series")):
            axis.scatter(grp.y,grp.yhat,facecolors="none",edgecolors=COLORS[j],
                         marker=MARKERS[j],label=MODELS[m],s=26,alpha=.85)
        axis.set(title={"W_mm":"Width","H_mm":"Height","dilution_fraction":"Dilution","HV":"Hardness"}[target],
                 xlabel=f"Observed ({UNITS[target]})",ylabel=f"OOF prediction ({UNITS[target]})",
                 aspect="equal")
        axis.legend(frameon=False,fontsize=8)
    output(fig,root/"oof_parity")
    delta=read(out,"paired")
    if not delta.empty:
        d=delta.query("dataset=='HEA25' and repeat==42 and model=='M9'").copy()
        d.to_csv(root/"paired_mae_source.csv",index=False)
        fig,axes=plt.subplots(1,4,figsize=(9.5,2.75),layout="constrained")
        for axis,(target,g) in zip(axes,d.groupby("target"),strict=False):
            for i,row in enumerate(g.itertuples()):
                axis.plot([row.mae_delta_lo,row.mae_delta_hi],[i,i],color=COLORS[i],lw=1.5)
                axis.scatter(row.mae_delta,i,color=COLORS[i],marker=MARKERS[i])
            axis.set(yticks=range(len(g)),yticklabels=g.baseline, title=target,
                     xlabel=f"MAE reduction ({UNITS[target]})")
            axis.axvline(0,color="#555555",ls="--",lw=1)
        output(fig,root/"paired_mae")
    intervals=read(out,"intervals")
    if not intervals.empty:
        u=intervals.query("dataset=='HEA25' and repeat==42 and (model=='M9' or (model=='M6' and feature in ['F1','F2']))")
        u.to_csv(root/"intervals_source.csv",index=False)
        fig,axes=plt.subplots(2,4,figsize=(10,5.4),layout="constrained")
        for col,(target,g) in enumerate(u.groupby("target")):
            for j,((m,f),sg) in enumerate(g.groupby(["model","feature"])):
                axes[0,col].plot(sg.nominal,sg.coverage,marker=MARKERS[j],color=COLORS[j],label=f"{m}/{f}")
                axes[1,col].plot(sg.nominal,sg.mean_width,marker=MARKERS[j],color=COLORS[j])
            axes[0,col].plot([.5,.9],[.5,.9],ls="--",color="#555555",lw=1)
            axes[0,col].set(title=target,ylim=(0,1.04),ylabel="Observed coverage")
            axes[1,col].set(xlabel="Nominal coverage",ylabel=f"Mean width ({UNITS[target]})")
        axes[0,-1].legend(loc="lower right",frameon=False,fontsize=7)
        output(fig,root/"intervals")
    domain=read(out,"domain")
    if not domain.empty:
        d=domain.query("dataset=='HEA25' and model=='M9'").merge(
            pred.query("model=='M9'")[["target","track_id","residual"]],on=["target","track_id"])
        d["relative_distance"]=d.nearest/d.nearest_cutoff
        d.to_csv(root/"residual_domain_source.csv",index=False)
        fig,axes=plt.subplots(2,2,figsize=(6.5,5.25),layout="constrained")
        for axis,(target,g) in zip(axes.flat,d.groupby("target"),strict=False):
            for i,(inside,h) in enumerate(g.groupby("nearest_in_support")):
                axis.scatter(h.relative_distance,h.residual,color=COLORS[i],marker=MARKERS[i],
                             label="Within cutoff" if inside else "Outside cutoff")
            axis.axhline(0,color="#555555",lw=1,ls="--")
            axis.axvline(1,color="#555555",lw=1,ls=":")
            axis.set(title=target,ylabel=f"Prediction residual ({UNITS[target]})",
                     xlabel="Nearest distance / training cutoff")
        output(fig,root/"residual_domain")
    from .report import table
    from .benchmark import load_dataset
    from .features import transform
    if not pred.empty:
        frame,_=load_dataset("HEA25")
        rows=pred.query("model=='M9'").copy()
        coordinates=["log_line_energy","log_feeder_proxy","log_speed"]
        rows[coordinates]=transform(frame.loc[rows.track_id],"F2")
        rows.to_csv(root/"residual_coordinates_source.csv",index=False)
        fig,axes=plt.subplots(4,3,figsize=(9.5,8),layout="constrained")
        names=("Log line energy","Log feeder proxy / speed","Log travel speed")
        targets=("W_mm","H_mm","dilution_fraction","HV")
        for j,target in enumerate(targets):
            g=rows.loc[rows.target==target]
            for i,(variable,title) in enumerate(zip(coordinates,names,strict=True)):
                ax=axes[j,i]
                ax.scatter(g[variable],g.residual,edgecolors=COLORS[0],facecolors="none",s=24)
                ax.axhline(0,color="#555555",ls="--",lw=.8)
                if j==3:
                    ax.set_xlabel(title)
                if i==0:
                    ax.set_ylabel(f"{target} residual ({UNITS[target]})")
        output(fig,root/"residual_coordinates")
    profile=table("profile_predictions")
    if not profile.empty:
        source=profile.query("method=='separable'").copy()
        source.to_csv(root/"functional_source.csv",index=False)
        groups=sorted(source.track_id.unique())
        fig,axes=plt.subplots(4,5,figsize=(11,7.6),sharex=True,sharey=True,layout="constrained")
        for axis,track in zip(axes.flat,groups,strict=False):
            d=source.loc[source.track_id==track].sort_values("u")
            axis.fill_between(d.u,d.yhat-1.644854*d.sd,d.yhat+1.644854*d.sd,color=COLORS[0],alpha=.16)
            axis.plot(d.u,d.yhat,ls="--",color=COLORS[0],lw=1.2)
            axis.plot(d.u,d.y,color="#222222",lw=1.1)
            axis.set(title=track)
        handles=[
            plt.Line2D([],[],color="#222222",label="Published coefficient profile"),
            plt.Line2D([],[],color=COLORS[0],ls="--",label="OOF prediction"),
            plt.Line2D([],[],color=COLORS[0],alpha=.25,lw=7,label="90% observation interval"),
        ]
        fig.legend(handles=handles,loc="outside upper center",ncols=3,frameon=False,fontsize=8)
        fig.supxlabel("Normalized lateral coordinate")
        fig.supylabel("Bead height (mm)")
        output(fig,root/"functional")
    curves=read(out,"learning_curves")
    if not curves.empty:
        d=curves.query("dataset=='HEA25' and status=='OK'").drop_duplicates(
            ["dataset","target","outer_fold","subset_seed","budget","model","feature"])
        d=d.assign(series=d.model+"/"+d.feature)
        a=d.groupby(["target","series","n_groups"]).mae.agg(["median","size"]).reset_index()
        a.to_csv(root/"learning_source.csv",index=False)
        fig,axes=plt.subplots(2,2,figsize=(7.1,5.7),layout="constrained")
        for axis,(target,g) in zip(axes.flat,a.groupby("target"),strict=False):
            ordering=("M1/F2","M6/F1","M6/F2","M8-Fast/F2","M9/F2")
            for name,h in g.groupby("series"):
                i=ordering.index(name)
                axis.plot(h.n_groups,h["median"],marker=(*MARKERS,"X")[i],color=(*COLORS,"#222222")[i],
                          ls=("-","--",":","-.")[i//4],label=name)
            axis.set(title=target,xlabel="Training groups",ylabel=f"Median fold MAE ({UNITS[target]})")
            axis.legend(frameon=False,fontsize=7)
        output(fig,root/"learning")
    active=read(out,"active_metrics")
    if not active.empty:
        d=active.query("dataset=='HEA25' and model=='M9'").copy()
        d["scaled_mae"]=d.mae/d.reference_iqr.where(d.reference_iqr>0)
        d=d.drop_duplicates(["fold","seed","policy","budget","target"])
        by_run=d.groupby(["fold","seed","policy","budget"]).scaled_mae.mean().reset_index()
        matched=by_run.groupby(["fold","seed"]).size().loc[lambda lengths:lengths==20].index
        by_run=by_run.set_index(["fold","seed"]).loc[matched].reset_index()
        total=by_run.groupby(["policy","budget"]).scaled_mae.agg(["median","size"]).reset_index()
        total.to_csv(root/"active_source.csv",index=False)
        fig,axis=plt.subplots(figsize=(5.1,3.25),layout="constrained")
        for i,(policy,g) in enumerate(total.groupby("policy")):
            axis.plot(g.budget,g["median"],marker=MARKERS[i],color=COLORS[i],label=policy.replace("_"," "))
        axis.set(xlabel="Revealed groups",ylabel="Median IQR-normalized MAE",xticks=[6,8,10,12,14])
        axis.legend(frameon=False,fontsize=8)
        output(fig,root/"active")

    trace=table("active_trace")
    if not trace.empty:
        trace=trace.query("dataset=='HEA25' and model=='M9' and fold==0 and seed==300")
        trace=trace.drop_duplicates(["policy","budget"]).sort_values("budget")
        frame,targets=load_dataset("HEA25")
        frozen=targets["HV"]["42"][0]
        fig,axes=plt.subplots(2,2,figsize=(7.15,5),layout="constrained")
        records=[]
        route=None
        for ax,(policy,grp) in zip(axes.flat,trace.groupby("policy"),strict=False):
            first=grp.revealed.iloc[0].split(";")
            tracks=first+grp.queried.tolist()
            track_data=frame.loc[frozen["train"],["P_W","v_mm_s","feeder_rpm"]].copy()
            track_data["energy_J_mm"]=track_data.P_W/track_data.v_mm_s
            track_data["feed_proxy_rpm_s_mm"]=track_data.feeder_rpm/track_data.v_mm_s
            track_data["step"]=track_data.index.map({track:i+1 for i,track in enumerate(tracks)})
            track_data["policy"]=policy
            records.append(track_data.reset_index())
            ax.scatter(track_data.energy_J_mm,track_data.feed_proxy_rpm_s_mm,
                       s=17,facecolors="none",edgecolors="#6f6f6f")
            a=track_data.loc[first]
            ax.scatter(a.energy_J_mm,a.feed_proxy_rpm_s_mm,s=25,marker="s",color=COLORS[0])
            a=track_data.loc[grp.queried]
            route=ax.scatter(a.energy_J_mm,a.feed_proxy_rpm_s_mm,s=30,marker="^",c=a.step,
                             cmap="viridis",vmin=7,vmax=14)
            ax.set(title=policy.replace("_"," "),xlabel="Line energy (J/mm)",
                   ylabel="Feeder proxy (rpm s/mm)")
        if records:
            pd.concat(records).to_csv(root/"active_trajectory_source.csv",index=False)
        if route is not None:
            fig.colorbar(route,ax=axes,shrink=.80,label="Query order",ticks=range(7,15))
            fig.legend(handles=[
                plt.Line2D([],[],color="#6f6f6f",marker="o",mfc="none",ls="none",label="Eligible pool"),
                plt.Line2D([],[],color=COLORS[0],marker="s",ls="none",label="Initial six groups"),
            ],loc="outside upper center",ncols=2,frameon=False,fontsize=8)
        output(fig,root/"active_trajectory")



