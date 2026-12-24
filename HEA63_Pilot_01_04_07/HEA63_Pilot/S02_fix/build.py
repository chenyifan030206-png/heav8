"""Generate only short-window jobs. No COMSOL or MCP imports, no network."""
from pathlib import Path
import hashlib,re,json,argparse,itertools,difflib
HERE=Path(__file__).resolve().parent
SHA='0fd9c7fc51a83aa73f7e2b3b23a476ce84e7e242796fcd180fd4c67cc11c6d5b'
def digest(b):return hashlib.sha256(b).hexdigest()
def source(path):
    b=path.read_bytes().replace(b'\r\n',b'\n')
    if digest(b)!=SHA: raise ValueError('S02_halo/Build.java differs from 9d4aa73. Review diff first.')
    return b.decode()
def once(s,a,b):
    if s.count(a)!=1:raise ValueError(a)
    return s.replace(a,b)
# Generate explicit COMSOL variables. Geometry is affine P1. atlocal is ONLY used for x,y,z.
def definitions(mode):
    v={}
    xyz='xyz'
    for i,ref in enumerate(['0,0,0','1,0,0','0,1,0','0,0,1']):
        for a in xyz:
            v[f'rV{i}{a}']=f'atlocal({ref},{a})'
            if i:v[f'rE{i}{a}']=f'rV{i}{a}-rV0{a}'
        v[f'rT{i}']='T+'+'+'.join(f'(rV{i}{a}-{a})*T{a}' for a in xyz)
    for i,j,k in [(1,2,3),(2,3,1),(3,1,2)]:
        for a,b,c in ['xyz','yzx','zxy']:
            v[f'rC{i}{a}']=f'rE{j}{b}*rE{k}{c}-rE{j}{c}*rE{k}{b}'
    v['rDet']='+'.join('rE1'+a+'*rC1'+a for a in xyz)
    for a in xyz:
        for i in (1,2,3):v[f'rG{i}{a}']=f'rC{i}{a}/rDet'
        v['rG0'+a]='-'+'-'.join(f'rG{i}{a}' for i in (1,2,3))
    weak=[];diss=[]
    for i,j in itertools.combinations(range(4),2):
        e=str(i)+str(j)
        v['rPos'+e]='max(0[1/m^2],'+'+'.join(f'rG{i}{a}*rG{j}{a}' for a in xyz)+')'
        v['rJ'+e]='+'.join(f'(rV{i}{a}-rV{j}{a})*T{a}' for a in xyz)
        v['rW'+e]='1' if mode=='full' else f'1/(1+(max(0[K],min(rT{i},rT{j})-pFeed)/(rBand+0.1*abs(rJ{e})))^2)'
        fac=f'rPos{e}*rW{e}*rJ{e}'
        weak.append(fac+'*('+'+'.join(f'(rV{i}{a}-rV{j}{a})*test(T{a})' for a in xyz)+')')
        diss.append(fac+'*rJ'+e)
    v['rGraphD']='+'.join(diss)
    return v,'+'.join(weak)
def graph(mode):
    var,expr=definitions(mode)
    lines=['  static void repair(Model m){','    var c=m.component("comp1");',
           '    c.variable().create("rEdge");var e=c.variable("rEdge");']
    lines.extend(f'    e.set("{k}","{s}");' for k,s in var.items())
    for dom,k in [('domSS','ss_k(T)'),('domA','bkPilot*a_k(T)')]:
        tag="rDiff"+dom
        lines.extend([f'    c.common().create("{tag}","WeakContribution");',
                      f'    c.common("{tag}").selection().named("{dom}");',
                      f'    c.common("{tag}").set("weakExpression","-({k})*({expr})");'])
    return '\n'.join(lines+['  }',''])
# M0: exactly original BDF2 controls, M1: only order, M2: time-control reference.
# Window is short to isolate entrance behavior. No formal queue targets.
CASES={
 'order':dict(legacy=True),'time':{},'local':dict(mode='local'),'half':dict(mode='local',cap=.00025),
 'full':dict(mode='full'),'zero':dict(mode='local',off=True),'cold':dict(mode='local',off=True,cold=True),
 'narrow':dict(mode='local',width=.2),'wide':dict(mode='local',width=.6),
 'delta':dict(mode='local',delta=True),'band':dict(mode='local',band=2.5),
 'fine':dict(mode='local',fine=True),'onset':dict(mode='local',end=.004),
 'extend':dict(mode='local',end=.12),'coldhalf':dict(mode='local',off=True,cold=True,cap=.00025)}
def config(case):
    q=dict(mode='none',end=.06,cap=.0005,legacy=False,band=5.,width=.4,delta=False,off=False,cold=False,fine=False)
    q.update(CASES[case])
    if q['legacy']:q['cap']=.006
    return q
