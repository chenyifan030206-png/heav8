"""Independent, cropped nonlinear P1 tetrahedron experiment. No COMSOL dependency.
pip install numpy scipy. Never used to approve a COMSOL job."""
import numpy as np, re, json, sys
from pathlib import Path
from itertools import permutations
from scipy.sparse import coo_matrix,diags
from scipy.sparse.linalg import cg
src=(Path(__file__).parent/'reference/halo.java.in').read_text()
T0=293.15
def table(s):
    a=re.search('pTable\\(m,"'+s+'","[^"]+","([^"]+)"',src)[1].split(';')
    v=np.array([x.split(',') for x in a if x],float)
    slope=(v[1,1]-v[0,1])/(v[1,0]-v[0,0]) if s.endswith("hRel") else 0.
    return lambda T:np.interp(T,*v.T)+slope*np.minimum(T-v[0,0],0.)
ks,ka,hs,ha=[table(k) for k in ['ss_k','a_k','ss_hRel','a_hRel']]
def mesh(seed):
    # Relative to (-12,-7,0) mm. One exposed first-track patch above plate.
    ax=[np.array([-4,-2.5,-1.5,-1,-.5,-.25,0,.25,.5,.75,1,1.5,2,3,4]),
        np.array([-4,-2.5,-1.5,-1,-.75,-.5,-.25,0,.25,.5,.75,1,1.5,2.5,4]),
        np.array([-3,-1.5,-1,-.75,-.5,-.25,0,.25,.5,.75,1,1.25,1.5,1.75,2])]
    p=np.array(np.meshgrid(*ax,indexing='ij')).reshape(3,-1).T
    cells=np.arange(len(p)).reshape(tuple(map(len,ax)))[:-1,:-1,:-1].ravel()
    x,y,z=p[cells].T
    cells=cells[(z<0)|((x>=0)&(y>=-1)&(y<1))]
    steps=np.array([225,15,1])
    tet=np.concatenate([cells[:,None]+np.r_[0,np.cumsum(d)] for d in permutations(steps)])
    used,new=np.unique(tet.ravel(),return_inverse=True)
    p=p[used]; tet=new.reshape(-1,4)
    noise=np.random.default_rng(seed).uniform(-.045,.045,p.shape)
    for i,walls in enumerate([[-4,0,4],[-4,-1,1,4],[-3,0,2]]):
        noise[np.isin(p[:,i],walls),i]=0.
    p+=noise
    tri=np.unique(np.sort(tet[:,np.array([[0,1,2],[0,1,3],[0,2,3],[1,2,3]])].reshape(-1,3),axis=1),axis=0)
    tri=tri[(p[tri,2]==0).all(1)|(p[tri,2]==2).all(1)]
    return p,tet,tri
def weight(Ti,Tj,kind,init):
    if kind=='base':return 0.
    if kind=='full':return 1.
    dist=np.maximum(0.,np.minimum(Ti,Tj)-T0)
    if kind!='old':dist=np.minimum(dist,np.abs(np.maximum(Ti,Tj)-init))
    return 1/(1+(dist/(5+.1*np.abs(Ti-Tj)))**2)
