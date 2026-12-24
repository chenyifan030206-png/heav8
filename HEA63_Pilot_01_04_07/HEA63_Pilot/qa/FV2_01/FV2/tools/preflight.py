from pathlib import Path
import numpy as np,re
from hardness import design,fit,Y
src=Path('reference/A02_local.java.txt').read_text(encoding='utf8')
for a,b in [('ss','SS316L_prior'),('a','A')]:
    for k in ['k','hRel']:
        m=re.search('pTable\\(m,"'+a+'_'+k+'","[^"]+","([^"]+)"',src)[1]
        x=np.array([r.split(',') for r in m.split(';') if r],float)
        np.testing.assert_array_equal(x,np.loadtxt('inputs/'+b+'_'+k+'.txt'))
        print(a,k,len(x),'exact')
d=design()
try:fit(d)
except ValueError:pass
else:raise RuntimeError('Missing measurements accepted')
# algebra-only constant and arbitrary matrix checks. Nothing written to the dataset.
d[Y]=1.
a,b=fit(d)
assert a.mae.max()==0 and b.mae.max()==0
d[Y]=np.arange(1,31).reshape(10,3)
a,b=fit(d)
assert len(a)==120 and np.isfinite(a.mae).all()
assert (b[b.model=='fixed'].mae==b[b.model=='fixed'].zero_mae).all()
print('regression plumbing OK, no measured hardness supplied')
