import numpy as np, re,json,hashlib,sys
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile
def verify(a,b,kind):
    paths=[Path('../../jobs')/job for job in (a,b)]
    src=[(d/'Build.java').read_text() for d in paths]
    eq=[]
    for s in src:
        norm=re.sub(r' mesh\.create\("(tet|sze)".*?(?= m\.study\(\)\.create)', '',s,flags=re.S) if kind=='mesh' else s
        if kind=='time':norm=re.sub(r'0\.0005\[s\]|0\.001\[s\]','@dt@',norm)
        if kind=='resistance':norm=re.sub(r' // Distributed Brinkman.*?(?= sp\.create\("sy")','',norm,flags=re.S)
        if kind=='linear':norm=norm.replace('set("linsolver","mumps");time.feature("d1").set("iterrefine","on");','set("linsolver","pardiso");')
        if kind=='enthalpy':
            norm=re.sub(r' // (Conservative advective|Transport the entire).*?\n v0.set\("hMob".*?;', '',norm,flags=re.S)
        eq.append(norm)
    assert eq[0]==eq[1],(a,b)
    files=[np.load(j+'.npz') for j in (a,b)]
    same_t=np.allclose(files[0]['t'],files[1]['t'],rtol=0,atol=1e-10)
    same_mesh=np.array_equal(files[0]['tet'],files[1]['tet']) and np.allclose(files[0]['U'][10:13,0],files[1]['U'][10:13,0],atol=1e-9,rtol=0)
    assert same_t and (same_mesh==(kind!='mesh'))
    if a=='FS11' and b=='FS14':
        def xy(d):
            X,Y,Z=d['U'][10:13,0]
            return sorted(zip(X[abs(Z)<1e-7].round(7),Y[abs(Z)<1e-7].round(7)))
        assert xy(files[0])==xy(files[1])
    for d in paths:
        tree=ET.fromstring(ZipFile(d/'result.mph').read('dmodel.xml'))
        assert any(p.get('param')=='order_fluid' and p.get('value').endswith("'1'") for p in tree.iter('param'))
        assert any(p.get('op')=='FreeSurface' for p in tree.iter('PhysicsFeature'))
    return dict(a=a,b=b,isolated=kind,common_hash=hashlib.sha256(eq[0].encode()).hexdigest(),same_mesh=bool(same_mesh),same_output_times=bool(same_t))
result=[verify(*spec.split(',')) for spec in sys.argv[1:]]
print(json.dumps(result,indent=1))
Path('pairs.json').write_text(json.dumps(result,indent=1))

