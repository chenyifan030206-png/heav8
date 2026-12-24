"""Seal a reviewed run. Human/agent sign-off flags are never filled by this script."""
from pilot import *
import argparse,re
p=argparse.ArgumentParser()
p.add_argument('job')
a=p.parse_args()
require(re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,47}',a.job),'job id')
manifest=json.loads((ROOT/'qa'/'assembly'/(a.job+'.json')).read_text())
z=ROOT/'jobs'/a.job
rec={k:manifest[k] for k in ('job','run_id','case','build','material_sha')}
out=ROOT/'exports'/manifest['run_id']
require(not (out/'record.json').exists(),'archive previous result first')
sign=json.loads((out/'signoff.json').read_text(encoding='utf-8-sig'))
for key in ['version','mesh','log_review','reopened','stage_gates','activations_checked','units_checked','material_readback','timing_checked','field_checks']:
    rec[key]=sign[key]
require(rec['version'].startswith('6.3') and rec['mesh']==manifest['mesh'] and all(v is True for k,v in sign.items() if k not in ('version','mesh')),'unconfirmed signoff')
rec['status']='PRIOR_ONLY'
rec['mph_sha']=sha(z/'result.mph')
rec['files']={k:sha(out/(k+'.csv')) for k in ['probe_history','power_balance','section_peak','band_features','mesh_info']}
require((out/'review.md').stat().st_size>0,'review note')
(out/'record.json').write_text(json.dumps(rec,indent=2),encoding='utf8')
print('Evidence registered. Run scripts/review.py to verify.')
