"""Offline tests only; no simulated material outputs saved or submitted."""
from pilot import *
from review import decide
from assemble import code
import subprocess
def mock():
    rows=[]
    for r in tasks().values():
        offset={'base':0.,'mesh':.2,'half':.1}[r['variant']]
        w={'01':0,'04':-1,'07':1}[r['build']]
        rows.append(dict(case=r['case'],build=r['build'],variant=r['variant'],template_sha='unit_test',rise2_K=200-30*w+offset,rise3_K=250+40*w+offset,d_mm=.8+offset*.001))
    return rows
def run():
    subprocess.run([sys.executable,str(ROOT/'scripts'/'pilot.py')],check=True)
    tests=[(a[0],a[1]) for a in [([], 'NOT_RUN'),(mock()[:1],'CONTINUE_NOMINAL'),(mock()[:9],'CONTINUE_MATERIALS'),(mock(),'CANDIDATE_ONLY')]]
    for inp,expected in tests:require(decide(inp,{})[0]==expected,'decision '+expected)
    a=mock();a[5]['rise3_K']+=30
    require(decide(a,{})[0]=='REFINE','refinement test')
    a=mock();a[11]['rise2_K']=280
    require(decide(a,{})[0]=='HOLD','sensitivity test')
    require(decide(mock(),{'bad':'fail'})[0]=='REPAIR','invalid run test')
    q=list(tasks().values());require(len(q)==39 and len(set(r['run_id'] for r in q))==39,'IDs')
    for r in q:
        s=code(r)
        require(s.count('pTable(m,')==10 and s.count('    {')==28 and r['material_sha'] in s,'embed')
    print('TESTS_OK | 7 control paths; Java input fragments for 39 rows. No 6.3 compile or solver.')
if __name__=='__main__':run()
