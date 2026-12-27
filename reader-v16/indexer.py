"""Produce optional UI data without editing any book or its manifest."""
from pathlib import Path
import json, os, re, urllib.parse, gzip, time, concurrent.futures, hashlib
import pymupdf as fitz
from PIL import Image
ROOT=Path('dist').resolve()
SITES={
 'operative-approaches-reader':{'':489,'charnley/ao':293,'infection/ao':500,'foot-ankle/ao':660,'elbow-forearm/ao':554,'diabetic-foot/ao':176,'soft-tissue/ao':337,'clinical-atlas/ao':481},
 'ao-fracture-reader':{'native':1076,'nonunion/ao':961,'rockwood/ao':3351},
 'campbell-ua-reader':{'ao':6040,'manual/ao':707,'esin/ao':245,'solomin/ao':371},
 'campbell-ua-data-1':{'burn/ao':491,'trauma/ao':386,'strobel/ao':1079,'osteotomies/ao':722},
 'campbell-ua-data-2':{'tachdjian/ao':2408}}
site=os.environ['GITHUB_REPOSITORY'].split('/')[1]
books=SITES[site]
def enc(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode()
def getblock(d,c):
    path=urllib.parse.urlsplit(c['url']).path
    pdf=(d/path).resolve()
    if not pdf.is_relative_to(ROOT):
        assert site=='campbell-ua-reader' and re.fullmatch(r'../../campbell-ua-data-[12]/chunks/\d{5}.pdf',path)
        import requests
        url='https://famous37.github.io/'+path[6:]
        pdf.parent.mkdir(exist_ok=True,parents=True)
        if not pdf.exists():
            for attempt in range(5):
                try:
                    r=requests.get(url,timeout=90)
                    r.raise_for_status()
                    assert len(r.content)==c['bytes'] and r.content.startswith(b'%PDF-')
                    pdf.write_bytes(r.content)
                    break
                except Exception:
                    if attempt==4:raise
                    time.sleep(4*(attempt+1))
    assert pdf.stat().st_size==c['bytes'],(pdf,pdf.stat().st_size,c['bytes'])
    return pdf
def measure(job):
    slug,c=job
    d=ROOT/slug
    out=d/'reader-v16'
    path=getblock(d,c)
    pages=[]
    with fitz.open(path) as doc:
        assert len(doc)==c['last']-c['first']+1
        for j,p in enumerate(doc):
            n=j+c['first']
            w,h=p.rect.width,p.rect.height
            scale=min(1,650/max(w,h))
            pix=p.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csGRAY,alpha=False)
            im=Image.frombytes('L',(pix.width,pix.height),pix.samples)
            crop=None
            if n>1:
                bbox=im.point(lambda v:255 if v<248 else 0).getbbox()
                if bbox:
                    x,y,r,b=(k/scale for k in bbox)
                    if r-x>w*.4 and b-y>h*.24:
                        l=max(0,min(x-10,w*.18));t=max(0,min(y-10,h*.16))
                        right=min(w,max(r+10,w*.82));bottom=min(h,max(b+10,h*.84))
                        if right-l<w-1 or bottom-t<h-1:crop=[round(k,2) for k in [l,t,right-l,bottom-t]]
            width=88 if site.startswith('campbell-') else 132
            thumb=p.get_pixmap(matrix=fitz.Matrix(width/w,width/w),colorspace=fitz.csRGB,alpha=False)
            Image.frombytes('RGB',(thumb.width,thumb.height),thumb.samples).save(out/f'mini/{n}.webp','WEBP',quality=54,method=2)
            row=[];caps=[]
            for x,y,r,b,s,*extra in p.get_text('words'):
                coords=[round(v) for v in (x,y,r,b)]
                if row and row[-1][0].endswith(('-', '\u00ad','‐')) and row[-1][1]>x and s and s[0].islower():
                    row[-1][0]=row[-1][0][:-1]+s
                    row[-1].extend(coords)
                else:row.append([s]+coords)
            for k,word in enumerate(row):
                if re.match(r'^(Рис|Мал|Fig|Табл(?:иця)?|Table)\.?\d*$',word[0],re.I):
                    s=' '.join(x[0] for x in row[k:k+3])
                    if re.search(r'\d+',s):caps.append([s[:34],word[1:5]])
            pages.append(([round(w,3),round(h,3),crop,caps],row))
    return pages
def build():
    tasks=[]
    for slug,N in books.items():
        d=ROOT/slug
        (d/'reader-v16/mini').mkdir(parents=True,exist_ok=True)
        c=json.loads((d/'chunks.json').read_bytes())
        m=json.loads((d/'manifest.json').read_bytes())
        print('INDEX',slug,N,len(m['pages']),c['pages'],len(m['toc']),str(m['toc'][:1])[:130],flush=True)
        assert c['pages']==N==len(m['pages']) and m['toc']
        assert [k for x in c['chunks'] for k in range(x['first'],x['last']+1)]==list(range(1,N+1))
        if not slug:
            s=(d/'reader.js').read_text()
            print('ROOT READER',s[:400].replace('\n',' '),flush=True)
        tasks.extend((slug,x) for x in c['chunks'])
    with concurrent.futures.ProcessPoolExecutor(max_workers=3) as workers:
        rows=[];layout=[];test={}
        for (slug,c),pages in zip(tasks,workers.map(measure,tasks)):
            folder=ROOT/slug/'reader-v16'
            for item,row in pages:
                layout.append(item)
                rows.append(row)
                if slug not in test and row:
                    token=next((w[0] for w in row if re.fullmatch('[А-ЯІЇЄа-яіїє]{6,}',w[0])),None)
                    if token:test[slug]=[len(layout),token]
                if len(rows)==128 or len(layout)==books[slug]:
                    (folder/('text-%d.bin'%((len(layout)-1)//128))).write_bytes(gzip.compress(enc(rows),compresslevel=5,mtime=0))
                    rows=[]
            if len(layout)==books[slug]:
                assert len(list((folder/'mini').glob('*.webp')))==len(layout)
                (folder/'layout.json').write_bytes(enc(layout))
                print('INDEXED',slug,len(layout),sum(x.stat().st_size for x in folder.rglob('*') if x.is_file()),'bytes, optional bounds',sum(bool(f[2]) for f in layout),flush=True)
                layout=[]
    Path('checks.json').write_bytes(enc(test))
    print('Size after indexing',sum(p.stat().st_size for p in ROOT.rglob('*') if p.is_file()),flush=True)
if __name__=='__main__':build()
