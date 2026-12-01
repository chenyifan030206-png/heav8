"""Archive log directories and verify payloads without modifying the live files."""
import hashlib
import json
from pathlib import Path
import zipfile

def main():
    root=Path("reports/phase1")
    packaged=root/"artifacts"
    packaged.mkdir(exist_ok=True)
    records={}
    for run in sorted(root.glob("run-*")):
        if not run.is_dir():
            continue
        out=packaged/(run.name+".zip")
        if out.exists():
            raise ValueError(f"Already frozen: {out}")
        with zipfile.ZipFile(out,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=7) as z:
            for file in sorted(run.iterdir()):
                if file.is_file():
                    z.write(file,arcname=file.name)
        with zipfile.ZipFile(out) as z:
            assert z.testzip() is None
        h=hashlib.file_digest(out.open("rb"),"sha256").hexdigest()
        records[out.name]={"bytes":out.stat().st_size,"sha256":h}
    (packaged/"manifest.json").write_text(json.dumps(records,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()
