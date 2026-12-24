"""Apply verified PDF object edits to the existing published Solomin reader.
No access to the private PDF is necessary."""
import sys,json,hashlib,base64,collections
from pathlib import Path
import pymupdf as fitz

root=Path(sys.argv[1])/'solomin'; spec=json.loads(Path(sys.argv[2]).read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
def dump(p,o):p.write_text(json.dumps(o,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
index=json.loads((root/'assets-index.json').read_text());assert index['source_sha256']==spec['source_before'];assert index['pages']==spec['pages']==371
old={x['path']:x for x in index['files']}
assert all(sha((root/k).read_bytes())==v['sha256'] for k,v in old.items())
chunks=json.loads((root/'ao/chunks.json').read_text());manifest=json.loads((root/'ao/manifest.json').read_text());assert manifest['source_sha256']==spec['source_before']
by=collections.defaultdict(list)
for op in spec['changes']:by[(op['page']-1)//24*24+1].append(op)
checked=0
for c in chunks['chunks']:
 first,last=c['first'],c['last'];path=root/'chunks'/f'{first:05}.pdf'
 with fitz.open(path) as doc:
  assert len(doc)==last-first+1
  for item in by[first]:
   p=doc[item['page']-first]
   if item['kind']=='contents':x=p.get_contents()[item['index']]
   else:
    xx=[a[0] for a in p.get_xobjects() if a[1]=='fullpage'];assert len(xx)==1;x=xx[0]
   v=doc.xref_stream(x);assert sha(v)==item['old'],(item['page'],item['kind'],'source mismatch')
   for a,b,z in reversed(item['ops']):v=v[:a]+base64.b64decode(z)+v[b:]
   assert sha(v)==item['new'];doc.update_stream(x,v)
  if by[first]:
   tmp=path.with_suffix('.tmp.pdf');doc.save(tmp,garbage=0,deflate=True,use_objstms=1)
  else:tmp=path
 with fitz.open(tmp) as check:
  texts=[]
  for i,p in enumerate(check,first):
   proof=spec['proof'][i-1]
   assert sha(p.get_text().encode())==proof['text'],(i,'text')
   assert sha(p.get_pixmap(matrix=fitz.Matrix(.85,.85)).samples)==proof['pixels'],(i,'pixels')
   texts.append(p.get_text(sort=True));checked+=1
 if tmp!=path:tmp.replace(path)
 c['bytes']=path.stat().st_size
 dump(root/'text'/f'{first:05}.json',{'texts':texts})
 print('Verified',first,last,flush=True)
assert checked==371
manifest['source_sha256']=spec['source_after']
dump(root/'ao/manifest.json',manifest);dump(root/'ao/chunks.json',chunks)
# Cache-bust PDF chunk URLs on new reader load, retaining original route, local storage and UI.
for c in chunks['chunks']:c['url']=c['url'].split('?')[0]+'?v=solomin-20261225'
dump(root/'ao/chunks.json',chunks)
# Ensure an already-opened route receives fresh metadata with the new script revision.
for rel,old,new in (
 ('ao/index.html','solomin-722-20261224','solomin-722-20261225'),
 ('ao/chunk-engine.js',"new URL('chunks.json',root)","new URL('chunks.json?v=solomin-20261225',root)"),
 ('ao/reader-native.js',"json('manifest.json')","json('manifest.json?v=solomin-20261225')")):
 p=root/rel;t=p.read_text();assert old in t,rel;p.write_text(t.replace(old,new))
files=[dict(path=str(p.relative_to(root)),bytes=p.stat().st_size,sha256=sha(p.read_bytes())) for p in sorted(root.rglob('*')) if p.is_file() and p.name!='assets-index.json']
index['source_sha256']=spec['source_after'];index['files']=files;dump(root/'assets-index.json',index)
print('SOL0MIN PASS all',checked,'pages',len(spec['changes']),'patched streams',flush=True)
