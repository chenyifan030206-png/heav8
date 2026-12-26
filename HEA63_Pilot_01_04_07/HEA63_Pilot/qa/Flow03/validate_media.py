from pathlib import Path
import numpy as np,pandas as pd,os,subprocess,hashlib
rows=[]
for path in sorted(Path('.').glob('*.mp4')):
    frame=pd.read_csv(path.stem+'_frames.csv')
    assert np.array_equal(frame.frame,np.arange(len(frame)))
    assert np.allclose(frame.s,.002*frame['index']) and set(frame['index'])==set(range(61))
    res=subprocess.run([os.environ['FFMPEG'],'-v','error','-xerror','-i',str(path),'-progress','pipe:1','-f','null','-'],check=True,stdout=subprocess.PIPE,text=True)
    n=int([s.split('=')[1] for s in res.stdout.splitlines() if s.startswith('frame=')][-1])
    assert n==len(frame)
    rows.append(dict(file=path.name,frames=n,seconds=n/30,sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
pd.DataFrame(rows).to_csv('videos.csv',index=False)
for j in ['FS15','CT01','CT02','CT03','CT04','CT05']:
    r=pd.read_csv(j+'_surfaces.csv');q=pd.read_csv(j+'_interface.csv')
    assert np.allclose(r[r['T']==1650].peak_mm_s,q.v1650) and np.allclose(r[r['T']==1675].peak_mm_s,q.solidus_mm_s)
    print(j,'surface reconstruction matches edge interpolation')
print(len(rows),'videos decoded and frame maps checked')

