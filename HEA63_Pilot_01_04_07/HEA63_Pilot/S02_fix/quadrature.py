"""Isolated 4 ms quadrature diagnostics. Original generator and checks are unchanged."""
import build,verify,run,sys
from build import once
base=build.model
groups={'mass':['lumpdomSS','lumpdomA'],'feed':['diagFeed'],'edge':['rDiffdomSS','rDiffdomA']}
groups['both']=groups['mass']+groups['feed']
groups['match']=groups['both']+groups['edge']
def variant(case):
    code=base(case)
    if case not in groups:return code
    names=','.join('"'+s+'"' for s in groups[case])
    change='    for(String tag:new String[]{'+names+'})m.component("comp1").common(tag).set("integrationOrder","2");\n'
    change+='    for(String tag:m.component("comp1").common().tags())System.out.println("QUAD "+tag+" "+m.component("comp1").common(tag).getString("integrationOrder"));\n'
    return once(code,'    solve(m,',change+'    solve(m,')
for c in groups:build.CASES[c]=dict(mode='local',end=.004)
build.model=verify.model=run.model=variant
if __name__=='__main__':
    assert sys.argv[1] in groups and sys.argv[2]=='A01'
    run.main()
