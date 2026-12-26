from pathlib import Path
import sys,hashlib
job=sys.argv[1];new=Path('../../jobs/'+job+'re');new.mkdir()
s=Path('../../jobs/FS15re/Build.java').read_text().replace('FS15',job)
s=s.replace('  m.save("result.mph");', '''  m.result().numerical().create("ivCut","IntVolume");
  var cv=m.result().numerical("ivCut");cv.selection().all();
  cv.set("expr",new String[]{"2*(1-ctVol)","2*ctMix"});
  double[][] vCut=cv.getReal();
  System.out.println("HOT_M3 "+java.util.Arrays.toString(vCut[0]));
  System.out.println("MIX_M3 "+java.util.Arrays.toString(vCut[1]));
  m.save("result.mph");''')
assert 'HOT_M3' in s and 'runAll' not in s
(new/'Build.java').write_bytes(s.encode())
print(hashlib.sha256(s.encode()).hexdigest())
