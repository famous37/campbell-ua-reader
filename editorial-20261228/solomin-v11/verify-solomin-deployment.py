#!/usr/bin/env python3
"""Fail-closed verification of Solomin-only Pages release; never writes into dist."""
import argparse, concurrent.futures, hashlib, json, os, pathlib, sys, time, urllib.parse, urllib.request
OLD='9dad932a84a4c06092166eb739014b74d97830e9c1166ae582561fcc166553bb'
NEW='29271e1408ecfc3bd3c7202864de649190953ce884a6bc7afb3ba12d26a59e16'
SITE='https://famous37.github.io/campbell-ua-reader/'
PRIOR_FULL_COUNT=17363
PRIOR_FULL_SHA='e470d4eaa7caeb1ebf5d3b9f77f982a63f775e50f130ea0ce9510797e967d22c'
PRIOR_OTHER_COUNT=16771
PRIOR_OTHER_SHA='cdf5dbe608abab0c447e6dfbad9d665b2c4f5870e794dc0ce5b7404b2e900f06'
PRIOR_BOOK_COUNT=592
PRIOR_BOOK_SHA='a4fff00bd33cb483eac2872c0d40fad9e60e6a674552fb3fbd403537eef2a6fd'
def inventory_sha(z):return hashlib.sha256(json.dumps(z,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def load(p):return json.loads(p.read_bytes())
def dump(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')))
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
 return {'bytes':p.stat().st_size,'sha256':h.hexdigest()}
def inside(base,rel):
 p=base/rel
 assert p.resolve().is_relative_to(base.resolve()) and not p.is_symlink() and p.is_file(),rel
 return p
def inventory(dist,include='other'):
 output={}
 for root,dirs,files in os.walk(dist,followlinks=False):
  root=pathlib.Path(root)
  for d in dirs:assert not (root/d).is_symlink(),str(root/d)
  for name in files:
   p=root/name;rel=p.relative_to(dist).as_posix()
   assert not p.is_symlink() and p.is_file(),rel
   if include=='all' or (include=='other' and not rel.startswith('solomin/')) or (include=='book' and rel.startswith('solomin/')):output[rel]=digest(p)
 assert output and (include=='book' or 'ao/manifest.json' in output), 'missing excluded Campbell baseline'
 return output
def baseline_samples(dist,inventory):
 # Every sibling native manifest, plus each sibling entry+chunk config+asset index if present.
 paths={r for r in inventory if r.endswith('/ao/manifest.json') or r=='ao/manifest.json'}
 assert {'ao/manifest.json','esin/ao/manifest.json','manual/ao/manifest.json'}<=paths,paths
 for m in list(paths):
  book=m[:-len('ao/manifest.json')]
  paths.update(r for r in [book+'index.html',book+'ao/index.html',book+'ao/chunks.json',book+'assets-index.json',book+'ready.json'] if r in inventory)
 paths.update(r for r in ['esin/ao/reader-v16/mini/1.webp','esin/ao/chunk-engine.js','manual/ao/reader-v16/mini/1.webp','manual/ao/chunk-engine.js'] if r in inventory)
 return {r:inventory[r] for r in sorted(paths)}
def check_local(dist,expected):
 for rel,wanted in expected.items():assert digest(inside(dist,rel))==wanted,rel
def check_live(expected,attempts=5):
 # Cache bust every verification batch. Reject redirects away from designated HTTPS Pages origin.
 nonce=str(time.time_ns())
 def one(item):
  rel,wanted=item;url=SITE+urllib.parse.quote(rel,safe='/')+'?solomin_verify='+nonce
  error=None
  for n in range(attempts):
   try:
    request=urllib.request.Request(url,headers={'User-Agent':'Solomin-release-verifier/1','Cache-Control':'no-cache','Accept-Encoding':'identity'})
    with urllib.request.urlopen(request,timeout=45) as r:
     assert r.geturl().startswith(SITE),r.geturl()
     h=hashlib.sha256();size=0
     for part in iter(lambda:r.read(1024*1024),b''):h.update(part);size+=len(part)
    if {'bytes':size,'sha256':h.hexdigest()}==wanted:return rel,None
    error=f'Digest or size mismatch {size}/{h.hexdigest()}'
   except Exception as e:error=type(e).__name__+' '+str(e)
   time.sleep(min(25,2*(n+1)))
  return rel,error
 with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:bad={p:e for p,e in ex.map(one,expected.items()) if e}
 assert not bad,json.dumps(bad,ensure_ascii=False)
 print('PASS live exact',len(expected),'resources',flush=True)
def main():
 a=argparse.ArgumentParser();a.add_argument('stage',choices=['pre','post-build','post-live']);a.add_argument('--dist',type=pathlib.Path,default=pathlib.Path('dist'));a.add_argument('--audit',type=pathlib.Path,default=pathlib.Path('audit'));a.add_argument('--baseline',type=pathlib.Path);n=a.parse_args()
 dist=n.dist.resolve();audit=n.audit.resolve()
 if n.stage=='pre':
  assert n.baseline,'required pinned previous live hashes'
  prior=load(n.baseline);pins={x['path']:{k:x[k]for k in ('bytes','sha256')}for x in prior}
  check_local(dist,pins)
  old=load(dist/'solomin/ao/manifest.json');assert old['source_sha256']==OLD and len(old['pages'])==371
  full=inventory(dist,include='all');I={k:v for k,v in full.items() if not k.startswith('solomin/')};book_before={k:v for k,v in full.items() if k.startswith('solomin/')}
  assert len(full)==PRIOR_FULL_COUNT and inventory_sha(full)==PRIOR_FULL_SHA,'previous deployed total exact inventory mismatch'
  assert len(I)==PRIOR_OTHER_COUNT and inventory_sha(I)==PRIOR_OTHER_SHA,'previous sibling exact inventory mismatch'
  assert len(book_before)==PRIOR_BOOK_COUNT and inventory_sha(book_before)==PRIOR_BOOK_SHA,'previous Solomin exact inventory mismatch'
  samples=baseline_samples(dist,I)
  dump(audit/'previous-scope-proof-match.json',{'all_files':len(full),'all_sha256':inventory_sha(full),'non_solomin_files':len(I),'non_solomin_sha256':inventory_sha(I),'solomin_files':len(book_before),'solomin_sha256':inventory_sha(book_before),'source_scope_proof_artifact':18030923386})
  dump(audit/'non-solomin-inventory-before.json',I);dump(audit/'sibling-live-baseline.json',samples)
  old_solomin=sum(p.stat().st_size for p in (dist/'solomin').rglob('*') if p.is_file())
  dump(audit/'size-before.json',{'non_solomin':sum(x['bytes'] for x in I.values()),'solomin':old_solomin})
  check_live({**samples,**pins})
  print('PASS pre: all pinned live baseline,',len(I),'non-Solomin files snapshotted',flush=True)
 elif n.stage=='post-build':
  I=load(audit/'non-solomin-inventory-before.json');now=inventory(dist)
  changed=[r for r in sorted(set(I)|set(now)) if I.get(r)!=now.get(r)]
  assert not changed,changed
  book=dist/'solomin';index=load(book/'assets-index.json');m=load(book/'ao/manifest.json');c=load(book/'ao/chunks.json');ready=load(book/'ready.json')
  assert index['source_sha256']==m['source_sha256']==ready['source_sha256']==NEW and ready['pages']==index['pages']==len(m['pages'])==c['pages']==374
  assert ready['bookmarks']==index['bookmarks']==len(m['toc'])==203 and ready['links']==index['links']==sum(p['links'] for p in m['pages'])==4404 and index['internal_links']==4402
  assert len(c['chunks'])==len(ready['chunks'])==16 and [k for x in c['chunks'] for k in range(x['first'],x['last']+1)]==list(range(1,375))
  assert all(all(x[k]==z[k] for k in ('first','last','bytes')) for x,z in zip(c['chunks'],ready['chunks']))
  rev=NEW[:12]
  assert all(urllib.parse.parse_qs(urllib.parse.urlsplit(x['url']).query).get('rev')==[rev]for x in c['chunks'])
  assert all(urllib.parse.parse_qs(urllib.parse.urlsplit(x['src']).query).get('rev')==[rev]for x in m['searchChunks'])
  expected={}
  for x in index['files']:
   rel='solomin/'+x['path'];assert rel not in expected
   expected[rel]={k:x[k]for k in ('bytes','sha256')}
  expected['solomin/assets-index.json']=digest(book/'assets-index.json')
  check_local(dist,expected)
  # Also preserve and verify Solomin ancillary paths not covered by the runtime index.
  for p in book.rglob('*'):
   if p.is_file():
    rel=p.relative_to(dist).as_posix()
    if rel not in expected:expected[rel]=digest(p)
  dump(audit/'solomin-live-expected.json',expected)
  dump(audit/'non-solomin-inventory-after.json',now)
  size_before=load(audit/'size-before.json')
  size_after={'non_solomin':sum(x['bytes'] for x in now.values()),'solomin':sum(x['bytes'] for x in expected.values())}
  assert size_before['non_solomin']==size_after['non_solomin']
  actual_solomin=sum(p.stat().st_size for p in book.rglob('*') if p.is_file())
  assert actual_solomin==size_after['solomin']
  # Relative guard: no growth outside the explicitly verified Solomin tree.
  dump(audit/'size-after.json',size_after)
  print('Site byte delta confined to Solomin:',size_after['solomin']-size_before['solomin'],flush=True)
  print('PASS post-build: all',len(now),'non-Solomin files pixel-byte unchanged; exact Solomin files',len(expected),flush=True)
 else:
  samples=load(audit/'sibling-live-baseline.json');expected=load(audit/'solomin-live-expected.json')
  assert 'ao/manifest.json' in samples and len(expected)>=598 and all(k.startswith('solomin/') for k in expected)
  assert not set(samples)&set(expected)
  check_live({**samples,**expected},attempts=8)
  print('PASS published all Solomin files and',len(samples),'unchanged sibling resources, including excluded Campbell',flush=True)
if __name__=='__main__':main()
