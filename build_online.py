"""Publish a new 6040-page index atomically while retaining verified unchanged PDF blocks."""
import concurrent.futures,hashlib,json,os,shutil,sys,time,urllib.request
from pathlib import Path
import pymupdf as fitz
from page_labels import page_label
source,out=Path(sys.argv[1]),Path(sys.argv[2])
expected=os.environ["SOURCE_SHA256"]
previous="5f8f64cf6c2afd20ebeb8d2fe9615479da1ee059b5428c9e25a9b12caae85695"
with source.open("rb") as f: checksum=hashlib.file_digest(f,"sha256").hexdigest()
assert checksum==expected and len(fitz.open(source))==6040
doc=fitz.open(source)
assert doc.is_pdf and not doc.needs_pass and "Elsevier" in doc[7].get_text()
assert os.environ["PART_ID"]=="0"
root="https://famous37.github.io/campbell-ua-reader/"
def fetch(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url,timeout=120) as r:return r.read()
        except Exception:
            if attempt==3:raise
            time.sleep(2**attempt)
def dump(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
readiness=[json.loads(fetch((root if p==0 else f"https://famous37.github.io/campbell-ua-data-{p}/")+"ready.json?edition="+previous)) for p in range(3)]
for p,r in enumerate(readiness):
    assert r["source_sha256"]==previous and r["part"]==p and len(r["chunks"])==84
old_rows={r["first"]:r for record in readiness for r in record["chunks"]}
assert len(old_rows)==252
out.mkdir(parents=True,exist_ok=True)
for folder in ("chunks","text","text6040"):(out/folder).mkdir(exist_ok=True)
(out/"robots.txt").write_text("User-agent: *\nDisallow: /\n")
def oldpage(new_idx):return new_idx if new_idx<7 else new_idx-1
def index(start,end,legacy=False):
    texts=[];links={}
    for i in range(start,end):
        if legacy and i==7:continue
        p=doc[i];texts.append(p.get_text(sort=True));items=[]
        for lk in p.get_links():
            if lk.get("kind") not in (fitz.LINK_GOTO,fitz.LINK_URI):continue
            r=lk["from"]*~p.transformation_matrix
            item={"rect":[r.x0,r.y0,r.x1,r.y1]}
            if lk["kind"]==fitz.LINK_GOTO and 0<=lk.get("page",-1)<len(doc):
                target=lk["page"]
                if legacy and target==7:continue
                item["dest"]=[oldpage(target) if legacy else target]
            elif lk["kind"]==fitz.LINK_URI and lk.get("uri","").startswith(("https://","http://")):item["url"]=lk["uri"]
            else:continue
            items.append(item)
        if items:links[str((oldpage(i) if legacy else i)+1)]=items
    return {"texts":texts,"links":links}
ranges=[];chunks=[];own=[]
for j,old_start in enumerate(range(0,6039,24)):
    old_end=min(old_start+24,6039);start=old_start+(old_start>0);end=old_end+1
    target=j%3;name=f"{old_start+1:05}";native_name=name+"-copyright" if j==0 else name
    row=old_rows[old_start+1];assert row["last"]==old_end
    prefix="" if target==0 else f"../campbell-ua-data-{target}/"
    item={"first":start+1,"last":end,"url":f"{prefix}chunks/{native_name}.pdf","text":f"text6040/{name}.json","pdfFirst":old_start+1,"pdfLast":old_end}
    chunks.append(item)
    dump(out/"text6040"/f"{name}.json",index(start,end))
    if target==0:
        ranges.append((j,start,end,name,native_name,row))
        dump(out/"text"/f"{name}.json",index(start,end,legacy=True))
    if (j+1)%24==0:print("Indexed",end,"pages",flush=True)
def retrieve(spec):
    j,start,end,name,native_name,row=spec
    data=fetch(root+f"chunks/{name}.pdf?edition="+previous)
    assert len(data)==row["bytes"] and data.startswith(b"%PDF-")
    path=out/"chunks"/f"{name}.pdf";path.write_bytes(data)
    return spec
# Preserve the existing byte-identical blocks, including the old first block for already-open readers.
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    for spec in pool.map(retrieve,ranges):
        j,start,end,name,native_name,row=spec
        path=out/"chunks"/f"{name}.pdf"
        if j==0:
            sub=fitz.open();sub.insert_pdf(doc,from_page=start,to_page=end-1,links=False,annots=True)
            path=out/"chunks"/f"{native_name}.pdf";sub.save(path,garbage=4,deflate=True,use_objstms=1);sub.close()
        with fitz.open(path) as check:
            assert len(check)==end-start
            for k in range(len(check)):
                assert check[k].rect==doc[start+k].rect
                assert check[k].get_text()==doc[start+k].get_text()
            for k in (0,len(check)-1):
                assert check[k].get_pixmap(matrix=fitz.Matrix(.35,.35)).samples==doc[start+k].get_pixmap(matrix=fitz.Matrix(.35,.35)).samples
        own.append({"first":start+1,"last":end,"bytes":path.stat().st_size})
        print("Verified main PDF block",start+1,end,flush=True)
assert len(own)==84 and len(chunks)==252
assert chunks[0]["first"]==1 and chunks[-1]["last"]==6040 and all(a["last"]+1==b["first"] for a,b in zip(chunks,chunks[1:]))
for f in ("index.html","style.css","reader.js","online.js"):shutil.copyfile(Path(__file__).parent/f,out/f)
labels=[page_label(p.get_label() or str(i+1)) for i,p in enumerate(doc)]
toc=[[level,title,page] for level,title,page in doc.get_toc() if 1<=page<=len(doc)]
assert len(labels)==6040 and any(page==8 and "Авторські права" in title for _,title,page in toc)
dump(out/"manifest.json",{"source_sha256":checksum,"pdf_source_sha256":previous,"pages":len(doc),"labels":labels,"toc":toc,"chunks":chunks,"image_optimization":None,"partitions":3})
total=sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
assert total<950_000_000, f"Main partition too large: {total}"
dump(out/"ready.json",{"source_sha256":checksum,"part":0,"chunks":own,"bytes":total})
print("Main release complete:",len(doc),"pages; sibling PDF blocks retained unchanged",total,flush=True)
