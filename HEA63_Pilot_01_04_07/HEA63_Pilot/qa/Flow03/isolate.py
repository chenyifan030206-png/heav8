from pathlib import Path
import numpy as np,re,hashlib,json,sys
from zipfile import ZipFile
def check(a,b,kind):
    jobs=[Path('../../jobs')/n for n in (a,b)]
    ss=[(d/'Build.java').read_text() for d in jobs]
    def normalized(s):
        if kind=='cut':return re.sub(r' // Linear tetrahedron cut.*?(?= c\.mesh\(\)\.create\("mesh1"\))','',s,flags=re.S)
        if kind=='z':return s.replace('0,0.025,0.05,0.0825,0.115','0,0.05,0.115')
        if kind=='xy':return re.sub(r'0\.\d+\[mm\]\+0.55','@H@+0.55',s)
        if kind=='dt':return s.replace('0.0005[s]','0.001[s]')
        if kind=='K':return re.sub(r'set\("cutK",".*?"\)','set("cutK","@K@")',s)
        raise ValueError(kind)
    assert ss[0]!=ss[1] and normalized(ss[0])==normalized(ss[1]),kind
    A,B=[np.load(n+'.npz') for n in (a,b)]
    assert np.allclose(A['t'],B['t'],atol=1e-10,rtol=0)
    def top(d):
        x,y,z=d['U'][10:13,0];sel=abs(z)<1e-8
        return sorted(zip(x[sel].round(7),y[sel].round(7)))
    def levels(d):return np.unique(np.round(d['U'][12,0],7))
    same=bool(np.array_equal(A['tet'],B['tet']) and np.allclose(A['U'][10:13,0],B['U'][10:13,0],atol=1e-9,rtol=0))
    same_top=top(A)==top(B);same_z=np.array_equal(levels(A),levels(B))
    assert same==(kind not in ['xy','z']) and same_top==(kind!='xy') and same_z==(kind!='z')
    for d in jobs:
        tree=ZipFile(d/'result.mph').read('dmodel.xml')
        assert b'param="order_fluid" value="1|1,\'1\'"' in tree and b'op="FreeSurface"' in tree and b'hMob' in tree
    return dict(jobA=a,jobB=b,only=kind,hash_except_control=hashlib.sha256(normalized(ss[0]).encode()).hexdigest(),same_reference_mesh=same,same_top_points=same_top,same_z_planes=same_z)
out=[check(*spec.split(',')) for spec in sys.argv[1:]]
print(out)
Path('isolated.json').write_text(json.dumps(out,indent=1))

