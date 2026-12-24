"""Validate screening outputs. The proxy is not the project's measured or official d_mm."""
import json,csv,sys,math
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def proxy(p):
    a={}
    for r in csv.DictReader(p.open()):
        a.setdefault(float(r['y_mm']),[]).append((-float(r['z_mm']),float(r['peak_K'])))
    D=[]
    for l in a.values():
        l.sort()
        if l[0][1]<1708:continue
        for (z,v),(zz,w) in zip(l,l[1:]):
            if w<1708:
                D.append(z+(zz-z)*(v-1708)/(v-w));break
    return max(D) if D else None
def report(root):
    rows=[]
    for f in sorted(root.glob('**/result.json')):
        d=json.loads(f.read_text())
        if d.get('grade')!='SCREEN_ONLY':continue
        plan={4.8:(2764.8,96),38.4:(22118.4,768),255.2:(66355.2,2304)}
        if d['t_s'] in plan:
            e,v=plan[d['t_s']]
            if abs(d['Ein_J']-e)>1e-5 or abs(d['volume_mm3']-v)>1e-5:raise ValueError(str(f))
        if not (d['min_K']>=293.14 and max(d['peakSS_K'],d['peakA_K'])<=2900 and abs(d['residual_J'])<1e-5):raise ValueError(str(f))
        d['d1708_proxy_max_mm']=proxy(f.parent/'section.csv')
        rows.append(dict(run=f.parent.relative_to(root).as_posix(),**d))
    return rows
if __name__=='__main__':
    rows=report(Path(sys.argv[1]) if len(sys.argv)>1 else R/'evidence')
    w=csv.DictWriter(sys.stdout,list(rows[0]));w.writeheader();w.writerows(rows)
