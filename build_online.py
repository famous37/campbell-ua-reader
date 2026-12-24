"""Publish verified PDF chunks and text/TOC metadata, without rasterizing pages."""
import hashlib, json, os, shutil, sys
from pathlib import Path
import pymupdf as fitz

source, out = Path(sys.argv[1]), Path(sys.argv[2])
expected = os.environ.get("SOURCE_SHA256")
with source.open("rb") as f:
    checksum = hashlib.file_digest(f, "sha256").hexdigest()
if expected and checksum != expected:
    raise RuntimeError(f"Source SHA256 mismatch: {checksum}")
doc = fitz.open(source)
assert doc.is_pdf and len(doc)>0 and not doc.needs_pass
print("Verified source:", len(doc), "pages,", source.stat().st_size, "bytes", flush=True)
out.mkdir(parents=True, exist_ok=True)
for f in ("index.html","style.css","reader.js","online.js"):
    shutil.copyfile(Path(__file__).parent/f,out/f)
(out/"chunks").mkdir(exist_ok=True)
(out/"text").mkdir(exist_ok=True)
(out/"robots.txt").write_text("User-agent: *\nDisallow: /\n")
def dump(path, obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
labels=[]; links={}; toc=[]
for level,title,page in doc.get_toc():
    if 1<=page<=len(doc):toc.append([level,title,page])
block=24
for start in range(0,len(doc),block):
    texts=[]; blocklinks={}
    for i in range(start,min(start+block,len(doc))):
        p=doc[i]; labels.append(p.get_label() or str(i+1))
        texts.append(p.get_text(sort=True))
        items=[]
        for lk in p.get_links():
            if lk.get("kind") not in (fitz.LINK_GOTO,fitz.LINK_URI): continue
            r=lk["from"] * ~p.transformation_matrix
            item={"rect":[r.x0,r.y0,r.x1,r.y1]}
            if lk["kind"]==fitz.LINK_GOTO and 0<=lk.get("page",-1)<len(doc): item["dest"]=[lk["page"]]
            elif lk["kind"]==fitz.LINK_URI and lk.get("uri","").startswith(("https://","http://")):item["url"]=lk["uri"]
            else:continue
            items.append(item)
        if items:blocklinks[str(i+1)]=items
    dump(out/"text"/f"{start+1:05}.json",{"texts":texts,"links":blocklinks})
    if start%240==0:print("Indexed pages",start+1,flush=True)
# Lossless first; if over the GitHub Pages budget, reduce only raster image resources.
# Vector paths, text, geometry, fonts are retained in every case.
budget=int(os.environ.get("PAGE_BUDGET","980000000"))
modes=[None,(240,200,88),(200,160,82),(175,144,80),(150,120,76)]
for mode in modes:
    chunks=[]
    for p in (out/"chunks").glob("*.pdf"):p.unlink()
    for start in range(0,len(doc),block):
        end=min(start+block,len(doc))
        part=fitz.open()
        part.insert_pdf(doc,from_page=start,to_page=end-1,links=False,annots=True)
        if mode:
            dpi_threshold,dpi_target,quality=mode
            part.rewrite_images(dpi_threshold=dpi_threshold,dpi_target=dpi_target,quality=quality,lossy=True,lossless=True,bitonal=False,color=True,gray=True,set_to_gray=False)
        path=out/"chunks"/f"{start+1:05}.pdf"
        part.save(path,garbage=4,deflate=True,use_objstms=1)
        part.close()
        with fitz.open(path) as check:
            assert len(check)==end-start
            for k in (0,len(check)-1):
                assert check[k].rect==doc[start+k].rect
                assert check[k].get_text()==doc[start+k].get_text()
        chunks.append({"first":start+1,"last":end,"url":str(path.relative_to(out)),"text":f"text/{start+1:05}.json","bytes":path.stat().st_size})
        if start%240==0:print("Chunks",mode,start+1,flush=True)
    total=sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print("Build bytes",total,"mode",mode,flush=True)
    if total<budget:break
else:raise RuntimeError("All native PDF chunks exceed Pages budget; no incomplete edition published.")
assert chunks[0]["first"]==1 and chunks[-1]["last"]==len(doc)
assert all(a["last"]+1==b["first"] for a,b in zip(chunks,chunks[1:]))
dump(out/"manifest.json",{"source_sha256":checksum,"pages":len(doc),"labels":labels,"toc":toc,"chunks":chunks,"image_optimization":mode})
print("Complete:",len(doc),"pages",len(chunks),"chunks, TOC entries:",len(toc),"bytes:",total,"image mode:",mode,flush=True)
