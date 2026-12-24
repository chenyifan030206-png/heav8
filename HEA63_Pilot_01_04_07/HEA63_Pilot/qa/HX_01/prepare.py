from pathlib import Path
import sys,os,subprocess,json,hashlib,time,csv
p=Path(__file__).resolve().parent
sys.path.insert(0,str(Path('HX_fast/scripts').resolve()))
import generate as g,meter
home=Path(os.environ['COMSOL63_HOME'])
out=p/'drafts';out.mkdir(exist_ok=True)
base=(g.R/'inputs/A03.java.in').read_text()
assert g.sha(base.encode())=='62ae7aaa05bebe7a917872bbb70d947f873820e45a261c53948aa824c41bc89d'
stages=[(k,k,{}) for k in 'meter io split skim entry travel middle line'.split()]
for k,v in [('cap',.001),('cap',.002),('cap',.003),('rtol',.0002),('rtol',.0005),('window',.24),('quad',4)]:
    stages.append(('travel_'+k+str(v).replace('.','_'),'travel',{k:v}))
stages.extend([('lineFine','line',dict(mesh='fine')),('lineHalf','line',dict(cap=.00025)),('line150','line',dict(cap=.00015))])
for name,stage,opt in stages:
    folder=out/('HX_D01_'+name);folder.mkdir()
    code,w=(meter.meter(base),[[0,.06,0,.0005]]) if stage=='meter' else g.code(stage,**opt)
    assert code.count('public static void main')==1
    if stage!='meter':
        assert 'hxFace(m);' in code and 'rFace(m);' not in code and 'maxorder",1' in code
        assert all(i==0 for a,b,i,dt in w)
    src=folder/'Build.java';src.write_bytes(code.encode())
    meta=dict(stage=stage,options=opt,sha=g.sha(src.read_bytes()),windows=w,status='OFFLINE_ONLY')
    t=time.perf_counter()
    r=subprocess.run([home/'java/win64/jre/bin/javac.exe','-proc:none','-encoding','UTF-8','-classpath',str(home/'plugins/*'),'-d',folder,src],capture_output=True)
    meta.update(javac_s=time.perf_counter()-t,returncode=r.returncode)
    (folder/'javac.log').write_bytes(r.stdout+r.stderr)
    (folder/'plan.json').write_text(json.dumps(meta,indent=2))
    print(name,len(w),meta['sha'],r.returncode,flush=True)
    if r.returncode:break
