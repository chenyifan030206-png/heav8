"""Offline checks, no solver and no local project modified. Run without -O."""
import tempfile,random,math,sys
from verify import *
from star import vectors,dot
def mathcheck():
    # Evaluate only the fixed formulas emitted by definitions(). No model/log input.
    rng=random.Random(917)
    for step in range(120):
        p=[[rng.uniform(-.003,.003) for a in range(3)] for i in range(4)]
        vol,G=vectors(p)
        if vol<1e-13:continue
        th=[rng.uniform(290,1400) for i in range(4)];th[0]=rng.uniform(292,294)
        grad=[dot(th,g) for g in zip(*G)]
        center=[sum(a)/4 for a in zip(*p)]
        def atlocal(i,j,k,a):return p[i+2*j+3*k]['xyz'.index(a)]
        for mode in ['full','local']:
            v,weak=definitions(mode)
            env=dict(zip('xyz',center));env.update(zip(('Tx','Ty','Tz'),grad))
            env.update(max=max,min=min,abs=abs,atlocal=atlocal,pFeed=293.15,rBand=5.,T=sum(th)/4)
            def formula(s):
                s=s.replace('0[1/m^2]','0').replace('0[K]','0').replace('^','**')
                s=re.sub(r'atlocal\((\d,\d,\d),([xyz])\)',r"atlocal(\1,'\2')",s)
                return eval(s,{"__builtins__":{}},env)
            for k,e in v.items():env[k]=formula(e)
            add=[]
            for i in range(4):
                require(abs(th[i]-env['rT'+str(i)])<1e-7,'vertex interpolation')
                for l,a in enumerate('xyz'):env['testT'+a]=G[i][l]
                add.append(formula(re.sub(r'test\((T[xyz])\)',r'test\1',weak)))
                expected=0.
                for j in range(4):
                    if i==j:continue
                    w=1. if mode=='full' else 1/(1+(max(0,min(th[i],th[j])-293.15)/(5+.1*abs(th[i]-th[j])))**2)
                    expected+=max(0,dot(G[i],G[j]))*w*(th[i]-th[j])
                require(abs(expected-add[i])<1e-8*max(1e3,abs(expected),max(map(abs,add))),'edge correction')
            require(abs(sum(add))<=1e-8*max(1,max(map(abs,add))),'row sum')
            require(math.isclose(dot(add,th),env['rGraphD'],rel_tol=1e-8,abs_tol=1e-4) and env['rGraphD']>=0,'dissipation')
    print('PASS element orientation, vertex, weak form, conservation and dissipation')
def test():
    require(sys.flags.optimize==0,'run without -O')
    r=archive_check();print('PASS archive replay',r['flags'],r['relative'])
    b=source(HERE/'reference/halo.java.in')
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);p=root/'jobs/S02_halo';p.mkdir(parents=True)
        (p/'Build.java').write_bytes(b.replace('\n','\r\n').encode())
        for case in CASES:
            j=generate(root,case,'dry1')
            s=model(case); q=config(case)
            require(s.count('pTable(m,')==b.count('pTable(m,') and 'laginterp' in s and 'diagFeed' in s,'inherited')
            require(s.count('atlocal(')==(0 if q['mode']=='none' else 12),'coordinates')
            require(s.count('500[K]')==3*q['cold'],'hot boundary')
            require('loadCopy' in reader(case,j),'readback')
        try:generate(root,'local','dry1')
        except FileExistsError:pass
        else:raise ValueError('overwrite')
        print('PASS',len(CASES),'short-job variants and overwrite refusal')
    mathcheck()
    print('OFFLINE ONLY. No COMSOL compilation or MPH validation.')
if __name__=='__main__':test()
