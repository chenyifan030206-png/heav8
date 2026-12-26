from pathlib import Path
p=Path('reopen.py')
s=p.read_text().replace("s=s.replace('  m.save", """s=s.replace('"Z/1[mm]"}','"Z/1[mm]","aL","bL","cL","pL","kL"}').replace('"spf.U"','"speedL"')
s=s.replace('  m.save""").replace('"2*ctMix"','"2*ctMix","2*if(T<=1675[K],speedL^2,0)","2*speedL^2","2*if(flM<1e-5,speedL^2,0)"').replace('  m.save("result.mph");\'\'\'','  for(int i=2;i<5;i++)System.out.println("VELINT"+i+" "+java.util.Arrays.toString(vCut[i]));\n  m.save("result.mph");\'\'\'')
p.write_text(s)

