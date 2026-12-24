import sys,asyncio,os
from pathlib import Path
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
async def main():
    cfg=StdioServerParameters(env={k:os.environ[k] for k in ['COMSOL63_HOME'] if k in os.environ},command=sys.executable,args=[str(Path(__file__).resolve().parents[1]/'bridge.py')])
    async with stdio_client(cfg) as (r,w):
        async with ClientSession(r,w) as s:
            await s.initialize()
            names={t.name for t in (await s.list_tools()).tools}
            assert names=={'preflight','inspect_job','submit','status'}
            for tool,arg in [('preflight',{}),('inspect_job',{'job':'S00'}),('status',{'job':'S00'})]:
                z=await s.call_tool(tool,arg)
                assert not z.isError
                print(tool,z.content[0].text)
            assert (await s.call_tool('inspect_job',{'job':'../invalid'})).isError
            assert (await s.call_tool('submit',{'job':'S00','sha256':'incorrect'})).isError
            print("STDIO_OK (connection and rejection tests only; no simulation)")
if __name__=='__main__':asyncio.run(main())
