"""Isolated software test of CSV processing. No COMSOL API or output in project."""
from pilot import *
from tempfile import TemporaryDirectory
import review
def trial():
    with TemporaryDirectory() as tmp:
        t=pathlib.Path(tmp)
        row=tasks()['B01_nominal_base'];job='UNIT_TEST'
        q=t/'qa'/'assembly';q.mkdir(parents=True)
        folder=t/'exports'/row['run_id'];folder.mkdir(parents=True)
        z=t/'jobs'/job;z.mkdir(parents=True)
        # Test doubles exist only in this temporary folder and are not COMSOL files.
        for n in ('Build.java','batch.log','result.mph'):
            (z/n).write_text('TEST_DOUBLE_NOT_A_SOLUTION')
        meta=dict(row,job=job,java_sha=sha(z/'Build.java'),template_sha='TEST_ONLY')
        (q/(job+'.json')).write_text(json.dumps(meta))
        (z/'state.json').write_text(json.dumps(dict(state='needs_validation',sha256=meta['java_sha'])))
        sign=json.loads((ROOT/'templates'/'signoff.json').read_text())
        rec={k:True for k in sign}
        rec.update(meta,mesh='M1',version='6.3-software-test',status='PRIOR_ONLY',mph_sha=sha(z/'result.mph'))
        (folder/'review.md').write_text('TEST_DOUBLE')
        write(folder/'mesh_info.csv',[dict(mesh='M1',dof=100,core_mm=.25,interface_mm=.125,dt_on_s=.006,dt_wait_s=.25,dt_wait_fast_s=.05)])
        write(folder/'probe_history.csv',[dict(probe='P%02d'%j,T_K=310,g=1) for j in range(1,16)])
        write(folder/'band_features.csv',[dict(band='H%02d'%j,Tpeak_K=310) for j in range(1,11)])
        write(folder/'section_peak.csv',[dict(y_mm=y/10,z_mm=-d/10,Tmax_K=1808-10*d) for y in range(-60,61) for d in range(51)])
        history=[];E=0.;prior=0;power=0
        for tick in range(0,255200+1,5):
            active=any(a<=tick<b for a,b in [(0,38400),(78400,116800),(156800,195200)])
            new=576 if active else 0
            E+=power*.005
            history.append(dict(t_s=tick/1000,Pabs_left_W=power,Pabs_right_W=new,Pconv_W=0,Prad_W=0,Pfix_W=0,Pfeed_W=0,E_J=E,Vactive_mm3=2304,Tmin_active_K=293.15,Tmax_active_K=1808,mean_top_K=393.15))
            power=new
        write(folder/'power_balance.csv',history)
        rec['files']={i.stem:sha(i) for i in folder.glob('*.csv')}
        def dump():
            (folder/'record.json').write_text(json.dumps(rec))
        dump()
        old=review.ROOT
        try:
            review.ROOT=t
            def reject():
                try:review.verify(row)
                except ValueError:return
                raise AssertionError('invalid data passed')
            result=review.verify(row)
            require(abs(result['d_mm']-1)<.0001 and abs(result['rise2_K']-100)<1e-6,'feature extraction')
            rec['material_sha']='invalid';dump();reject()
            rec['material_sha']=row['material_sha'];dump()
            history[-1]['E_J']=0
            write(folder/'power_balance.csv',history);reject()
            rec['files']['power_balance']=sha(folder/'power_balance.csv');dump();reject()
        finally:review.ROOT=old
    print('CSV_TEST_OK: fixture depth & temperature, wrong material, hash tamper, energy rejection. Deleted temporary fixtures.')
if __name__=='__main__':trial()
