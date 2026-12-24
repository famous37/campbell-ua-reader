"""Preserve the separate Manual reader in future full Campbell site rebuilds."""
from pathlib import Path
import concurrent.futures,hashlib,json,time,urllib.parse,urllib.request

BASE="https://famous37.github.io/campbell-ua-reader/manual/"
SOURCE="bfaea66d7a53976f2baab4bed1858c08a4d5c50db6209af377a4d94018a478d9"
def fetch(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url,timeout=90) as response:return response.read()
        except Exception:
            if attempt==2:raise
            time.sleep(attempt+1)
def preserve_manual_release(dist):
    root=Path(dist)/"manual"
    if root.exists():
        assert (root/"assets-index.json").is_file()
        return
    index=fetch(BASE+"assets-index.json?edition="+SOURCE)
    manifest=json.loads(index)
    assert manifest["source_sha256"]==SOURCE and len(manifest["files"])>30
    root.mkdir(parents=True,exist_ok=False)
    def copy_file(item):
        name=item["path"]; rel=Path(name)
        assert not rel.is_absolute() and ".." not in rel.parts and rel.parts
        b=fetch(BASE+urllib.parse.quote(name,safe="/"))
        assert len(b)==item["bytes"] and hashlib.sha256(b).hexdigest()==item["sha256"],name
        target=root/rel;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(copy_file,manifest["files"]))
    (root/"assets-index.json").write_bytes(index)
    print("Preserved exact Manual reader assets:",len(manifest["files"]),flush=True)
