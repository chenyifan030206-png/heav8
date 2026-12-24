"""Add wall clocks only to the accepted source, no model changes. Requires A03/run.py."""
from generate import *
def meter(s):
    a=s.index('  public static void main')
    t=s[a:]
    for op,k in [('geometry(m);','geometry'),('grid(m,1.5,1.5);','mesh'),('a3setup(m);','physics'),('solve(m,"0 0.06","pDtOn");','solve'),('extrema(m);','extrema'),('probes(m);','probes'),('balance(m);','balance'),('extra(m);','extra')]:
        t=once(t,op,op+'tickHX("'+k+'");')
    x=t.split('m.save("result.mph");')
    if len(x)!=3:raise ValueError('inspect new save sequence')
    t=x[0]+'m.save("result.mph");tickHX("save1");'+x[1]+'m.save("result.mph");tickHX("save2");'+x[2]
    return s[:a]+'''  static long hxMark=System.nanoTime();
  static void tickHX(String s){long n=System.nanoTime();System.out.println("TIMER "+s+" "+(n-hxMark)*1e-9);hxMark=n;}
'''+t
if __name__=='__main__':
    j=sys.argv[1]
    if not re.fullmatch('HX_[a-zA-Z0-9_]{1,36}',j):raise ValueError(j)
    d=Path('jobs')/j;d.mkdir()
    s=meter((R/'inputs/A03.java.in').read_text())
    (d/'Build.java').write_bytes(s.encode())
    with (Path('qa')/(j+'_plan.json')).open('x') as f:json.dump(dict(sha=sha(s.encode()),stage='meter',job=j),f)
    print(j,sha(s.encode()))
