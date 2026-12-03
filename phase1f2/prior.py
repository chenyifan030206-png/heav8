"""Normalized simulator, not a material-property equation or measured noise model."""
import numpy as np

TARGETS=("geometry","area_dilution","depth_dilution","track_hv","build_hv","defects","log_uts","ratio","log_el")
MECHS=("independent","positive","negative","switch","weak","quality_only","unseen_family","missing","scale_shift")


def state(power,speed,feed,spot,events,gaps,decay):
    h=0.
    for e,dt in zip(events,gaps,strict=True):
        h=h*np.exp(-dt/decay)+e
    return power/speed,feed/speed,spot/speed,h


def paired(seed):
    rng=np.random.default_rng(seed)
    p,v,f,s=rng.uniform(.6,1.4,4)
    return state(p,v,f,s,[.4,.6],[0,1],1), state(p*1.5,v*1.5,f*1.5,s,[.4,.6],[0,1],1)


def basis(raw,kind,d=16,heat_legal=True):
    # Coordinate order: normalized P, speed, feed, spot, overlap, layer interval, thermal state.
    raw=np.asarray(raw).copy()
    if not heat_legal:
        raw[:,6]=0
    p,v,f,s,o,t,h=raw.T
    if kind=="process":
        energy,mass,time=np.log(p/v),np.log(f/v),np.log(s/v)
        heat=np.log1p(h)
        z=np.column_stack([energy,mass,energy*mass,time,heat,np.log(p),np.log(v),np.log(f),
                           o-.5,np.log(s),t-1,energy**2,mass**2,time*energy,heat*time])
    elif kind=="generic":
        a=np.log(np.maximum(raw[:,:4],1e-9))
        z=np.column_stack([a,o-.5,t-1,np.log1p(h),a*a,a[:,0]*a[:,1],a[:,0]*a[:,2],
                           a[:,1]*a[:,2],(o-.5)*(t-1)])
    else:
        raise ValueError("Unknown basis")
    if d not in (8,16,32):
        raise ValueError("Unsupported dimension")
    # Both have unit norm cosine extension, identical prior coefficient variance per basis.
    if d>16:
        extra=np.sin(np.pi*z)
        z=np.column_stack([z,extra,np.cos(np.pi*z[:,0])])
    return np.column_stack([np.ones(len(raw)),z])[:,:d]/np.sqrt(d)


def simulate(seed,case,n=25):
    rng=np.random.default_rng(seed)
    raw=rng.uniform(.55,1.65,(n,7))
    raw[:,4]=rng.uniform(.15,.75,n)
    lengths=np.exp(rng.uniform(np.log(.2),np.log(3),3))
    for i in range(n):
        count=int(rng.integers(1,7)); events=rng.uniform(0,.8,count)
        gaps=rng.uniform(0,2,count)
        raw[i,6]=state(*raw[i,:4],events,gaps,lengths[0])[-1]
    e,m,d,h=np.log(raw[:,0]/raw[:,1]),np.log(raw[:,2]/raw[:,1]),np.log(raw[:,3]/raw[:,1]),np.log1p(raw[:,6])
    strengthen=np.sin(e/lengths[1])+.6*m
    ductility=np.cos(m/lengths[2])-.6*d+.2*rng.normal(size=n)
    defects=.6*np.sin(h+d)+.35*rng.normal(size=n)
    # Separate stochastic state mechanisms, including local and sign-changing correlation.
    strength_noise, duct_noise=rng.normal(size=(2,n))*.3
    coupling={"independent":0,"positive":.8,"negative":-.8,"quality_only":0,
              "weak":.15,"scale_shift":.45}.get(case,.65)
    gate=np.tanh(4*e) if case=="switch" else np.ones(n)
    signature=gate*coupling*strengthen
    if case=="unseen_family":
        signature=np.exp(-((e+.3)**2+(m-.2)**2)/.035)-.35
    y=np.column_stack([e+.5*m,.4*e+.3*defects,.4*d+.7*defects,.7*strengthen,
                       .65*strengthen+.3*h,defects,
                       signature+strength_noise+.3*defects*(case!="independent" and case!="quality_only"),
                       .25*signature+.4*strength_noise,
                       gate*coupling*.6*strengthen+ductility+duct_noise-.2*defects])
    if case=="scale_shift": y[:,4]+=.65*h
    sigma=np.exp(rng.uniform(np.log(.02),np.log(.30),len(TARGETS)))
    y+=rng.normal(size=y.shape)*sigma
    mask=rng.random(y.shape)>(.45 if case=="missing" else .1)
    return raw,y,mask,sigma,lengths
