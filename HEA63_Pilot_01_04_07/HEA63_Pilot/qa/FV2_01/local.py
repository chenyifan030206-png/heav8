from pathlib import Path
import hashlib,csv,json,shutil,sys,subprocess
import numpy as np,pandas as pd
d=Path('..'); root=Path('../../..'); a=d/'actual_A02';a.mkdir()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):return list(csv.DictReader(p.open()))
ledger={r['job']:r for r in rows(root/'qa/R02_review/ledger.csv')}
for name,di in [('SS316L_prior','SS316L'),('A','A/nominal')]:
 for k in ['k','hRel']:
    f=name+'_'+k+'.txt'; x=np.loadtxt('inputs/'+f);y=np.loadtxt(root/'materials'/di/f)
    np.testing.assert_array_equal(x,y)
    assert (np.diff(x[:,0])>0).all() and ((np.diff(x[:,1])>0).all() if k=='hRel' else min(x[:,1])>0)
    print(f,len(x),x[0],x[-1])
for ref in sorted(Path('reference').glob('R02_A02*')):
 j=ref.name;p=root/'jobs'/j;q=root/'qa'/j
 for file,k in [('Build.java','source'),('result.mph','mph'),('console.log','console_sha'),('batch.log','batch_sha')]:
    assert sha(p/file)==ledger[j][k],(j,k)
 assert '6.3.0.290' in (p/'batch.log').read_text(errors='replace')
 r=json.loads((q/'report.json').read_text())
 assert sha(p/'Build.java')==r['source']
 if not r['reopened']:shutil.copyfile(p/'Build.java',a/('A02_'+r['case']+'.java.txt'))
 (a/j).mkdir()
 for f in ref.iterdir():
    b=q/f.name
    print(j,f.name,sha(b),sha(f)==sha(b))
    assert f.read_bytes().replace(b'\r\n',b'\n')==b.read_bytes().replace(b'\r\n',b'\n')
    shutil.copyfile(b,a/j/f.name)
for sub in ['local_8','cold_8','zero_8','local_24']:
 f=Path(sub)/'history.csv'
 x=pd.read_csv(d/'smoke'/f);y=pd.read_csv(Path('results')/f)
 print(sub,len(x),abs(x-y).max().max())
 np.testing.assert_allclose(x,y,atol=1e-7,rtol=1e-9,equal_nan=True)
print('ACTUAL A02 CHECK',flush=True)
subprocess.run([sys.executable,'tools/check.py','--qa',str(a),'--base','../smoke','--out','../actual_check'],check=True)
