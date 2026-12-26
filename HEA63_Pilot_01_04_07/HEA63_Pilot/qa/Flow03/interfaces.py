import numpy as np,pandas as pd, sys
from pathlib import Path
rows=[]
for name in sys.argv[1:]:
    df=pd.read_csv(name+'_interface.csv');T=pd.read_csv(name+'.csv')
    d=np.load(name+'.npz');U=d['U'];t=d['t'];tet=d['tet']
    x,y,z,Tn,u,v,w,L,A,p,X,Y,Z=U
    # A tetrahedron's 1675 K cut is planar; velocity on it is affine.
    # The norm is convex, so its maximum is attained at an edge vertex.
    assert abs(df.gA_check).max()<1e-7
    centre=np.hypot(X[0]-.3,Y[0])<=1.25
    surface=abs(Z[0])<1e-7
    cut=tet[surface[tet].sum(1)==3]
    cut=cut[centre[cut].all(1)]
    off=-Z[0,cut].min(1)
    row=dict(job=name,median_top_altitude_mm=np.median(off),min_top_altitude_mm=min(off),Ntop_core=sum(centre&surface),E_check_J=df.E_degree2_J.iloc[-1],E_check_minus_E_J=df.E_degree2_J.iloc[-1]-T.E_J.iloc[-1],V_skin=df.solid_skin_mm_s.max(),V_1675=df.solidus_mm_s.max(),V_1650=df.v1650.max(),V_1550=df.v1550.max(),V1650_relative_pct=100*df.v1650.max()/(1000*T.Umax_ms.max()),V_1650_time_ms=t[df.v1650.idxmax()]*1000,mixed_tets=df.mixed_tets.max(),gA_abs_check=df.gA_check.abs().max())
    for k in ['feed_mismatch_W','surf_gap_W','surf_M_W','Qcold_W','Qkin_W','Qsurface_net_W']:row[k[:-2]+'_J']=np.trapezoid(df[k],t)
    row['other_J']=T.balance_J.iloc[-1]-row["Qsurface_net_J"]
    assert abs(row["Qsurface_net_J"]-row["Qkin_J"]-row["surf_gap_J"]-row["feed_mismatch_J"])<1e-8
    row['liquid_levels']=len(np.unique(np.round(Z[L>=.99],5))) if name not in ['FS05','FS06','FS08'] else None
    rows.append(row)
a=pd.DataFrame(rows);a.to_csv('interfaces.csv',index=False);print(a.set_index('job').T.round(5).to_string())
