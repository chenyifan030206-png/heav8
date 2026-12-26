from pathlib import Path
p=Path("basis.py")
s=p.read_text().replace('def phase(job,X,Y,z,T,s):','''@lru_cache
def traced(job):
    return 'v0.set("gA","cPow")' in Path('../../jobs/'+job+'/Build.java').read_text()
def phase(job,X,Y,z,T,s,m=None):''').replace('def support(job,X,Y,z,T,s):','def support(job,X,Y,z,T,s,m=None):').replace("    return (1-A)*", "    if traced(job):\n        assert m is not None\n        A=m\n    return (1-A)*").replace("for k in (10,11,2,3)),s)","for k in (10,11,2,3)),s,op(U[8,i]))")
p.write_text(s)
pairs={
    'inside.py':[('phase(job,X,Y,z,T,s)','phase(job,X,Y,z,T,s,A)'),('at(z),temp,s)','at(z),temp,s,at(A))')],
    'split.py':[('f(2),f(3),tm)','f(2),f(3),tm,f(8))')],
    'render.py':[('ty,tz,tt=interpolate2','ty,tz,tt,ta=interpolate2'),('xx,yy,z,T])','xx,yy,z,T,A])'),('tx,ty,tz,tt,s)','tx,ty,tz,tt,s,ta)')],
    'interface.py':[('from basis import evaluate','from basis import traced,evaluate'),('def props(x,y,z,T,time):','def props(x,y,z,T,time,C):'),('        rho=7904','        if traced(name):A=C\n        rho=7904'),('quad(T),s)','quad(T),s,quad(A))'),('temp,s)','temp,s,surface(A))'),('props(X,Y,z,T,s)','props(X,Y,z,T,s,A)')]
}
for name,items in pairs.items():
 p=Path(name);s=p.read_text()
 for old,new in items:
    assert old in s,old
    s=s.replace(old,new)
 p.write_text(s)

