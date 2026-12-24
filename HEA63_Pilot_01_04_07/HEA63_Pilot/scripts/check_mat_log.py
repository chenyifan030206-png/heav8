from pilot import *
from math import isclose
import sys
job=sys.argv[1]
meta=json.loads((ROOT/'qa/assembly'/f'{job}.json').read_text())
lines=(ROOT/'jobs'/job/'console.log').read_text().splitlines()
vals={(l.split()[1],int(l.split()[2])):float(l.split()[3]) for l in lines if l.startswith('MAT_READ')}
assert meta['material_sha'] in lines[-1]
rho=float(lines[-1].split('rhoA=')[1])
n=0
def check(x,y):
    global n
    assert isclose(x,float(y),abs_tol=1e-5,rel_tol=1e-5),(x,y)
    n+=1
for row in read(ROOT/'inputs/readback.csv'):
    if row['case']!=meta['case']:continue
    t=int(row['T_K'])
    check(rho,row['rho'])
    for key in ['k','cpApp','cpSens','hRel','fL']:
        check(vals['a_'+key,t],row[key])
        pairs=[list(map(float,l.split())) for l in (SS/('SS316L_prior_'+key+'.txt')).read_text().splitlines()]
        val=next(y+(t-x)*(v-y)/(u-x) for (x,y),(u,v) in zip(pairs,pairs[1:]) if x<=t<=u)
        check(vals['ss_'+key,t],val)
assert n==77
print(job,n,'checks passed',rho,meta['material_sha'])
