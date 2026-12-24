from run import submit
from pathlib import Path
from build import digest
import sys,asyncio,re
j,sha=sys.argv[1:]
assert re.fullmatch('R02_A01_info[0-9]*',j)
p=Path('jobs')/j/'Build.java'
code=p.read_bytes()
assert digest(code)==sha and not Path('qa',j+'.jsonl').exists()
asyncio.run(submit(Path.cwd(),j,code))
