from pathlib import Path
import re, numpy as np
from scipy.special import erf
from functools import lru_cache
@lru_cache
def curves(job):
    src=Path('../../jobs/'+job+'/Build.java').read_text()
    c={}
    for tag,rows in re.findall(r'pTable\(m,"(\w+)","[^"]+","([^"]+)"',src):
        a=np.array([r.split(',') for r in rows.split(';')],float)
        c[tag]=lambda x,a=a:np.interp(x,*a.T)
    assert len(c)==8
    return c
@lru_cache
def traced(job):
    return 'v0.set("gA","cPow")' in Path('../../jobs/'+job+'/Build.java').read_text()
def phase(job,X,Y,z,T,s,m=None):
    c=curves(job)
    g=20/np.sqrt(2*np.pi)/10*np.exp(-Y**2/2)*(erf(X/np.sqrt(2))-erf((X-5*s)/np.sqrt(2)))
    r=np.maximum(-1,np.minimum(1,z/.08))
    A=(.5+15*r/16-5*r**3/8+3*r**5/16)*(-np.expm1(-g/.04))
    if traced(job):
        assert m is not None
        A=m
    return (1-A)*c['ss_fL'](T)+A*c['a_fL'](T)
def support(job,X,Y,z,T,s,m=None):
    if job[:4]=='LF03':return phase(job,X,Y,z,T,s)
    g=20/np.sqrt(2*np.pi)/10*np.exp(-Y**2/2)*(erf(X/np.sqrt(2))-erf((X-5*s)/np.sqrt(2)))
    def hs(q):
        r=np.minimum(1,np.maximum(-1,q))
        return (.5+15*r/16-5*r**3/8+3*r**5/16)
    A=hs(z/.08)*(-np.expm1(-g/.04))
    if traced(job):
        assert m is not None
        A=m
    return (1-A)*hs((T-1691.5)/16.5)+A*hs((T-1723.5)/39.75)
def evaluate(job,U,i,s,op):
    B=support(job,*(op(U[k,i]) for k in (10,11,2,3)),s,op(U[8,i]))
    return np.stack([.1*B*op(U[k,i]) for k in (13,14,15)],axis=-1)

