"""Read only the online, pre-existing book assets. Never uses a master PDF."""
from pathlib import Path
import requests, hashlib, json, os, threading, concurrent.futures, time
repo=os.environ['GITHUB_REPOSITORY'].split('/')[1]
edition={'campbell-ua-reader':0,'campbell-ua-data-1':1,'campbell-ua-data-2':2}[repo]
url='https://famous37.github.io/'+repo+'/'
out=Path('dist')
out.mkdir(exist_ok=True)
state=threading.local()
cooldown=0
def read(path,row=None,source=url):
    if not hasattr(state,'http'):state.http=requests.Session()
    global cooldown
    for n in range(8):
        try:
            while time.time()<cooldown:time.sleep(1)
            resp=state.http.get(source+path+('' if not n else '?stable='+str(n)),timeout=75)
            if resp.status_code==429:
                if time.time()>=cooldown:
                    cooldown=time.time()+max(65,int(resp.headers.get("Retry-After","65")))
                    print("Pausing for Pages rate limit",round(cooldown-time.time()),flush=True)
                continue
            resp.raise_for_status()
            data=resp.content
            if row:
                assert len(data)==row['bytes'],(path,len(data),row['bytes'])
                if 'sha256' in row:assert hashlib.sha256(data).hexdigest()==row['sha256'],path
            if path.endswith('.json'):json.loads(data)
            if path.endswith('.pdf'):assert data.startswith(b'%PDF-')
            return data
        except Exception as e:
            if n==7:raise
            time.sleep(.25*2**n)
    raise RuntimeError(path)
def save(path,row=None):
    assert not path.startswith('/') and '..' not in Path(path).parts
    target=out/path
    target.parent.mkdir(exist_ok=True,parents=True)
    data=read(path,row)
    target.write_bytes(data)
    return data
def copy(pair):
    return len(save(*pair))
def batch(items):
    with concurrent.futures.ThreadPoolExecutor(10) as pool:
        total=sum(pool.map(copy,items))
    print('Verified',len(items),'files',total,flush=True)
ready=json.loads(save('ready.json'))
assert len(ready['chunks'])==84 and ready['part']==edition
assert ready['source_sha256']==('5f8f64cf6c2afd20ebeb8d2fe9615479da1ee059b5428c9e25a9b12caae85695' if edition else 'c54d660fa8b076513a6da17125ac12debee480bfa36dbedffb84c87517d5c184')
batch([(p,) for p in ['index.html','robots.txt']])
items=[]
for c in ready['chunks']:
    first=c['first']-(edition==0 and c['first']>1)
    name=f'{first:05}'
    items.append(('text/'+name+'.json',))
    if first==1:
        items.append(('chunks/00001.pdf',))
        name+='-copyright'
    items.append(('chunks/'+name+'.pdf',c))
batch(items)
if edition==0:
    batch([(x,) for x in ['online.js','style.css','legacy.html','reader.js','manifest.json','ao/index.html','ao/reader-native.js','ao/chunk-engine.js','ao/style.css','ao/chunks.json','ao/manifest.json']])
    manifest=json.loads((out/'ao/manifest.json').read_bytes())
    assert len(manifest['pages'])==6040 and manifest['source_sha256']==ready['source_sha256']
    batch([(c['text'],) for c in json.loads((out/'manifest.json').read_bytes())['chunks']])
    links=[i for i,p in enumerate(manifest['pages'],1) if p['links']]
    print('Internal link pages',len(links),flush=True)
    def link(i):
        time.sleep(.14)
        data=json.loads(save(f'ao/links6040/{i:05}.json'))
        assert len(data)==manifest['pages'][i-1]['links']
        if i==8:return
        old=[{**lk,'page':lk['page']-(lk['page']>8)} if 'page' in lk else lk for lk in data if lk.get('page')!=8]
        if old:
            target=out/f'ao/links/{i-(i>8):05}.json'
            target.parent.mkdir(exist_ok=True)
            target.write_text(json.dumps(old,ensure_ascii=False,separators=(',',':')))
    with concurrent.futures.ThreadPoolExecutor(10) as pool:list(pool.map(link,links))
for slug in [['manual','esin','solomin'],['trauma','burn','strobel','osteotomies'],['tachdjian']][edition]:
    idx=json.loads(save(slug+'/assets-index.json'))
    print('Verifying',slug,len(idx['files']),flush=True)
    batch([(slug+'/'+x['path'],x) for x in idx['files']])
manual=json.loads(read('manual/assets-index.json',source='https://famous37.github.io/campbell-ua-reader/'))
lib=[(x['path'][10:],x) for x in manual['files'] if x['path'].startswith('ao/_pdfjs/')]
assert len(lib)>100
for folder in (['_reader_pdfjs/','ao/_pdfjs/'] if edition==0 else ['_reader_pdfjs/']):
    batch([(folder+name,x) for name,x in lib if edition!=2 or not name.startswith('build/') or name in ('build/pdf.mjs','build/pdf.worker.mjs')])
print('Snapshot',repo,sum(x.stat().st_size for x in out.rglob('*') if x.is_file()))
