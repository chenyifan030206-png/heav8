from zipfile import ZipFile
from io import BytesIO
from pathlib import Path
from hashlib import sha256,sha1
import gzip,csv,io,re
p=Path.home()/'Downloads/Idea2_NextChat_Handover.zip'
z=ZipFile(p)
def check(z,base):
    n=0
    for line in z.read(base+'SHA256SUMS').decode().splitlines():
        h,k=line.split(maxsplit=1)
        assert sha256(z.read(base+k.strip().removeprefix('./'))).hexdigest()==h,k
        n+=1
    print(base,'SHA256 verified',n)
print('Handover archive',sha256(p.read_bytes()).hexdigest())
check(z,'Handover/')
data=z.read('Handover/Idea2_Continuous_Code.zip')
print('Bridge archive',sha256(data).hexdigest())
b=ZipFile(BytesIO(data));check(b,'Bridge/')
def get(f):return b.read('Bridge/'+f).decode('utf-8-sig')
print([s for s in b.namelist() if s.endswith('.csv.gz') and any(s.endswith(a+'.csv.gz') for a in ['main','external','new','lhs'])])
for s in b.namelist():
    if s.endswith('.csv.gz') and any(s.endswith('/'+a+'.csv.gz') for a in ['main','external','new','lhs']):
        print(s,len(gzip.decompress(b.read(s)).splitlines())-1)
plan=list(csv.DictReader(io.StringIO(z.read('Handover/Idea2_Continuous_20.csv').decode('utf-8-sig'))))
print('plan',len(plan),list(plan[0]))
print('snapshot',z.read('Handover/COMSOL/source_check.csv').decode().splitlines()[:2])
for src in ['deploy.py','inverse.py','core.py','evaluate.py','cold.py','paired.py']:
    print(src,', '.join(re.findall(r'^def (\w+)\(',get(src),re.M)))

rows=list(csv.DictReader(io.StringIO(z.read('Handover/COMSOL/source_check.csv').decode('utf-8-sig'))))
for r in rows:
    data=z.read('Handover/COMSOL/'+r['path'])
    assert sha1(('blob %d'%len(data)).encode()+b'\0'+data).hexdigest()==r['oid']
print('COMSOL snapshot Git blobs',len(rows))
print('observed inputs',[(k,sum(bool(r[k]) for r in plan))for k in ('net_gain_g','area_above_mm2','area_below_mm2','fusion_mm','cold_plate30_C')])
