import subprocess,runpy,sys,time,json,pathlib
d=pathlib.Path(__file__).resolve().parent
orig=subprocess.run
def measured(cmd,**opts):
    if cmd[0]==sys.executable:return orig(cmd,**opts)
    label='compile' if '-O3' in cmd else pathlib.Path(cmd[5]).name
    print(label,flush=True)
    t=time.perf_counter()
    try:return orig(['/usr/bin/time','-f','%e,%U,%S,%M,%I,%O,%x','-o',str(d/(label+'.time'))]+cmd,**opts)
    finally:
        with open(d/'timing.jsonl','a') as f:print(json.dumps([label,time.perf_counter()-t,(d/(label+'.time')).read_text().strip(),cmd[1:]]),file=f)
subprocess.run=measured
sys.argv=['HX_fast/scripts/run_fv.py','replicate',str(d/'fv_runs')]
runpy.run_path(sys.argv[0],run_name='__main__')
