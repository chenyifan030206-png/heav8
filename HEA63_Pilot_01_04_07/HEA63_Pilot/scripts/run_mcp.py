import sys,asyncio,os,json,hashlib
from pathlib import Path
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
root=Path(__file__).resolve().parents[1]
async def main():
    cfg=StdioServerParameters(env={'COMSOL63_HOME':os.environ['COMSOL63_HOME'],'PYTHONUTF8':'1'},command=sys.executable,args=[str(root/'bridge.py')])
    async with stdio_client(cfg) as (r,w), ClientSession(r,w) as s:
        await s.initialize()
        schema={t.name:t.inputSchema for t in (await s.list_tools()).tools}
        (root/'qa/schema.json').write_text(json.dumps(schema,indent=2))
        async def call(name,**kwargs):
            z=await s.call_tool(name,kwargs)
            if z.isError: raise RuntimeError(z.content[0].text)
            return json.loads(z.content[0].text)
        for job in sys.argv[1:]:
            p=root/'jobs'/job
            pre=await call('preflight')
            assert Path(pre['project'])==root and pre['found'] and not pre['busy']
            info=await call('inspect_job',job=job)
            sha=hashlib.sha256((p/'Build.java').read_bytes()).hexdigest()
            assert sha==info['sha256'] and info['files']==['Build.java']
            with (root/'qa'/(job+'.jsonl')).open('x',encoding='utf8') as f:
                for obj in [pre,info,await call('submit',job=job,sha256=sha)]:
                    print(json.dumps(obj),file=f,flush=True)
                while True:
                    await asyncio.sleep(20)
                    z=await call('status',job=job)
                    print(json.dumps(z),file=f,flush=True)
                    state=json.loads(z['state'])['state']
                    print(job,state,flush=True)
                    if state=='needs_validation':break
                    if state not in ('compile','batch','queued'):sys.exit(1)
asyncio.run(main())
