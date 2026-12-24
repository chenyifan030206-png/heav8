"""Build COMSOL diagnostic jobs, never launch or change the formal queue."""
import json,csv,math,sys,re,hashlib,argparse
from pathlib import Path
from expressions import geometrical_activation
R=Path(__file__).resolve().parents[1]
def sha(b):return hashlib.sha256(b).hexdigest()
def path(b):
    rows=[r for r in csv.DictReader((R/'inputs/tracks.csv').open()) if r['build']==b]
    if len(rows)!=28:raise ValueError('trajectory')
    return rows
def schedule(b,stage,cap,window,wait_scale=1):
    rows=path(b);out=[]
    ends={'io':.06,'split':.06,'skim':.12,'entry':.12,'travel':.48,'middle':2.64,'line':4.8,'overlap':9.6,'layer':38.4,'turn':float(rows[8]['end_s']),'full':255.2}
    stop=ends[stage]
    def add(a,c,k,d,length):
        c=min(stop,c)
        if c<=a+1e-10:return
        count=math.ceil((c-a)/length-1e-9)
        for j in range(count):
            out.append([round(a+(c-a)*j/count,10),round(a+(c-a)*(j+1)/count,10),k,d])
    last=0
    for i,r in enumerate(rows):
        a=float(r['start_s']);c=float(r['end_s'])
        if a>last:
            add(last,last+1,-1,.05*wait_scale,.5);add(last+1,a,-1,.25*wait_scale,4)
        if a>=stop:break
        add(a,a+.06,i,min(cap,.0005),.03 if stage=='split' else .06)
        add(a+.06,c-.06,i,cap,window)
        add(c-.06,c,i,min(cap,.0005),.06)
        last=c
    if stage=='full':
        add(last,last+1,-1,.05*wait_scale,.5);add(last+1,stop,-1,.25*wait_scale,4)
    assert out[0][0]==0 and out[-1][1]==stop and all(x[1]==y[0] for x,y in zip(out,out[1:]))
    return out
def once(s,a,b):
    if s.count(a)!=1:raise ValueError('review A03 revision: '+a[:70])
    return s.replace(a,b)
def code(stage='io',build='01',mesh='base',cap=.0005,window=.12,rtol=.0001,quad=8,halfwait=False,template=None):
    if cap not in [.00015,.00025,.0005,.001,.0015,.002,.003,.006] or quad not in (4,8) or not .01<=window<=.3 or rtol not in [.00005,.0001,.0002,.0005]:raise ValueError('test values')
    src=template or R/'inputs/A03.java.in'
    s=src.read_text(encoding='utf-8-sig')
    if s!=(R/'inputs/A03.java.in').read_text():raise ValueError('accepted source differs from candidate; first port & verify local fixes, same material A and plate required')
    rows=path(build)
    wins=schedule(build,stage,cap,window,.5 if halfwait else 1.)
    timing='  static final double[][] TRACK={\n'+''.join('    {'+','.join(r[k] for k in 'layer track start_s end_s x0 y0 x1 y1 W mm_per_s'.split())+'},\n' for r in rows)+'  };\n'+geometrical_activation(rows)
    s=s[:s.index('  static final double[][] TRACK=')]+timing+s[s.index('  static void block'):]
    s=once(s,'B01_nominal_base','HX_'+build+'_'+stage)
    s=once(s,'MESH_ID="M1"','MESH_ID="HX_'+mesh+'"')
    s=once(s,'"pT2","78.4[s]"','"pT2","'+rows[8]['start_s']+'[s]"')
    s=once(s,'"pDtOn","0.0005[s]"','"pDtOn","'+str(cap)+'[s]"')
    s=once(s,'t.set("rtol",0.0001)','t.set("rtol",'+str(rtol)+')')
    s=once(s,'n.set("intorder",8);',f'n.set("intorder",{quad});')
    s=s[:s.index('  static void path(')]+s[s.index('  static int[] ids('):]
    s=s[:s.index('  static void probes(')]+s[s.index('  static void repair('):]
    s=s[:s.index('  static void extra(')]
    short=stage in ('io','split','skim')
    nlanes=1 if stage not in ('overlap','layer','turn','full') else (2 if stage=='overlap' else 8)
    hx,hh={'coarse':(.40,.50),'base':(.25,.32),'fine':(.18,.24)}[mesh]
    if not short:
        w=2*nlanes
        s=once(s,'block(m,"halo",-15,-10,-1.5,6,6,1.5); block(m,"spot",-12,-8,-1,2,2,3);',f'block(m,"halo",-15,-10,-1.5,30,{w+4},1.5); block(m,"spot",-12,-8,-1,24,{w},3);')
        s=once(s,'size()!=29','size()!=28')
    s=once(s,'near.set("hmax","0.25")',f'near.set("hmax","{hx}")')
    s=once(s,'halo.set("hmax","0.32")',f'halo.set("hmax","{hh}")')
    # Full-build meshes are cost tests. All 28 domains remain; layers 2/3 require a finer A mesh.
    core=hx if stage in ('turn','full') else 1.5
    inter=hh if stage in ('turn','full') else 1.5
    end=(R/'scripts/Window.java.in').read_text()
    win=','.join('{'+','.join(map(str,z))+'}' for z in wins)
    end=end.replace('@WINS@',win).replace('@CORE@',str(core)).replace('@INTER@',str(inter)).replace('@SLICE@',str(not short and stage!='entry').lower())
    # Keep large schedules out of the JVM's 64k static initializer.
    expr='  static final double[][] WIN={'+win+'};'
    chunks=[wins[j:j+48] for j in range(0,len(wins),48)]
    parts=['  static double[][] loadWins(){java.util.List<double[]> q=new java.util.ArrayList<>();']
    parts+=['    wPart'+str(j)+'(q);' for j in range(len(chunks))]
    parts+=['    return q.toArray(new double[0][]);}','  static final double[][] WIN=loadWins();']
    for j,chunk in enumerate(chunks):
        parts+=['  static void wPart'+str(j)+'(java.util.List<double[]> q){']+['    q.add(new double[]{'+','.join(map(str,z))+'});' for z in chunk]+['  }']
    return s+once(end,expr,'\n'.join(parts)),wins
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('stage',choices='io split skim entry travel middle line overlap layer turn full'.split())
    p.add_argument('job');p.add_argument('--build',choices=['01','04','07'],default='01');p.add_argument('--mesh',choices=['base','coarse','fine'],default='base')
    p.add_argument('--cap',type=float,default=.0005);p.add_argument('--window',type=float,default=.12)
    p.add_argument('--rtol',type=float,default=.0001);p.add_argument('--quad',type=int,default=8,choices=[4,8])
    p.add_argument('--halfwait',action='store_true');p.add_argument('--template',type=Path)
    a=vars(p.parse_args());j=a.pop('job')
    if not re.fullmatch('HX_[a-zA-Z0-9_]{1,36}',j):raise ValueError('new HX_ id required')
    root=Path.cwd();dest=root/'jobs'/j;meta=root/'qa'/(j+'_plan.json')
    if not (root/'bridge.py').is_file() or meta.exists() or (root/'qa'/j).exists():raise ValueError('project or job ID')
    s,w=code(**a);dest.mkdir();(dest/'Build.java').write_bytes(s.encode())
    a.update(sha=sha(s.encode()),windows=w,job=j,stage_status='GENERATED_DIAGNOSTIC_ONLY')
    with meta.open('x',encoding='utf8') as f:json.dump(a,f,indent=2,default=str)
    print(j,len(w),'windows',a['sha'])
