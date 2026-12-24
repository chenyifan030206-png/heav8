"""Embed material tables + nominal timing into a trusted local COMSOL Java model."""
from pilot import *
from expressions import geometrical_activation
import re, subprocess, argparse
def code(row):
    folder=matfolder(row['case'])
    require(signature(sorted(folder.glob('*.txt')))==row['material_sha'],'unexpected materials')
    rho=(folder/'A_rho.txt').read_text().splitlines()[0].split()[1]
    units={'k':'W/(m*K)','cpApp':'J/(kg*K)','cpSens':'J/(kg*K)','hRel':'J/kg','fL':'1'}
    helpers="""
  static void pTable(Model m,String tag,String unit,String rows) {
    String[] r=rows.split(";");
    String[][] data=new String[r.length][2];
    for (int i=0;i<r.length;i++) data[i]=r[i].split(",");
    m.func().create(tag,"Interpolation");
    m.func(tag).set("source","table");
    m.func(tag).set("funcname",tag);
    m.func(tag).set("table",data);
    m.func(tag).set("argunit","K");
    m.func(tag).set("fununit",unit);
    m.func(tag).set("interp","linear");
    m.func(tag).set("extrap","const");
  }
  static void pInstall(Model m){
"""
    param={'rhoA':rho+'[kg/m^3]','rhoSS':'7904[kg/m^3]','pEta':'0.32','pRadius':'2[mm]','pInit':'293.15[K]','pAmb':'293.15[K]','pFeed':'293.15[K]','pFix':'293.15[K]','pHfix':'500[W/(m^2*K)]','pHconv':'15[W/(m^2*K)]','pEmiss':'0.4','pWidth':'0.4[mm]','pDcap':'1e-4','pDk':'1e-6','pT2':row['start2_s']+'[s]','pT3':row['start3_s']+'[s]','pDtOn':row['dt_on_s']+'[s]','pDtFast':row['dt_wait_fast_s']+'[s]','pDtWait':row['dt_wait_s']+'[s]'}
    for key,val in param.items():helpers+=f'    m.param().set("{key}","{val}");\n'
    for tag,path,file,mat,density in [('a',folder,'A_','matA','rhoA'),('ss',SS,'SS316L_prior_','matSS','rhoSS')]:
        for key,unit in units.items():
            rows=';'.join(','.join(line.split()) for line in (path/(file+key+'.txt')).read_text().splitlines())
            require(len(rows)<60000,'large literal')
            helpers+=f'    pTable(m,"{tag}_{key}","{unit}","{rows}");\n'
        helpers+=f'    m.component("comp1").material().create("{mat}","Common");\n'
        for k,v in [('density',density),('thermalconductivity',tag+'_k(T)'),('heatcapacity',tag+'_cpApp(T)')]:
            helpers+=f'    m.component("comp1").material("{mat}").propertyGroup("def").set("{k}","{v}");\n'
    helpers+='  }\n'
    c=next(z for z in read(A/'audit'/'cases.csv') if z['case']==row['case'])
    for k,v in [('RUN_ID',row['run_id']),('MESH_ID',row['mesh']),('MATERIAL_SHA',row['material_sha'])]:
        helpers+='  static final String '+k+'="'+v+'";\n'
    helpers+='  static final double T01='+c['T01_K']+', T99='+c['T99_K']+';\n'
    helpers+='  static final double[][] TRACK={\n'
    for i in tracks(row['build']):
        helpers+='    {'+','.join(i[k] for k in 'layer track start_s end_s x0 y0 x1 y1 W mm_per_s'.split())+'},\n'
    return helpers+'  };\n'+geometrical_activation(tracks(row['build']))
def assemble(run,template,job):
    row=tasks()[run]
    require(re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,47}',job),'invalid job')
    base=template.read_text(encoding='utf-8-sig')
    require(base.count('/*PILOT_EMBED*/')==1 and 'pInstall(m)' in base,'template must install pilot materials once')
    if template.name=='Pilot.java.in':require('GEOMETRY_ONLY' not in base and 'study(' in base,'local study not implemented')
    raw=base.replace('/*PILOT_EMBED*/',code(row)).encode('utf8')
    dest=ROOT/'jobs'/job;dest.mkdir(exist_ok=False)
    (dest/'Build.java').write_bytes(raw)
    meta=dict(row,job=job,template_sha=sha(template),java_sha=sha(dest/'Build.java'))
    log=ROOT/'qa'/'assembly';log.mkdir(exist_ok=True,parents=True)
    (log/(job+'.json')).write_text(json.dumps(meta,indent=2))
    print(job,meta['java_sha'])
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('run',choices=tasks())
    p.add_argument('--job')
    g=p.add_mutually_exclusive_group()
    g.add_argument('--material',action='store_true')
    g.add_argument('--geometry',action='store_true')
    args=p.parse_args()
    subprocess.run([sys.executable,str(ROOT/'scripts'/'pilot.py')],check=True)
    template=ROOT/'templates'/('Material.java.in' if args.material else ('Geometry.java.in' if args.geometry else 'Pilot.java.in'))
    if not template.is_file():sys.exit('Missing local templates/Pilot.java.in. Codex must implement the 6.3 study following AGENTS.md and docs/MODEL.md first.')
    if not args.geometry and not args.material:
        row=tasks()[args.run]
        if int(row['order'])>9:
            subprocess.run([sys.executable,str(ROOT/'scripts'/'review.py')],check=True)
            decision=json.loads((ROOT/'reports'/'issues.json').read_text(encoding='utf8'))['status']
            require(decision in ('CONTINUE_MATERIALS','HOLD','CANDIDATE_ONLY'),'must verify the nine nominal runs first')
    assemble(args.run,template,args.job or ('MAT_'+args.run if args.material else ('GEO_'+args.run if args.geometry else args.run)))
