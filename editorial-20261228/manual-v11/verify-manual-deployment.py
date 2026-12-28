#!/usr/bin/env python3
"""Fail-closed verification of Manual-only Pages release; never writes into dist."""
import argparse, concurrent.futures, hashlib, json, os, pathlib, sys, time, urllib.parse, urllib.request
OLD='bfaea66d7a53976f2baab4bed1858c08a4d5c50db6209af377a4d94018a478d9'
NEW='6834325f13cdb1b95a1205291b7cc076bd9b5296b41a77cee88bd3e4cbf07a56'
SITE='https://famous37.github.io/campbell-ua-reader/'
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
def inventory(dist):
 output={}
 for root,dirs,files in os.walk(dist,followlinks=False):
  root=pathlib.Path(root)
  for d in dirs:assert not (root/d).is_symlink(),str(root/d)
  for name in files:
   p=root/name;rel=p.relative_to(dist).as_posix()
   assert not p.is_symlink() and p.is_file(),rel
   if not rel.startswith('manual/'):output[rel]=digest(p)
 assert output and 'ao/manifest.json' in output, 'missing excluded Campbell baseline'
 return output
def baseline_samples(dist,inventory):
 # Every sibling native manifest, plus each sibling entry+chunk config+asset index if present.
 paths={r for r in inventory if r.endswith('/ao/manifest.json') or r=='ao/manifest.json'}
 assert {'ao/manifest.json','esin/ao/manifest.json','solomin/ao/manifest.json'}<=paths,paths
 for m in list(paths):
  book=m[:-len('ao/manifest.json')]
  paths.update(r for r in [book+'index.html',book+'ao/index.html',book+'ao/chunks.json',book+'assets-index.json',book+'ready.json'] if r in inventory)
 paths.update(r for r in ['esin/ao/reader-v16/mini/1.webp','esin/ao/chunk-engine.js'] if r in inventory)
 return {r:inventory[r] for r in sorted(paths)}
def check_local(dist,expected):
 for rel,wanted in expected.items():assert digest(inside(dist,rel))==wanted,rel
def check_live(expected,attempts=5):
 # Cache bust every verification batch. Reject redirects away from designated HTTPS Pages origin.
 nonce=str(time.time_ns())
 def one(item):
  rel,wanted=item;url=SITE+urllib.parse.quote(rel,safe='/')+'?manual_verify='+nonce
  error=None
  for n in range(attempts):
   try:
    request=urllib.request.Request(url,headers={'User-Agent':'Manual-release-verifier/1','Cache-Control':'no-cache','Accept-Encoding':'identity'})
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
  old=load(dist/'manual/ao/manifest.json');assert old['source_sha256']==OLD and len(old['pages'])==707
  I=inventory(dist);samples=baseline_samples(dist,I)
  dump(audit/'non-manual-inventory-before.json',I);dump(audit/'sibling-live-baseline.json',samples)
  old_manual=sum(p.stat().st_size for p in (dist/'manual').rglob('*') if p.is_file())
  dump(audit/'size-before.json',{'non_manual':sum(x['bytes'] for x in I.values()),'manual':old_manual})
  check_live({**samples,**pins})
  print('PASS pre: all pinned live baseline,',len(I),'non-Manual files snapshotted',flush=True)
 elif n.stage=='post-build':
  I=load(audit/'non-manual-inventory-before.json');now=inventory(dist)
  changed=[r for r in sorted(set(I)|set(now)) if I.get(r)!=now.get(r)]
  assert not changed,changed
  book=dist/'manual';index=load(book/'assets-index.json');m=load(book/'ao/manifest.json');c=load(book/'ao/chunks.json');ready=load(book/'ready.json')
  assert index['source_sha256']==m['source_sha256']==ready['source_sha256']==NEW and ready['pages']==len(m['pages'])==c['pages']==707
  assert ready['bookmarks']==len(m['toc'])==505 and ready['links']==sum(p['links'] for p in m['pages'])==1913
  assert len(c['chunks'])==len(ready['chunks'])==30 and [k for x in c['chunks'] for k in range(x['first'],x['last']+1)]==list(range(1,708))
  assert all(all(x[k]==z[k] for k in ('first','last','bytes')) for x,z in zip(c['chunks'],ready['chunks']))
  rev=NEW[:12]
  assert all(urllib.parse.parse_qs(urllib.parse.urlsplit(x['url']).query).get('rev')==[rev]for x in c['chunks'])
  assert all(urllib.parse.parse_qs(urllib.parse.urlsplit(x['src']).query).get('rev')==[rev]for x in m['searchChunks'])
  expected={}
  for x in index['files']:
   rel='manual/'+x['path'];assert rel not in expected
   expected[rel]={k:x[k]for k in ('bytes','sha256')}
  expected['manual/assets-index.json']=digest(book/'assets-index.json')
  check_local(dist,expected)
  # Also preserve and verify Manual ancillary paths not covered by the runtime index.
  for p in book.rglob('*'):
   if p.is_file():
    rel=p.relative_to(dist).as_posix()
    if rel not in expected:expected[rel]=digest(p)
  dump(audit/'manual-live-expected.json',expected)
  dump(audit/'non-manual-inventory-after.json',now)
  size_before=load(audit/'size-before.json')
  size_after={'non_manual':sum(x['bytes'] for x in now.values()),'manual':sum(x['bytes'] for x in expected.values())}
  assert size_before['non_manual']==size_after['non_manual']
  actual_manual=sum(p.stat().st_size for p in book.rglob('*') if p.is_file())
  assert actual_manual==size_after['manual']
  # Relative guard: no growth outside the explicitly verified Manual tree.
  dump(audit/'size-after.json',size_after)
  print('Site byte delta confined to Manual:',size_after['manual']-size_before['manual'],flush=True)
  print('PASS post-build: all',len(now),'non-Manual files pixel-byte unchanged; exact Manual files',len(expected),flush=True)
 else:
  samples=load(audit/'sibling-live-baseline.json');expected=load(audit/'manual-live-expected.json')
  assert 'ao/manifest.json' in samples and len(expected)>=1289 and all(k.startswith('manual/') for k in expected)
  assert not set(samples)&set(expected)
  check_live({**samples,**expected},attempts=8)
  print('PASS published all Manual files and',len(samples),'unchanged sibling resources, including excluded Campbell',flush=True)
if __name__=='__main__':main()
