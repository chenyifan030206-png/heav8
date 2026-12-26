from pathlib import Path
p=Path("render.py")
s=p.read_text().replace("    i=j;x,y,z,T,u,v,w,fl,A,p,xx,yy,zz=U[:13,i];s=t[i]","    i=j;x,y,z,T,u,v,w,fl,A,p,xx,yy,zz=U[:13,i];s=t[i]")
i=s.index('    ax,ay,az,tx,ty,tz,tt=')
j=s.index('    assert np.isfinite(sp)',i)
v=s[i:j]
s=s[:i]+'    uu,vv,ww,ff,sp=velmap(i)\n'+s[j:]
i=s.index('ulim=max(')
s=s[:i]+'''def velmap(i):
    x,y,z,T,u,v,w,fl,A,p,xx,yy,zz=U[:13,i];s=t[i]
'''+v+'''    return uu,vv,ww,ff,sp
surfmax=np.array([velmap(i)[-1].max() for i in range(len(t))])
qmax=pd.read_csv(a+'_inside.csv').sample_mm_s.values
pd.DataFrame(dict(s=t,surface_sample_mm_s=surfmax,volume_sample_mm_s=qmax,comsol_mm_s=on.Umax_ms*1000)).to_csv(a+'_speed.csv',index=False)
'''+s[i:]
s=s.replace('ulim=max(4,','ulim=max(4,4*math.ceil(max(surfmax.max(),qmax.max())/4),').replace("'最大流速'","'节点峰速'").replace("'最大流速  (mm/s)","'节点峰速  (mm/s)").replace(" 层流   /   相变"," 液侧独立自由度   /   相变")
p.write_text(s)

