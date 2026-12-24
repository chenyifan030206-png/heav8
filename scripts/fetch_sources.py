"""Download open source files and verify exact bytes against the frozen manifest."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.error import HTTPError,URLError
from urllib.request import Request,urlopen

def get(url):
    request=Request(url,headers={"User-Agent":"Mozilla/5.0 HEAv8 academic provenance"})
    with urlopen(request,timeout=90) as response:
        return response.read()

def verify_or_download(url,path,expected):
    data=path.read_bytes() if path.is_file() else get(url)
    actual=hashlib.sha256(data).hexdigest()
    if actual!=expected:
        raise ValueError(f"SHA mismatch for {path.name}: {actual}, expected {expected}")
    if not path.is_file():
        with path.open("xb") as file:
            file.write(data)
    return actual

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--weights",action="store_true",
                        help="Download the official checkpoints for the noncommercial research run.")
    args=parser.parse_args()
    raw=Path("data/raw")
    manifests=Path("data/manifests")
    raw.mkdir(exist_ok=True)
    if args.weights:
        (raw/"weights").mkdir(exist_ok=True)
        data=json.loads((manifests/"checkpoints.json").read_text(encoding="utf-8-sig"))
        for item in data:
            if item["status"]!="DOWNLOADED":
                continue
            root=f"https://huggingface.co/Prior-Labs/{item['repo']}/resolve/{item['rev']}"
            verify_or_download(root+"/"+item["license"],
                               raw/"weights"/(item["tag"]+"-license.txt"),item["license_sha256"])
            print(item["name"],verify_or_download(root+"/"+item["name"],
                raw/"weights"/item["name"],item["sha256"]))
    else:
        files=json.loads((manifests/"source-downloads.json").read_text(encoding="utf-8-sig"))
        for item in files:
            if item["sha256"]:
                try:
                    print(item["file"],verify_or_download(item["url"],raw/item["file"],item["sha256"]))
                except (HTTPError,URLError,ValueError) as error:
                    print(f"{item['file']}: {error}")
                    raise
if __name__=="__main__":
    main()
