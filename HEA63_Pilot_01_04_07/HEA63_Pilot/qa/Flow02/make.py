from pathlib import Path
import sys,hashlib
job,ds,mesh,out,end,dt=sys.argv[1:7]
r=Path('../../jobs')/job;r.mkdir()
src=Path('template.in').read_text(encoding='utf-8-sig')
base=Path('../../jobs/R02_A02_local/Build.java').read_bytes()
assert hashlib.sha256(base).hexdigest()=='abeed30b2d0f1ae6deb915e3cc9da5126971d49a105f48425920e2289fb4b65e'
text=base.decode()
tab=text[text.index('static void pTable'):text.index('static void pInstall')]+'static void properties(Model m){\n'+'\n'.join(i for i in text.splitlines() if i.strip().startswith('pTable(m,') and 'cpSens' not in i)+'\n}'
for a,b in dict(TABLES=tab,DS=ds,MESH=mesh,OUT=out,END=end,DT=dt,OPTIONS='').items():src=src.replace('@'+a+'@',b)
assert src.count('pTable(m,')==8 and '@' not in src
(r/'Build.java').write_bytes(src.encode())
print(hashlib.sha256(src.encode()).hexdigest())
