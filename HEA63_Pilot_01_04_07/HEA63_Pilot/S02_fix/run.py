"""One named experiment per call. Execute only previously reviewed generated source."""
from verify import *
import os,asyncio
async def submit(root,j,expected):
    from mcp import ClientSession,StdioServerParameters
    from mcp.client.stdio import stdio_client
    cfg=StdioServerParameters(env={'COMSOL63_HOME':os.environ['COMSOL63_HOME'],'PYTHONUTF8':'1'},command=sys.executable,args=[str(root/'bridge.py')])
    async with stdio_client(cfg) as (r,w), ClientSession(r,w) as s:
        await s.initialize()
        tools={t.name for t in (await s.list_tools()).tools}
        require({'preflight','inspect_job','submit','status'}<=tools,'MCP schema')
        async def call(name,**kw):
            z=await s.call_tool(name,kw)
            if z.isError:raise RuntimeError(z.content[0].text)
            return json.loads(z.content[0].text)
        pre=await call('preflight')
        require(Path(pre['project']).resolve()==root and pre['found'] and not pre['busy'],'MCP preflight')
        print(pre,flush=True)
        info=await call('inspect_job',job=j)
        require(info['files']==['Build.java'] and info['sha256']==digest(expected),'generated source mismatch')
        with (root/'qa'/(j+'.jsonl')).open('x',encoding='utf8') as f:
            def log(obj):print(json.dumps(obj),file=f,flush=True)
            log(pre);log(info);log(await call('submit',job=j,sha256=info['sha256']))
            while True:
                await asyncio.sleep(15)
                z=await call('status',job=j);log(z)
                state=json.loads(z['state'])['state'];print(j,state,flush=True)
                if state=='needs_validation':return
                require(state in ('compile','batch','queued'),'see jobs/'+j+' and qa/'+j+'.jsonl')
def main():
    a=argparse.ArgumentParser();a.add_argument('case',choices=['star',*CASES]);a.add_argument('run')
    a.add_argument('--execute',action='store_true');a.add_argument('--read',action='store_true');a.add_argument('--audit-only',action='store_true')
    x=a.parse_args();root=Path.cwd().resolve();case=x.case;run=x.run;parent=jobid(case,run)
    source(root/'jobs/S02_halo/Build.java')
    require((root/'qa').is_dir() and (root/'bridge.py').is_file(),'run at HEA63_Pilot root')
    require(not (x.audit_only and x.execute),'incompatible options')
    j=parent+('_read' if x.read else '')
    if case=='star':
        require(not x.read,'star is already a readback')
        import subprocess
        cmd=[sys.executable,str(HERE/'star.py')]
        if not x.audit_only and not x.execute:subprocess.run(cmd+['prepare',run],check=True)
        code=(HERE/'star.java.in').read_bytes()
    else:
        if not x.audit_only and not x.execute:generate(root,case,run,x.read)
        code=(reader(case,parent) if x.read else model(case)).encode()
    require((root/'jobs'/j/'Build.java').read_bytes()==code,'inspect difference, do not overwrite')
    print(j,digest(code),flush=True)
    if not x.execute and not x.audit_only:
        print('Prepared only. Review Build.java. Repeat same command with --execute to submit.');return
    if x.execute:
        require(not (root/'qa'/j).exists(),'occupied QA path')
        asyncio.run(submit(root,j,code))
    if case=='star':
        subprocess.run(cmd+['audit',run],check=True);return
    r=audit(root,case,run,x.read)
    print(json.dumps(r,indent=2))
    if r['flags']:sys.exit(2)
if __name__=='__main__':main()
