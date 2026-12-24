"""Build a standalone Manual of Internal Fixation reader using the proven AO 7.2.2 UI."""
from pathlib import Path
import json,shutil,urllib.request,os,sys
import pymupdf as fitz
import re
def page_label(value):
    return re.sub(r'<(FEFF[0-9A-Fa-f]+)>',lambda m:bytes.fromhex(m.group(1)).decode('utf-16'),value)

def build_ao(pdf_path,root,pdfjs_dir):
    root=Path(root);src=Path(__file__).parent/'ao'
    out=root/'ao';out.mkdir(exist_ok=True)
    (out/'links').mkdir(exist_ok=True)
    doc=fitz.open(pdf_path);assert len(doc)==707
    base=json.loads((root/'manifest.json').read_text())
    source_sha=base['source_sha256']
    ready=json.loads((root/'ready.json').read_text())
    assert ready['source_sha256']==source_sha and len(ready['chunks'])==30
    by_first={x['first']:x for x in ready['chunks']}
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
        if links:dump(out/'links'/f'{i:05}.json',links)
        pages.append(dict(width=p.rect.width,height=p.rect.height,label=page_label(p.get_label() or str(i)),links=len(links)))
    def rel(path):
        # Existing main and sibling sites share a single origin.
        return '../'+path
    chunks=[]
    for c in base['chunks']:
        proof=by_first[c['first']]
        assert proof['last']==c['last']
        chunks.append(dict(first=c['first'],last=c['last'],url=rel(c['url']),bytes=proof['bytes']))
    assert len(chunks)==30 and chunks[0]['first']==1 and chunks[-1]['last']==707
    dump(out/'manifest.json',dict(pages=pages,toc=[dict(level=l,title=t,page=p) for l,t,p in base['toc']],linksEndpoint='links/',searchChunks=[dict(start=c['first'],src=rel(c['text'])) for c in base['chunks']],source_sha256=source_sha))
    lib=out/'_pdfjs';lib.mkdir(exist_ok=True)
    pdfjs_dir=Path(pdfjs_dir)
    build=pdfjs_dir/'build'
    assert (build/'pdf.mjs').is_file() and (build/'pdf.worker.mjs').is_file()
    shutil.copytree(build,lib/'build',dirs_exist_ok=True,ignore=shutil.ignore_patterns('*.map','*.d.ts','*.sandbox.*'))
    assets={}
    for name,key in [('cmaps','cMapUrl'),('standard_fonts','standardFontDataUrl'),('wasm','wasmUrl'),('iccs','iccUrl')]:
        if (pdfjs_dir/name).is_dir():
            shutil.copytree(pdfjs_dir/name,lib/name,dirs_exist_ok=True);assets[key]=f'_pdfjs/{name}/'
    dump(out/'chunks.json',dict(pages=len(doc),chunks=chunks,assets=assets))
    # Exact AO R3 UI structure with independent Manual storage and labels.
    html=(src/'index.html').read_text().replace('Принципи лікування переломів AO','Керівництво з внутрішньої фіксації').replace('Український переклад та доповнення · д-р Василь Шлемко','3-тє видання · переклад д-ра Василя Шлемка').replace('max="1062"','max="707"')
    html=html.replace('<script src="reader.js" defer></script><script src="ui.js?v=5.2" defer></script>','<script src="chunk-engine.js?v=manual-722-20261224" defer></script><script src="reader-native.js?v=manual-722-20261224" defer></script>').replace('style.css?v=5.2','style.css?v=manual-722-20261224').replace('<div class="count">','<span id="printed"></span><div class="count">')
    (out/'index.html').write_text(html.replace('Налаштування читання</strong>','Вигляд сторінки</strong>'))
    css='\n'.join((src/f).read_text() for f in ('style.css','desk.css','glass.css'))
    (out/'style.css').write_text(css)
    core=(src/'core.js').read_text().replace("ao-fracture-reader:v1:","manual-ao-reader:v1:")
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
 if(!Array.isArray(m.pages)||m.pages.length!==707)throw Error('manifest');
 marks=marks.filter(p=>Number.isInteger(p)&&p>=1&&p<=m.pages.length);
 const q=new URLSearchParams(location.search),h=new URLSearchParams(location.hash.slice(1));
 const label=h.get('s'),indexed=label?m.pages.findIndex(x=>x.label===label)+1:0;
 show(Number(h.get('p')||q.get('page')||indexed||read('page',1))||1);
}).catch(e=>{console.error(e);status.textContent='Не вдалося підключити книгу. Оновіть сторінку.'});
"""
    ui=(src/'ui.js').read_text().replace("'ao-reader-display-v1'","'manual-ao-display-v1'")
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
    (out/'reader-native.js').write_text(modernize(core+"\n;\n"+ui,src).replace('15-те видання · Український переклад','Третє видання · Український переклад'))
    engine=(src/'chunk-engine.js').read_text()
    (out/'chunk-engine.js').write_text(engine)
    # Dedicated Manual landing address.
    (root/'index.html').write_text("""<!doctype html><html lang="uk"><meta charset="utf-8"><title>Керівництво з внутрішньої фіксації</title><script>const u=new URL('ao/',location.href);u.search=location.search;u.hash=location.hash;location.replace(u.href)</script><a href="ao/">Відкрити читалку</a></html>""")
    print('AO reader prepared:',len(pages),'sheets',len(base['toc']),'TOC entries',flush=True)
if __name__=='__main__':build_ao(*sys.argv[1:])