def simulate(kind='local',seed=71,dt=.00025,end=.06,cold=False):
    init=500. if cold else T0
    p,E,F=mesh(seed);n=len(p)
    R=p[E]*1e-3
    J=R[:,1:]-R[:,:1];V=abs(np.linalg.det(J))/6
    G=np.linalg.inv(J).transpose(0,2,1)
    G=np.concatenate([-G.sum(1,keepdims=True),G],1)
    L,H=np.triu_indices(4,1)
    coef=(G[:,L]*G[:,H]).sum(2)*V[:,None]
    i,j=E[:,L].ravel(),E[:,H].ravel()
    def lump(el,v):
        return np.bincount(el.ravel(),weights=np.repeat(v/el.shape[1],el.shape[1]),minlength=n)
    def add(a,b):return np.bincount(a,weights=b,minlength=n)
    vol=R.mean(1)*1e3;top=vol[:,2]>0
    A=p[F]*1e-3
    area=np.linalg.norm(np.cross(A[:,1]-A[:,0],A[:,2]-A[:,0]),axis=1)/2
    # Positive degree-5 triangle rule for laser partition and surface weights.
    from itertools import permutations as perm
    rule=[(q,1/3) for q in sorted(set(perm([1/6,1/6,2/3])))]
    N=np.array([q for q,w in rule]);pw=np.array([w for q,w in rule])
    u,v,z=np.einsum("qi,fij->qfj",N,A).transpose(2,0,1)*1e3
    def face(q):return add(F.ravel(),(area[:,None]*((pw[:,None]*q).T@N)).ravel())
    def birth(x,t):
        left=np.maximum(0,(x-.2)/5); r=(x+.2)/5
        frac=np.minimum(1.,np.maximum(0.,(t-left)/(r-left)))
        return frac**2*(3-2*frac)
    shape4=np.eye(4)*.447213595499958+.1381966011250105
    xtet=np.maximum((R[:,:,0]*1e3)@shape4,0.)
    def props(t):
        gq=birth(xtet,t)*top[:,None];g=gq.mean(1)
        ma=add(E.ravel(),((V*top*7868.878612)[:,None]*((.0001+.9999*gq)@shape4)/4).ravel())
        return ma,(1e-6+.999999*g)
    ms=lump(E,V*(~top)*7904)
    ma,_=props(0)
    T=np.full(n,init)
    U=ms*hs(T)+ma*ha(T)
    initial=U.sum();raw=0.;ghost=0.;leak=0.;peak_shift=0.;
    Ein=loss=0.;minima=[1e6]*3;peaks=[0.]*2;pts=[]
    # Sparse matrix for aggregation of the six local edges per tetrahedron.
    pairs,idx=np.unique(i*n+j,return_inverse=True)
    ii,jj=pairs//n,pairs%n
    def sumedge(w):return np.bincount(idx,weights=w)
    maxiter=0
    for t in np.linspace(dt,end,round(end/dt)):
        ma,bk=props(t)
        b=birth(np.maximum(u,0),t)*(u>=0)*(abs(v)<=1)
        exposed=np.where(z>1,b,1-b)
        density=exposed*(2*(0 if cold else 576)/(np.pi*.002**2))*np.exp(-.5*((u-5*t)**2+v**2))
        load=face(density)
        gnode=birth(np.maximum(p[:,0],0),t)
        if kind in ('project','soft'):
            gface=gnode[F]
            f=gface/(gface+(.01 if kind=='project' else .0025))
            norm=N@f.T
            ratio=np.divide(density,norm,out=np.zeros_like(norm),where=norm>0)
            proj=((pw[:,None]*ratio).T@N)*f
            orig=(pw[:,None]*density).T@N
            new=add(F.ravel(),(area[:,None]*np.where((z[0]>1)[:,None],proj,orig)).ravel())
            if abs(load.sum()-new.sum())>1e-8:raise ArithmeticError('missing power')
            peak_shift=max(peak_shift,float(np.abs(new-load).sum()/2))
            load=new
        leak+=dt*load[(p[:,2]>1.99)&(gnode<=0)].sum()
        surf=face(exposed)
        # Newton iterations at one time level
        for it in range(80):
            tm=T[E].mean(1)
            K=np.where(top,bk*ka(tm),ks(tm))
            edge=(coef*K[:,None]).ravel()
            conduct=sumedge(-edge+np.maximum(0.,edge)*weight(T[i],T[j],kind,init))
            f=conduct*(T[ii]-T[jj])
            h=ms*hs(T)+ma*ha(T)
            env=surf*(15*(T-init)+.4*5.670374419e-8*(T**4-init**4))
            res=(h-U)/dt+env+add(ii,f)-add(jj,f)-load
            if abs(res).sum()<1e-6:break
            cap=(ms*(hs(T+.0001)-hs(T))+ma*(ha(T+.0001)-ha(T)))/.0001
            # continue with an SPD preconditioner even for rejected sub-table diagnostic states
            cap=np.where(cap>0,cap,500*(ma+ms))
            D=cap/dt+surf*(15+4*.4*5.670374419e-8*T**3)+add(ii,conduct)+add(jj,conduct)
            mat=coo_matrix((-conduct,(ii,jj)),shape=(n,n)).tocsr()
            corr,info=cg(diags(D)+mat+mat.T,-res,M=diags(1/D),rtol=1e-9,atol=1e-13)
            if info:raise ValueError('CG failure')
            T+=corr*(1 if it<6 else .5)
        else:raise ValueError(('nonlinear',t,abs(res).sum()))
        maxiter=max(maxiter,it)
        U=h;Ein+=dt*load.sum();loss+=dt*env.sum()
        for k,mask in enumerate([ms>0, (p[:,2]>0)&(birth(np.maximum(p[:,0],0),t)>.01),p[:,2]>0]):
            if mask.any():
                minima[k]=min(float(T[mask].min()),minima[k])
                if k<2:peaks[k]=max(float(T[mask].max()),peaks[k])
        raw=max(raw,float(T[p[:,2]>0].max()))
        ghost=max(ghost,float(T[(p[:,2]>1.99)&(gnode<=0)].max()))
        pts.append([t,*minima,*peaks])
    return dict(cold=cold,max_all_A=raw,max_unborn_top=ghost,direct_to_unborn_J=float(leak),max_redistributed_W=peak_shift,kind=kind,seed=seed,dt_s=dt,t_end_s=end,nodes=n,tets=len(E),positive_local_pairs=int((coef>0).sum()),
                Tmin_SS_K=minima[0],Tmin_A_active_K=minima[1],Tmin_A_all_K=minima[2],
                Tmax_SS_K=peaks[0],Tmax_A_active_K=peaks[1],Ein_J=float(Ein),loss_J=float(loss),
                deltaU_J=float(U.sum()-initial),imbalance_J=float(U.sum()-initial-Ein+loss),max_iterations=maxiter)
if __name__=='__main__':
    print(json.dumps(simulate(sys.argv[1],int(sys.argv[2]),float(sys.argv[3]),float(sys.argv[4]),sys.argv[5]=="cold"),indent=2))
