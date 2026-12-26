from pathlib import Path
import pandas as pd,numpy as np,json,hashlib,sys,subprocess,zipfile
from PIL import Image
a=pd.read_csv('summary.csv').set_index('job');b=pd.read_csv('interfaces.csv').set_index('job');w=pd.read_csv('witness.csv').set_index('job')
files=[]
for n,g in a.iterrows():
    d=np.load(n+'.npz');u=d['U']
    assert np.isfinite(u).all() and u.shape[:2]==(13,61)
    assert np.allclose(d['t'],np.arange(61)*.002,atol=1e-10,rtol=0)
    y=pd.read_csv(n+'.csv')
    assert np.max(np.abs(y.Tmax_K-u[3].max(1)))<1e-6
    assert np.max(np.abs(y.Umax_ms-np.linalg.norm(u[4:7],axis=0).max(1)))<1e-6
    assert abs(w.loc[n].U1650-b.loc[n].V_1650)<1e-6
    assert abs(g.Eend_pct-100*(g.Estored-g.Qin+g.Qout)/g.Qin)<1e-6
    assert abs(g.Eend_pct-100*(b.loc[n].other_J+b.loc[n].Qsurface_net_J)/g.Qin)<1e-6
    assert g.min_J>0
    assert zipfile.ZipFile('../../jobs/'+n+'/result.mph').testzip() is None
    print(n,'61 instants / finite / peak, witness, energy, tetra orientation and MPH CRC checked')
for reel in Path('.').glob('CT*.mp4'):
    job=reel.stem.split('_')[0]
    frame=pd.read_csv(reel.stem+'_frames.csv')
    assert np.array_equal(frame.frame,np.arange(810))
    assert np.allclose(frame.s,np.load(job+'.npz')['t'][frame['index']])
    assert '810' in Path(job+'_decode.log').read_text(encoding='utf8',errors='ignore')
    print(reel,frame.s.min(),frame.s.max(),len(frame))
for shot in Path('.').glob('CT*.png'):
    with Image.open(shot) as p:assert p.size==(1920,1080);p.verify()
print('HOLD / diagnostic checks only')

