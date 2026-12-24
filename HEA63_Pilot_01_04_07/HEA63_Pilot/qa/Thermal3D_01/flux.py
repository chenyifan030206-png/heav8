from field import *
from scipy.integrate import cumulative_trapezoid
src=Path('../../jobs/R02_A02_local/Build.java').read_bytes()
assert hashlib.sha256(src).hexdigest()==d.ledger['source']
def table(key):
    data=re.search('pTable\\(m,"'+key+'","[^"]+","([^"]+)"',src.decode())[1]
    a=np.array([r.split(',') for r in data.split(';') if r],float)
    return lambda x:np.interp(x,*a.T)
ks=table('ss_k');ka=table('a_k')
def quad(n):
    # Product quadrature mapped into the reference triangle. Weights sum to 1.
    p,w=np.polynomial.legendre.leggauss(n);p=(p+1)/2
    a,b=np.meshgrid(p,p)
    return np.stack([1-a,a*(1-b),a*b],-1).reshape(-1,3),(np.outer(w,w)*a/2).ravel()
def geom(F):
    v=xyz[F]
    return np.linalg.norm(np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]),axis=1)/2
def head(F):
    v=xyz[F]
    return (v[:,:,0].min(1)<-11.49)&(v[:,:,1].mean(1)<-6)
fa,ja=faces(aa,0);lookup={tuple(k):l for k,l in zip(f,j)}
B=fa[head(fa)];a=ja[head(fa)];b=np.array([lookup[tuple(k)] for k in B])
assert len(set(lookup)&set(map(tuple,fa)))==len(fa)
# Face directly below first-layer top, no duplication of upper faces
ft,jt=faces(aa,2);H=ft[head(ft)&(xyz[tet[jt],2].mean(1)<2)]
print('shared faces',len(fa),'in ROI',len(B),'A top',len(H))
def dz(el):
    V=xyz[tet[el]]
    M=np.linalg.inv(V[:,1:]-V[:,:1])
    r=T[:,tet[el]]
    return np.einsum('ei,tei->te',M[:,2,:],r[:,:,1:]-r[:,:,:1]) # K/mm
slopeS=dz(b);slopeA=dz(a)
sr=hist.beam0-hist.conv0-hist.rad0-hist.conv4-hist.rad4-hist.fixW
ar=hist.beam1-hist.conv1-hist.rad1-hist.conv5-hist.rad5+hist.feedW
integral=lambda x:cumulative_trapezoid(x,t,initial=0)
bal=pd.DataFrame(dict(ms=t*1000,SS_net_in_J=integral(sr),A_net_in_J=integral(ar),SS_to_A_by_SS_J=integral(sr)-(hist.steel-hist.steel[0]),SS_to_A_by_A_J=(hist.stored-hist.stored[0])-integral(ar)))
for k in ['active','beam0','beam1','steel','stored','addW','MaxdomA','MaxrawA']:bal[k]=hist[k]
bal['global_residual_J']=bal.SS_to_A_by_A_J-bal.SS_to_A_by_SS_J
print(bal.iloc[-1].to_dict())
i0=hist.MaxrawA.idxmax();p0=d.anodes[T[i0,d.anodes].argmax()]
print('raw',i0,p0,xyz[p0],g(xyz[p0,0],t[i0]))
def calc(n,inds):
    W,w=quad(n)
    x,y=(xyz[B,:2].transpose(2,0,1)@W.T)
    X,Y=(xyz[H,:2].transpose(2,0,1)@W.T)
    areas=geom(B);at=geom(H);rows=[]
    for i in inds:
        s=t[i];u=T[i];r=u[B]@W.T
        h=g(x,s)
        qS=ks(r)*slopeS[i,:,None]/1000
        qA=-ka(r)*(1e-6+.999999*h)*slopeA[i,:,None]/1000
        q0=beam(x,y,s)*(1-h)
        q1=beam(X,Y,s)*g(X,s)
        loads=(q1*w)@W*at[:,None]
        # Nodal support of the consistent, unmodified z=2 surface load
        L=np.bincount(H.ravel(),loads.ravel(),minlength=len(xyz))
        mask=g(xyz[:,0],s)<=.01
        row=dict(ms=s*1000,order=n,beam1_quad_W=L.sum(),beam1_minus_archive_W=L.sum()-hist.beam1[i],load_g_le_001_W=L[mask].sum(),load_g_eq_0_W=L[g(xyz[:,0],s)==0].sum(),load_at_raw_spike_node_W=L[p0],spike_node_K=u[p0])
        for label,mask in [('on',h>=.99),('ramp',(h>.01)&(h<.99)),('off',h<=.01),('g_gt_001',h>.01)]:
            ww=mask*w*areas[:,None]
            den=ww.sum();row[label+'_mm2']=den
            for name,val in [('laser0',q0),('intoSS',qS),('intoA',qA),('T_K',r)]:
                row[label+'_'+name]=(ww*val).sum()/den if den else np.nan
        rows.append(row)
        if i==len(t)-1 and n==18:
            pd.DataFrame(dict(steel_tet=b,A_tet=a,x_mm=x@w,y_mm=y@w,mm2=areas,g=h@w,T_K=r@w,laser0_MW_m2=q0@w,intoSS_MW_m2=qS@w,intoA_MW_m2=qA@w,dTdz_SS_K_mm=slopeS[i],dTdz_A_K_mm=slopeA[i])).to_csv('interface60.csv',index=False)
    return pd.DataFrame(rows)
A=calc(10,range(len(t)))
bal.join(A.drop(columns='ms')).to_csv('balance.csv',index=False)
D=calc(18,[i0,*[np.argmin(abs(t-v)) for v in [.02,.04,.045,.05,.06]]])
D.to_csv('quadrature.csv',index=False)
print(D.iloc[[0,-1]].T)
print('integral qA J',integral(A.g_gt_001_intoA.fillna(0)*A.g_gt_001_mm2)[-1])
print('max beam error',abs(A.beam1_minus_archive_W).max())
X=np.linspace(-13.5,-10,701);Y=np.full_like(X,-7)
r=d.sample(np.column_stack([X,Y,np.zeros_like(X)]))
out=[]
for ms in [9.312,20,30,40,45,50,60]:
    i=np.argmin(abs(t*1000-ms));s=t[i]
    Q=beam(X,Y,s);h=g(X,s)
    out.append(pd.DataFrame(dict(ms=s*1000,x_mm=X,T_K=r[i],g=h,q_MW_m2=Q,q0_MW_m2=(1-h)*Q,q2_MW_m2=h*Q)))
pd.concat(out).to_csv('centerline.csv',index=False)

