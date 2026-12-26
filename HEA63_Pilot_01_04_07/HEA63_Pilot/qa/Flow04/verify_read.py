from pathlib import Path
import sys,base64,json,numpy as np
for name in sys.argv[1:]:
    job=name[:4];d=np.load(job+'.npz');A=d['U'];P=np.full(A.shape,np.nan);el=[];plots=[]
    root=Path('../../jobs')/name
    for line in (root/'console.log').read_text().splitlines():
        if line.startswith('TIMES '):assert np.array_equal(d['t'],json.loads(line[6:]))
        if line.startswith('ELEMENT '):el.append(json.loads(line[8:]))
        if line.startswith('VALUES '):
            _,k,i,buf=line.split();P[int(k),int(i)]=np.frombuffer(base64.b64decode(buf),'>f8')
        if line.startswith('PLOT_OK '):plots.append(line.split()[1])
    print(job,name,'absmax',abs(A-P).max(),'mesh',np.array_equal(d['tet'],np.array(el).T),'plots',plots)
    assert abs(A-P).max()<1e-6 and np.array_equal(d['tet'],np.array(el).T)
    assert len(plots)==4 and (root/'result.mph').is_file()


