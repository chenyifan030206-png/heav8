from pathlib import Path
import csv,math
root=Path(__file__).resolve().parents[1]
out=root/'qa/S02_ref1'
rows={}
for l in (root/'jobs/S02_cut/console.log').read_text().splitlines():
    if l.startswith('CUT '):
        y,z,t=map(float,l[4:].split(','))
        assert math.isfinite(t) and (y,z) not in rows
        rows[y,z]=t
assert len(rows)==321*51
with (out/'section_peak.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['y_mm','z_mm','Tmax_K'])
    for (y,z),t in sorted(rows.items()):w.writerow([y,z,t])
with (out/'fusion_profile_diagnostic.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['y_mm','d1708_mm','d1675_mm','flag'])
    for i in range(-60,61):
        y=i/10; a=[rows[y,-j/10] for j in range(51)]
        depths=[];flags={'REJECTED_WINDOW'}
        for threshold in [1708,1675]:
            n=next((j for j,t in enumerate(a) if t<threshold),len(a))
            if n==len(a):
                depths.append('NA');flags.add('penetration')
            elif n==0:
                depths.append('NA');flags.add('no_crossing')
            else:depths.append((n-1+(a[n-1]-threshold)/(a[n-1]-a[n]))/10)
            if any(t>=threshold for t in a[n:]):flags.add('isolated')
        w.writerow([y,*depths,'|'.join(sorted(flags))])
print(len(rows),min(rows.values()),max(rows.values()))