def audit(mode):
    s="""
  static void extra(Model m){
    for(String k:new String[]{"Min","Max"}){
      String tag=k+"rawA";m.result().numerical().create(tag,k+"Volume");
      var n=m.result().numerical(tag);n.selection().named("domA");
      n.set("expr",new String[]{"T"});n.set("unit",new String[]{"K"});
      System.out.println(tag+" "+java.util.Arrays.toString(n.getReal()[0]));
    }
    for(String tag:new String[]{"MindomSS","MindomA","MinrawA","MaxdomSS","MaxdomA","MaxrawA"}){
      var n=m.result().numerical(tag);n.set("includepos",true);
      System.out.println("POS "+tag+" "+java.util.Arrays.deepToString(n.getReal()));
      n.set("includepos",false);
    }
    double[][] pts={{-11.180876619194661,-12.,-12.,-11.75,-11.5,-11.5},
      {-7.264281211259299,-7.6043934548098004,-7.,-7.,-7.,-7.},
      {-.24690389409317773,.5002037391334975,-.25,1.9,-.25,-.5}};
    double[][][] r=interp(m,"entryHist",pts,"T","x/1[mm]","y/1[mm]","z/1[mm]");
    for(int i=0;i<pts[0].length;i++){
      double[] v=new double[r[0].length];
      for(int j=0;j<v.length;j++){
        v[j]=r[0][j][i];
        for(int a=0;a<3;a++)if(!(Math.abs(pts[a][i]-r[a+1][j][i])<1e-5))
          throw new IllegalStateException("entry coordinate");
      }
      System.out.println("entry"+i+" "+java.util.Arrays.toString(v));
    }
"""
    if mode!='none':
        for dom,k in [('domSS','ss_k(T)'),('domA','bkPilot*a_k(T)')]:
            for tag,e in [('diff','rGraphD'),('phys','(Tx^2+Ty^2+Tz^2)')]:
                s+=f'    integral(m,"{tag}{dom}","{dom}","{k}*{e}","W*K");\n'
    return s+'  }\n'
def model(case):
    q=config(case);mode=q['mode']
    s=source(HERE/'reference/halo.java.in')
    s=once(s,'t.set("maxorder",2)','t.set("maxorder",1)')
    if not q['legacy']:
        s=once(s,'t.set("rtol",0.001)','t.set("rtol",0.0001)')
        s=once(s,'t.set("atolglobal",0.05)','t.set("atolglobal",0.0005)')
        s=once(s,'t.set("initialstepbdf",0.00001)','t.set("initialstepbdf",0.000002)')
        s=once(s,'t.feature("fc1").set("maxiter",15)','t.feature("fc1").set("maxiter",25)')
        s=once(s,'"pDtOn","0.006[s]"',f'"pDtOn","{q["cap"]}[s]"')
    if q['off']:s=once(s,'"powerPilot",p);','"powerPilot","0[W]");')
    if q['cold']:
        for p in ('pInit','pAmb','pFix'):s=once(s,f'"{p}","293.15[K]"',f'"{p}","500[K]"')
    if q['delta']:
        s=once(s,'"pDcap","1e-4"','"pDcap","1e-5"')
        s=once(s,'"pDk","1e-6"','"pDk","1e-7"')
    if q['fine']:
        s=once(s,'near.set("hmax","0.25")','near.set("hmax","0.18")')
        s=once(s,'halo.set("hmax","0.32")','halo.set("hmax","0.24")')
    s=once(s,'"pWidth","0.4[mm]"',f'"pWidth","{q["width"]}[mm]"')
    s=once(s,'  public static void main', (graph(mode) if mode!='none' else '')+audit(mode)+'  public static void main')
    setup=f'    m.param().set("rBand","{q["band"]}[K]");repair(m);\n' if mode!='none' else ''
    setup+='    System.out.println("REPAIR '+case+'");\n'
    s=once(s,'    solve(m,"0 0.06","pDtOn");',setup+f'    solve(m,"0 {q["end"]}","pDtOn");')
    s=once(s,'extrema(m);probes(m);balance(m);','extrema(m);probes(m);balance(m);extra(m);')
    return s
def reader(case,parent):
    if not re.fullmatch(r'R02_[A-Za-z0-9_]{1,36}',parent):raise ValueError('parent id')
    s=model(case)
    return s[:s.index('  public static void main')]+'''  public static void main(String[] args)throws Exception{
    Model m=ModelUtil.loadCopy("Verify","../'''+parent+'''/result.mph");
    for(String tag:m.result().numerical().tags())m.result().numerical().remove(tag);
    System.out.println("REPAIR '''+case+'''");
    System.out.println("TIMES "+java.util.Arrays.toString(m.sol("sol1").getPVals()));
    extrema(m);probes(m);balance(m);extra(m);
    m.save("result.mph");
  }
}
'''
def jobid(case,run):
    if not re.fullmatch('[a-zA-Z0-9]{1,12}',run):raise ValueError('use a new short run id')
    return 'R02_'+run+'_'+case
def generate(root,case,run,read=False):
    source(root/'jobs/S02_halo/Build.java')
    j=jobid(case,run); code=reader(case,j) if read else model(case)
    if read:
        f=root/'jobs'/j/'result.mph'
        if not f.is_file() or f.stat().st_size<1:raise ValueError('missing parent MPH')
        j+='_read'
    path=root/'jobs'/j
    if (root/'qa'/j).exists() or (root/'qa'/(j+'.jsonl')).exists():raise FileExistsError(j)
    path.mkdir()
    (path/'Build.java').write_bytes(code.encode())
    return j
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('case',choices=CASES);a.add_argument('run')
    a.add_argument('--root',type=Path,default=Path.cwd());a.add_argument('--read',action='store_true')
    x=a.parse_args();j=generate(x.root,x.case,x.run,x.read);print(j,digest((x.root/'jobs'/j/'Build.java').read_bytes()))
