"""Only invoke after reviewing the Java source, project licenses and stage evidence."""
from audit import *
import asyncio
def main():
    p=argparse.ArgumentParser();p.add_argument('job');p.add_argument('accepted_local');x=p.parse_args()
    root=Path.cwd().resolve();j=x.job;old=x.accepted_local
    check(re.fullmatch('HX_[A-Za-z0-9_]{1,36}',j) and re.fullmatch('R02_A03[A-Za-z0-9]+_local',old),'job ID')
    for c in ['local','cold','zero','half']:
        for suffix in ['','_read']:
            tag=old[:-5]+c+suffix
            rep=json.loads((root/'qa'/tag/'report.json').read_text())
            check(rep['status']=='SHORT_CHECK_ONLY' and not rep['flags'] and rep['reopened']==bool(suffix),'A03 evidence '+tag)
    ref=(root/'jobs'/old/'Build.java').read_bytes().replace(b'\r\n',b'\n')
    check(ref==(R/'inputs/A03.java.in').read_bytes().replace(b'\r\n',b'\n'),'port revised A03 physics before using this source')
    m=json.loads((root/'qa'/(j+'_plan.json')).read_text());data=(root/'jobs'/j/'Build.java').read_bytes()
    check(sha(data)==m['sha'] and j==m['job'],'new job checksum')
    check(not (root/'qa'/j).exists(),'occupied')
    sys.path.insert(0,str(root/'S02_A03'))
    from run import submit
    asyncio.run(submit(root,j,data))
    if m['stage']=='meter':
        import verify
        d,_,_=verify.parse(root/'jobs'/j/'console.log','local')
        r=verify.stats(d,'local')
        time={l.split()[1]:float(l.split()[2]) for l in (root/'jobs'/j/'console.log').read_text(errors='replace').splitlines() if l.startswith('TIMER ')}
        check(len(time)==10,'incomplete clocks')
        r.update(job=j,stage='meter',timers_s=time,steps=len(d['TIMES'])-1,peak_K={k:max(d[k]) for k in ('MaxdomSS','MaxdomA','MaxrawA')})
        dest=root/'qa'/j;dest.mkdir()
        (dest/'summary.json').write_text(json.dumps(r,indent=2))
        print(r);return 2 if r['flags'] else 0
    return 2 if audit(root,j)['flags'] else 0
if __name__=='__main__':sys.exit(main())
