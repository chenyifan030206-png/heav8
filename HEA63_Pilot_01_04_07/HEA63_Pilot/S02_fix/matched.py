"""S02 A02: match supplemental quadrature to the measured order of ht.
Keep A01 generation and numerical acceptance logic unchanged.
"""
import build,verify,run,sys,compare
from pathlib import Path
base=build.model
def matched(case):
    code=base(case)
    if build.config(case)['mode']=='none':return code
    return build.once(code,'    solve(m,','''    for(String tag:new String[]{"lumpdomSS","lumpdomA","diagFeed","rDiffdomSS","rDiffdomA"})m.component("comp1").common(tag).set("integrationOrder","2");
    for(String tag:m.component("comp1").common().tags())System.out.println("QUAD "+tag+" "+m.component("comp1").common(tag).getString("integrationOrder"));
    solve(m,''')
build.model=verify.model=run.model=compare.model=matched
if __name__=='__main__':
    if sys.argv[1]=='compare':
        sys.exit(2 if compare.compare('A02',Path.cwd()) else 0)
    if sys.argv[2]!='A02' or sys.argv[1] not in build.CASES:raise ValueError('only S02 A02')
    run.main()
