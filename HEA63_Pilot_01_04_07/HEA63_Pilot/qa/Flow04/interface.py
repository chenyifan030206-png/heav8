from basis import traced,evaluate,phase,support
"""Independent P1 quadrature on the exported ALE mesh. No filtering of the solved fields."""
import sys, numpy as np, pandas as pd, re
from pathlib import Path
from scipy.special import erf
from itertools import combinations
def audit(name):
    d=np.load(name+'.npz');t=d['t'];U=d['U'];tet=d['tet']
    src=Path('../../jobs/'+name+'/Build.java').read_text()
    curve={}
    for tag,rows in re.findall(r'pTable\(m,"(\w+)","[^"]+","([^"]+)"',src):
        a=np.array([r.split(',') for r in rows.split(';')],float)
        curve[tag]=lambda x,a=a:np.interp(x,*a.T)
    assert len(curve)==8
    # degree-two symmetric tetrahedral quadrature and degree-five triangular rule
    q4=np.eye(4)*np.sqrt(.2)+(1-np.sqrt(.2))/4
    q3=np.vstack([np.ones(3)/3,np.eye(3)*(.05971587178977-.470142064105115)+.470142064105115,np.eye(3)*(.79742698535309-.101286507323455)+.101286507323455])
    wt=np.array([.225]+[.132394152788506]*3+[.125939180544827]*3)
    Z=U[12,0];f=tet[(abs(Z[tet])<1e-7).sum(axis=1)==3]
    f=f[abs(Z[f])<1e-7].reshape(-1,3)
    X,Y,Z0=U[10:13,0];output=[]
    def props(x,y,z,T,time,C):
        g=20/np.sqrt(2*np.pi)/10*np.exp(-y**2/2)*(erf(x/np.sqrt(2))-erf((x-5*time)/np.sqrt(2)))
        a=np.maximum(-1,np.minimum(1,z/.08))
        A=(.5+15*a/16-5*a**3/8+3*a**5/16)*(-np.expm1(-g/.04))
        if traced(name):A=C
        rho=7904-35.121388*A
        ss,v=curve['ss_hRel'],curve['a_hRel']
        H=rho*((1-A)*ss(T)+A*v(T))
        M=rho*((1-A)*np.maximum(0,ss(T)-ss(1675))+A*np.maximum(0,v(T)-v(1683.75)))
        return H,H if 'v0.set("hMob","hb");' in src else M,A
    meshvel=np.gradient(U[:3]*1e-3,t,axis=1,edge_order=2)
    for i,s in enumerate(t):
        x,y,z,T,u,v,w,fl,A,p=U[:10,i]
        pts=np.array([x,y,z]).T
        b=pts[tet];dv=np.abs(np.linalg.det(b[:,1:]-b[:,:1]))/3e9
        pq=b[:,1:]-b[:,:1]
        def quad(a):return a[tet]@q4
        H,_,aq=props(quad(X),quad(Y),quad(z),quad(T),s,quad(A))
        P=pts[f];S=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0])
        S*=np.sign(S[:,2,None])*1e-6 # includes symmetry *2 and triangle area /2
        def surface(a):return a[f]@q3.T
        temp=surface(T)
        Hs,Ms,_=props(surface(X),surface(Y),surface(z),temp,s,surface(A))
        vel=evaluate(name,U,i,s,surface)
        flux=(vel*S[:,None,:]).sum(axis=2)
        qv=20e-9/(2*np.pi)*np.exp(-.5*((surface(x)-5*s)**2+surface(y)**2))*S[:,2,None]*1e6
        surface_feed=(qv*7868.878612*curve['a_hRel'](temp)@wt).sum()
        mesh_v=np.stack([surface(a) for a in meshvel[:,i]],2)
        mesh_flux=(mesh_v*S[:,None,:]).sum(axis=2)
        surf_kin_power=((mesh_flux-flux-qv)*Hs@wt).sum()
        # Difference between enthalpy carried by the growing boundary and the modeled outgoing fluxes.
        surface_residual=(mesh_flux*Hs@wt).sum()-(flux*Ms@wt).sum()-surface_feed
        solid=(fl<1e-5)
        skin=np.zeros(len(x),bool);skin[tet[(fl[tet]>.01).any(1)]]=True
        speed=1000*np.sqrt(u**2+v**2+w**2)
        edge=tet[solid[tet].any(1)&(fl[tet]>.99).any(1)]
        # Characterize restricted velocity at linearly interpolated solidus and the other side of the mush.
        edges=np.unique(np.sort(np.vstack([tet[:,c] for c in combinations(range(4),2)]),1),axis=0)
        a,b=edges.T
        F=T-1675
        a,b=edges[(F[a]>=0)!=(F[b]>=0)].T
        r=-F[a]/(F[b]-F[a])
        Ui=1000*np.linalg.norm(evaluate(name,U,i,s,lambda v:v[a]+r*(v[b]-v[a])),axis=1)
        i1,i2=edges.T
        def interp_speed(level):
            l,r=edges[(T[i1]>=level)!=(T[i2]>=level)].T
            s0=(level-T[l])/(T[r]-T[l])
            return (1000*np.linalg.norm(evaluate(name,U,i,s,lambda v:v[l]+s0*(v[r]-v[l])),axis=1)).max(initial=0)
        u1650=interp_speed(1650);u1550=interp_speed(1550)
        # Check analytical material weighting only.
        q=np.array([props(X,Y,z,T,s,A)[2]-A])
        output.append(dict(s=s,E_degree2_J=np.sum(dv*H.mean(1)),gA_check=abs(q).max(),Qcold_W=surface_feed,Qkin_W=surf_kin_power,Qsurface_net_W=surface_residual,feed_mismatch_W=(qv*Hs@wt).sum()-surface_feed,surf_H_W=(flux*Hs@wt).sum(),surf_M_W=(flux*Ms@wt).sum(),surf_gap_W=(flux*(Hs-Ms)@wt).sum(),solid_skin_mm_s=speed[skin&solid].max(initial=0),mixed_tets=len(edge),v1650=u1650,v1550=u1550,N_sol=len(a),solidus_mm_s=Ui.max(initial=0),solidus_rms=np.sqrt(np.mean(Ui**2)) if len(a) else np.nan))
    df=pd.DataFrame(output);df.to_csv(name+'_interface.csv',index=False)
    print(name,df.abs().max().round(6).to_dict())
    for k in ['feed_mismatch_W','surf_gap_W','surf_M_W','Qcold_W']:print(k,np.trapezoid(df[k],t))
if __name__=='__main__':
    for j in sys.argv[1:]:audit(j)

