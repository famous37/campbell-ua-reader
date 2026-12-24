"""Build independent native-PDF AO readers from validated PDF inputs."""
import sys,json,hashlib,re,shutil,os,html,urllib.request,concurrent.futures
from pathlib import Path
import pymupdf as fitz

def dump(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')),encoding='utf-8')

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def label(v):
    def cv(m):
        b=bytes.fromhex(m.group(1))
        try:return b.decode('utf-16') if b.startswith(b'\xfe\xff') else b.decode('utf-8')
        except UnicodeError:return m.group(0)
    return re.sub(r'<([0-9a-fA-F]+)>',cv,v)

def template_from_live(dest):
    base='https://famous37.github.io/campbell-ua-reader/manual/'
    dest.mkdir(parents=True,exist_ok=True)
    def fetch(url):
        for attempt in range(4):
            try:
                with urllib.request.urlopen(url,timeout=60) as r:return r.read()
            except Exception:
                if attempt==3:raise
    idx=json.loads(fetch(base+'assets-index.json'))
    assert idx['source_sha256']=='bfaea66d7a53976f2baab4bed1858c08a4d5c50db6209af377a4d94018a478d9'
    required={'ao/index.html','ao/reader-native.js','ao/chunk-engine.js','ao/style.css','ao/chunks.json'}
    selected=[e for e in idx['files'] if e['path'] in required or e['path'].startswith('ao/_pdfjs/')]
    assert required.issubset({e['path'] for e in selected})
    def one(e):
        rel=e['path']
        data=fetch(base+rel)
        assert len(data)==e['bytes'] and hashlib.sha256(data).hexdigest()==e['sha256'],rel
        p=dest/rel.removeprefix('ao/');p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:list(ex.map(one,selected))
    print('Verified shared UI',len(selected),'assets',flush=True)

def build(book,source,root,template,shared):
    slug=book['slug']; out=root/slug; assert not out.exists(),out
    source=Path(source); assert sha(source)==book['sha'] and source.stat().st_size==book['size']
    doc=fitz.open(source); N=len(doc); assert N==book['pages'] and not doc.needs_pass
    ao=out/'ao';ao.mkdir(parents=True)
    toc=[dict(level=l,title=t,page=p) for l,t,p in doc.get_toc() if 1<=p<=N]
    assert len(toc)>0
    pages=[];chunks=[];total_links=0;internal=0;texts=[];native_chunks=[]
    for i,p in enumerate(doc,1):
        links=[]
        for lk in p.get_links():
            rect=lk['from'] & p.rect
            if rect.is_empty:continue
            item=dict(x=rect.x0/p.rect.width,y=rect.y0/p.rect.height,w=rect.width/p.rect.width,h=rect.height/p.rect.height)
            if lk.get('kind')==fitz.LINK_GOTO and 0<=lk.get('page',-1)<N:
                item['page']=lk['page']+1;internal+=1
            elif lk.get('kind')==fitz.LINK_URI and lk.get('uri','').startswith(('https://','http://','mailto:')):item['url']=lk['uri']
            else:continue
            links.append(item)
        if links:dump(ao/'links'/f'{i:05}.json',links)
        total_links+=len(links)
        native=label(p.get_label() or str(i))
        visible={1:'Обкладинка',2:'Від перекладача',book['cp']:'Копірайт'}.get(i,native)
        pages.append(dict(width=p.rect.width,height=p.rect.height,label=visible,native_label=native,links=len(links)))
        texts.append(p.get_text(sort=True))
    for start in range(0,N,24):
        end=min(start+24,N);name=f'{start+1:05}'
        path=out/'chunks'/f'{name}.pdf';path.parent.mkdir(parents=True,exist_ok=True)
        sub=fitz.open();sub.insert_pdf(doc,from_page=start,to_page=end-1,links=False,annots=True)
        sub.save(path,garbage=2,deflate=True,use_objstms=1);sub.close()
        assert path.stat().st_size<96000000
        with fitz.open(path) as chk:
            assert len(chk)==end-start
            for k,p in enumerate(chk):
                q=doc[start+k];assert p.rect==q.rect and p.get_text()==q.get_text(),(slug,start+k)
            probe={0,len(chk)-1}
            if start<book['cp']<=end:probe.add(book['cp']-1-start)
            for k in probe:assert chk[k].get_pixmap(matrix=fitz.Matrix(.45,.45)).samples==doc[start+k].get_pixmap(matrix=fitz.Matrix(.45,.45)).samples,(slug,start+k)
        textpath=out/'text'/f'{name}.json';dump(textpath,{'texts':texts[start:end]})
        chunks.append(dict(first=start+1,last=end,url='../chunks/'+path.name,bytes=path.stat().st_size))
        native_chunks.append(dict(start=start+1,src='../text/'+textpath.name))
        if start%240==0 or end==N:print(slug,'verified',end,'of',N,flush=True)
    assert chunks[0]['first']==1 and chunks[-1]['last']==N and all(a['last']+1==b['first'] for a,b in zip(chunks,chunks[1:]))
    dump(ao/'manifest.json',dict(pages=pages,toc=toc,linksEndpoint='links/',searchChunks=native_chunks,source_sha256=book['sha']))
    tc=json.loads((template/'chunks.json').read_text())
    assets={k:v.replace('_pdfjs/',shared,1) for k,v in tc['assets'].items()}
    dump(ao/'chunks.json',dict(pages=N,chunks=chunks,assets=assets))
    title=html.escape(book['title']);sub=(book['ed']+' · ' if book['ed'] else '')+'переклад д-ра Василя Шлемка'
    h=(template/'index.html').read_text().replace('Керівництво з внутрішньої фіксації',title).replace('3-тє видання · переклад д-ра Василя Шлемка',html.escape(sub)).replace('max="707"',f'max="{N}"').replace('manual-722-20261224',slug+'-722-20261224')
    (ao/'index.html').write_text(h)
    core=(template/'reader-native.js').read_text().replace('manual-ao-reader:v1:',slug+'-ao-reader:v1:').replace('manual-ao-display-v1',slug+'-ao-display-v1').replace('m.pages.length!==707',f'm.pages.length!=={N}').replace('Третє видання · Український переклад', (book['ed']+' · ' if book['ed'] else '')+'Український переклад')
    assert 'manual-ao-reader' not in core and 'length!==707' not in core
    (ao/'reader-native.js').write_text(core)
    (ao/'chunk-engine.js').write_text((template/'chunk-engine.js').read_text().replace('_pdfjs/build/',shared+'build/'))
    shutil.copy2(template/'style.css',ao/'style.css')
    (out/'index.html').write_text('<!doctype html><html lang="uk"><meta charset="utf-8"><meta name="robots" content="noindex,nofollow"><title>'+title+'</title><script>const u=new URL("ao/",location.href);u.search=location.search;u.hash=location.hash;location.replace(u.href)</script><a href="ao/">Відкрити читалку</a></html>')
    (out/'robots.txt').write_text('User-agent: *\nDisallow: /\n')
    files=[dict(path=str(p.relative_to(out)),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(out.rglob('*')) if p.is_file()]
    dump(out/'assets-index.json',dict(source_sha256=book['sha'],pages=N,bookmarks=len(toc),links=total_links,internal_links=internal,files=files))
    print('PASS',slug,N,len(toc),total_links,internal,len(chunks),sum(x['bytes'] for x in files),flush=True)

if __name__=='__main__':
    mode,config,root,template,shared=sys.argv[1:]
    root=Path(root);template=Path(template)
    if mode=='mirror':
        template_from_live(template)
        shutil.copytree(template/'_pdfjs',root/'_reader_pdfjs',dirs_exist_ok=True)
    books=json.loads(Path(config).read_text())
    for book in books:build(book,'/tmp/library-pdfs/'+book['slug']+'.pdf',root,template,shared)
