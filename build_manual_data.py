"""Create verified native PDF blocks for Manual of Internal Fixation, 3rd edition."""
import hashlib,json,os,sys
from pathlib import Path
import pymupdf as fitz
from build_manual_ao import page_label
source,out=Path(sys.argv[1]),Path(sys.argv[2])
expected="bfaea66d7a53976f2baab4bed1858c08a4d5c50db6209af377a4d94018a478d9"
with source.open("rb") as f: checksum=hashlib.file_digest(f,"sha256").hexdigest()
assert checksum==expected
doc=fitz.open(source);assert doc.is_pdf and len(doc)==707 and not doc.is_repaired and not doc.needs_pass
assert len(doc.get_toc())==505 and sum(len(p.get_links()) for p in doc)==1913
out.mkdir(parents=True,exist_ok=True)
for folder in ("chunks","text"):(out/folder).mkdir(exist_ok=True)
(out/"robots.txt").write_text("User-agent: *\nDisallow: /\n")
def dump(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
chunks=[];own=[]
for start in range(0,len(doc),24):
    end=min(start+24,len(doc));name=f"{start+1:05}"
    chunks.append({"first":start+1,"last":end,"url":f"chunks/{name}.pdf","text":f"text/{name}.json"})
    texts=[doc[i].get_text(sort=True) for i in range(start,end)]
    dump(out/"text"/f"{name}.json",{"texts":texts})
    sub=fitz.open();sub.insert_pdf(doc,from_page=start,to_page=end-1,links=False,annots=True)
    path=out/"chunks"/f"{name}.pdf";sub.save(path,garbage=4,deflate=True,use_objstms=1);sub.close()
    with fitz.open(path) as check:
        assert len(check)==end-start
        for k in range(len(check)):
            assert check[k].rect==doc[start+k].rect
            assert check[k].get_text()==doc[start+k].get_text()
        samples=set((0,len(check)-1))
        if start==0:samples.add(3)
        for k in samples:
            assert check[k].get_pixmap(matrix=fitz.Matrix(.45,.45)).samples==doc[start+k].get_pixmap(matrix=fitz.Matrix(.45,.45)).samples
    own.append({"first":start+1,"last":end,"bytes":path.stat().st_size})
    print("Verified native pages",start+1,end,flush=True)
assert len(chunks)==30 and all(a["last"]+1==b["first"] for a,b in zip(chunks,chunks[1:]))
labels=[page_label(p.get_label() or str(i+1)) for i,p in enumerate(doc)]
toc=[[level,title,page] for level,title,page in doc.get_toc() if 1<=page<=len(doc)]
assert len(toc)==505 and labels[3]=="Копірайт"
dump(out/"manifest.json",{"source_sha256":checksum,"pages":len(doc),"labels":labels,"toc":toc,"chunks":chunks})
dump(out/"ready.json",{"source_sha256":checksum,"pages":len(doc),"chunks":own,"bookmarks":len(toc),"links":1913})
print("All 707 pages verified, 30 blocks, 505 bookmarks, 1913 source links.",flush=True)
