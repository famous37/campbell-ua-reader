"""Transplant the owner's tested AO R3 reader onto the published Campbell PDF blocks."""
from pathlib import Path
import json,shutil,urllib.request,os,sys
import pymupdf as fitz
from page_labels import page_label

def build_ao(pdf_path,root,pdfjs_dir):
    root=Path(root);src=Path(__file__).parent/'ao'
    out=root/'ao';out.mkdir(exist_ok=True)
    (out/'links').mkdir(exist_ok=True)
    (out/'links6040').mkdir(exist_ok=True)
    doc=fitz.open(pdf_path);assert len(doc)==6040
    base=json.loads((root/'manifest.json').read_text())
    source_sha=base['source_sha256']
    readiness=[json.loads((root/'ready.json').read_text())]
    for group in (1,2):
        url=f'https://famous37.github.io/campbell-ua-data-{group}/ready.json?edition={source_sha}'
        with urllib.request.urlopen(url,timeout=90) as r:
            readiness.append(json.load(r))
    by_first=[]
    for i,ready in enumerate(readiness):
        assert ready['source_sha256']==(source_sha if i==0 else base['pdf_source_sha256']) and ready['part']==i and len(ready['chunks'])==84
        by_first.append({x['first']:x for x in ready['chunks']})
    def dump(path,obj):
        path.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    pages=[]
    for i,p in enumerate(doc,1):
        links=[]
        for lk in p.get_links():
            rect=lk['from'] & p.rect
            if rect.is_empty:continue
            item=dict(x=rect.x0/p.rect.width,y=rect.y0/p.rect.height,w=rect.width/p.rect.width,h=rect.height/p.rect.height)
            if lk.get('kind')==fitz.LINK_GOTO and 0<=lk.get('page',-1)<len(doc):item['page']=lk['page']+1
            elif lk.get('kind')==fitz.LINK_URI and lk.get('uri','').startswith(('https://','http://','mailto:')):item['url']=lk['uri']
            else:continue
            links.append(item)
        if links:
            dump(out/'links6040'/f'{i:05}.json',links)
            if i!=8:
                oldlinks=[{**lk,'page':lk['page']-(lk['page']>8)} if 'page' in lk else lk for lk in links if lk.get('page')!=8]
                if oldlinks:dump(out/'links'/f'{i-(i>8):05}.json',oldlinks)
        pages.append(dict(width=p.rect.width,height=p.rect.height,label=page_label(p.get_label() or str(i)),links=len(links)))
    def rel(path):
        # Existing main and sibling sites share a single origin.
        return '../'+path
    chunks=[]
    for j,c in enumerate(base['chunks']):
        part=j%3
        proof=by_first[part][c['first'] if part==0 else c['pdfFirst']]
        assert proof['last']==(c['last'] if part==0 else c['pdfLast'])
        chunks.append(dict(first=c['first'],last=c['last'],url=rel(c['url']),bytes=proof['bytes']))
    assert len(chunks)==252 and chunks[0]['first']==1 and chunks[-1]['last']==6040
    dump(out/'manifest.json',dict(pages=pages,toc=[dict(level=l,title=t,page=p) for l,t,p in base['toc']],linksEndpoint='links6040/',searchChunks=[dict(start=c['first'],src=rel(c['text'])) for c in base['chunks']],source_sha256=source_sha))
    lib=out/'_pdfjs';lib.mkdir(exist_ok=True)
    pdfjs_dir=Path(pdfjs_dir)
    build=pdfjs_dir/'legacy'/'build'
    assert (build/'pdf.mjs').is_file() and (build/'pdf.worker.mjs').is_file()
    shutil.copytree(build,lib/'build',dirs_exist_ok=True,ignore=shutil.ignore_patterns('*.map','*.d.ts','*.sandbox.*'))
    assets={}
    for name,key in [('cmaps','cMapUrl'),('standard_fonts','standardFontDataUrl'),('wasm','wasmUrl'),('iccs','iccUrl')]:
        if (pdfjs_dir/name).is_dir():
            shutil.copytree(pdfjs_dir/name,lib/name,dirs_exist_ok=True);assets[key]=f'_pdfjs/{name}/'
    dump(out/'chunks.json',dict(pages=len(doc),chunks=chunks,assets=assets))
    # Exact AO R3 UI structure and styles, with independent Campbell storage and labels.
    html=(src/'index.html').read_text().replace('Принципи лікування переломів AO','Оперативна ортопедія Кемпбелла').replace('Український переклад та доповнення · д-р Василь Шлемко','15-те видання · переклад д-ра Василя Шлемка').replace('max="1062"','max="6040"')
    html=html.replace('<script src="reader.js" defer></script><script src="ui.js?v=5.2" defer></script>','<script src="chunk-engine.js?v=campbell-722-copyright-20261224" defer></script><script src="reader-native.js?v=campbell-722-copyright-20261224" defer></script>').replace('style.css?v=5.2','style.css?v=campbell-722-copyright-20261224').replace('<div class="count">','<span id="printed"></span><div class="count">')
    (out/'index.html').write_text(html.replace('Налаштування читання</strong>','Вигляд сторінки</strong>'))
    css='\n'.join((src/f).read_text() for f in ('style.css','desk.css','glass.css'))
    (out/'style.css').write_text(css)
    core=(src/'core.js').read_text().replace("ao-fracture-reader:v1:","campbell-ao-reader:v1:")
    core=core.replace('const texts=await indexCache.get(c.src);','const part=await indexCache.get(c.src);const texts=part.texts||part;if(indexCache.size>16)indexCache.delete(indexCache.keys().next().value);')
    core=core.replace("num.textContent=p","num.textContent=m.pages[p-1].label")
    core=core.replace("s.normalize('NFKC')","s.normalize('NFKC').replace(/[‐‑–—−]/g,'-')")
    # Printed page lookup as in R3. The physical sheet remains the editable number field.
    core=core.replace("let hits=0;const total",r"""const label=q.match(/^(?:с(?:тор)?\.?\s*)?(\d+[aа]?)$/u)?.[1]?.replace('а','a');
if(label){const i=m.pages.findIndex(x=>x.label===label);if(i>=0){entry('Друкована сторінка '+label,i+1);$('note').textContent='Аркуш '+(i+1)+' із '+m.pages.length;return}}
let hits=0;const total""")
    core=core.replace("if(q.length<2)",r"if(q.length<2&&!/^\d$/.test(q))")
    core=core[:core.rindex("controls();json(")]+"""
controls();json('manifest.json').then(data=>{
 m=data;
 if(!Array.isArray(m.pages)||m.pages.length!==6040)throw Error('manifest');
 try{if(!read('migrated',false)){
   const prefix='campbell-online:5f8f64cf6c2afd20ebeb8d2fe9615479da1ee059b5428c9e25a9b12caae85695';
   const prior=JSON.parse(localStorage.getItem(prefix+':marks')||'[]');
   if(Array.isArray(prior))marks=[...new Set([...marks,...prior.map(x=>x.page)])];
   if(!read('page',0))save('page',JSON.parse(localStorage.getItem(prefix+':last')||'1'));
   save('migrated',true);
 }
 if(!read('copyright6040Migrated',false)){
   const shift=p=>Number.isInteger(p)&&p>=8?p+1:p;
   marks=[...new Set(marks.map(shift))];save('marks',marks);
   const saved=read('page',1);save('page',shift(saved));
   save('copyright6040Migrated',true);
 }
 }catch{}
 marks=marks.filter(p=>Number.isInteger(p)&&p>=1&&p<=m.pages.length);
 const q=new URLSearchParams(location.search),h=new URLSearchParams(location.hash.slice(1));
 const label=h.get('s'),indexed=label?m.pages.findIndex(x=>x.label===label)+1:0;
 show(Number(h.get('p')||q.get('page')||indexed||read('page',1))||1);
}).catch(e=>{console.error(e);status.textContent='Не вдалося підключити книгу. Оновіть сторінку.'});
"""
    ui=(src/'ui.js').read_text().replace("'ao-reader-display-v1'","'campbell-ao-display-v1'")
    ui=ui.replace("coreControls();","coreControls();if(m){$('page').ariaLabel='Номер аркуша'}",1)
    def splice(s,start,end,new):
        a=s.index(start);b=s.index(end,a);return s[:a]+new+s[b:]
    ui=splice(ui,"  function clearSurface(){","  const editable=t=>",'''  window.aoNative.attach(surface);
  img.src='data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 width=%221%22 height=%221%22/%3E';
  paper.classList.add('surface-ready');
''')
    ui=splice(ui,"      const src=await load(target);","      centerPageStart();",'''      for(let attempt=0;;attempt++){
        try{
          await window.aoNative.open(target);if(t!==seq)return;
          paper.hidden=false;fit();
          await window.aoNative.draw(target);if(t!==seq)return;
          if(document.querySelector('#pageSurface').dataset.pdfPage!==String(target))throw Error('PDF render not committed');
          break;
        }catch(error){
          if(t!==seq)return;
          if(attempt)throw error;
          console.warn('Retry native PDF page',target,error);
          await window.aoNative.invalidate(target);if(t!==seq)return;
        }
      }
      img.alt='Сторінка '+target;
''')
    old="      links(target,t);trim(target);\n      for(const i of [target-1,target+1])if(i>=1&&i<=m.pages.length)load(i).catch(()=>{});"
    assert old in ui
    ui=ui.replace(old,"      links(target,t);")
    ui=ui.replace("  updateFitControl();\n};","  updateFitControl();\n  if(!view.hasAttribute('aria-busy'))window.aoNative.schedule(n);\n};",1)
    ui=ui.replace("}catch{if(t===seq){paper.hidden=true;stage.hidden=true;","}catch(error){console.error('Native PDF page',target,error);if(t===seq){paper.hidden=true;stage.hidden=true;")
    from ao.modern import modernize
    (out/'reader-native.js').write_text(modernize(core+"\n;\n"+ui,src))
    shutil.copyfile(src/'chunk-engine.js',out/'chunk-engine.js')
    # Keep the preceding Campbell interface as fallback; new stable reader is the default.
    shutil.copyfile(root/'index.html',root/'legacy.html')
    (root/'index.html').write_text("""<!doctype html><html lang="uk"><meta charset="utf-8"><title>Оперативна ортопедія Кемпбелла</title><script>const u=new URL('ao/',location.href);u.search=location.search;u.hash=location.hash;location.replace(u.href)</script><a href="ao/">Відкрити читалку</a><a href="legacy.html">Попередня версія</a></html>""")
    from preserve_manual_release import preserve_manual_release
    preserve_manual_release(root)
    print('AO reader prepared:',len(pages),'sheets',len(base['toc']),'TOC entries',flush=True)
if __name__=='__main__':build_ao(*sys.argv[1:])
