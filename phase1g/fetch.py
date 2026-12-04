"""Fetch only the source tables needed for the registered phase."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib,json
import requests
D=Path(__file__).resolve().parent/"local"
def fetch(item):
    name,url,md5=item
    response=requests.get(url,timeout=35)
    response.raise_for_status()
    b=response.content
    if md5 and hashlib.md5(b).hexdigest()!=md5:
        raise ValueError(name+" publisher checksum")
    (D/name).write_bytes(b)
    print(name,len(b),hashlib.sha256(b).hexdigest(),flush=True)
def main():
    D.mkdir(exist_ok=True)
    for rid in (6587905,10008435):
        url=f"https://zenodo.org/api/records/{rid}"
        r=requests.get(url,timeout=20);r.raise_for_status()
        j=r.json();(D/f"{rid}.json").write_bytes(r.content)
        files=[]
        for f in j["files"]:
            print(rid,f["key"],f["size"],flush=True)
            if f["key"].lower().endswith((".xlsx",".xls",".csv")) and f["size"]<30_000_000:
                files.append((str(rid)+"_"+f["key"], f["links"]["self"],f["checksum"].removeprefix("md5:")))
        with ThreadPoolExecutor(max_workers=5) as ex:
            list(ex.map(fetch,files))
if __name__=="__main__":main()
