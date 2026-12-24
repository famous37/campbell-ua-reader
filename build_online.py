"""Build one of three lossless PDF partitions, with verified text and geometry."""
import hashlib,json,os,shutil,sys
from pathlib import Path
import pymupdf as fitz
source,out=Path(sys.argv[1]),Path(sys.argv[2])
expected=os.environ["SOURCE_SHA256"]
with source.open("rb") as f: checksum=hashlib.file_digest(f,"sha256").hexdigest()
assert checksum==expected
doc=fitz.open(source)
assert doc.is_pdf and len(doc)==6039 and not doc.needs_pass
part_id=int(os.environ["PART_ID"])
assert 0<=part_id<3
print("Verified source:",len(doc),"pages,",source.stat().st_size,"bytes; partition",part_id,flush=True)
out.mkdir(parents=True,exist_ok=True)
(out/"chunks").mkdir(exist_ok=True);(out/"text").mkdir(exist_ok=True)
(out/"robots.txt").write_text("User-agent: *\nDisallow: /\n")
def dump(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
block=24
chunks=[];own=[]
for j,start in enumerate(range(0,len(doc),block)):
    end=min(start+block,len(doc))
    target=j%3
    root="" if target==0 else f"../campbell-ua-data-{target}/"
    name=f"{start+1:05}"
    item={"first":start+1,"last":end,"url":f"{root}chunks/{name}.pdf","text":f"{root}text/{name}.json"}
    chunks.append(item)
    if target!=part_id:continue
    texts=[];links={}
    for i in range(start,end):
        p=doc[i];texts.append(p.get_text(sort=True));items=[]
        for lk in p.get_links():
            if lk.get("kind") not in (fitz.LINK_GOTO,fitz.LINK_URI):continue
            r=lk["from"]*~p.transformation_matrix
            item_link={"rect":[r.x0,r.y0,r.x1,r.y1]}
            if lk["kind"]==fitz.LINK_GOTO and 0<=lk.get("page",-1)<len(doc):item_link["dest"]=[lk["page"]]
            elif lk["kind"]==fitz.LINK_URI and lk.get("uri","").startswith(("https://","http://")):item_link["url"]=lk["uri"]
            else:continue
            items.append(item_link)
        if items:links[str(i+1)]=items
    dump(out/"text"/f"{name}.json",{"texts":texts,"links":links})
    sub=fitz.open();sub.insert_pdf(doc,from_page=start,to_page=end-1,links=False,annots=True)
    path=out/"chunks"/f"{name}.pdf"
    sub.save(path,garbage=4,deflate=True,use_objstms=1);sub.close()
    with fitz.open(path) as check:
        assert len(check)==end-start
        for k in range(len(check)):
            assert check[k].rect==doc[start+k].rect
            assert check[k].get_text()==doc[start+k].get_text()
        # Compare actual rendered pixels at both ends of every block.
        for k in (0,len(check)-1):
            assert check[k].get_pixmap(matrix=fitz.Matrix(.35,.35)).samples==doc[start+k].get_pixmap(matrix=fitz.Matrix(.35,.35)).samples
    own.append({"first":start+1,"last":end,"bytes":path.stat().st_size})
    print("Verified pages",start+1,"-",end,flush=True)
assert len(own)==84
if part_id==0:
    for f in ("index.html","style.css","reader.js","online.js"):shutil.copyfile(Path(__file__).parent/f,out/f)
    labels=[p.get_label() or str(i+1) for i,p in enumerate(doc)]
    toc=[[level,title,page] for level,title,page in doc.get_toc() if 1<=page<=len(doc)]
    dump(out/"manifest.json",{"source_sha256":checksum,"pages":len(doc),"labels":labels,"toc":toc,"chunks":chunks,"image_optimization":None,"partitions":3})
else:
    (out/"index.html").write_text('<!doctype html><html lang="uk"><meta charset="utf-8"><title>Кемпбелл · PDF блоки</title><a href="../campbell-ua-reader/">Читалка Кемпбелла</a></html>')
total=sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
assert total<980_000_000, f"Partition too large: {total}"
dump(out/"ready.json",{"source_sha256":checksum,"part":part_id,"chunks":own,"bytes":total})
print("Partition complete:",part_id,"blocks",len(own),"bytes",total,flush=True)
