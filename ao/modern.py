"""Apply the deployed AO 7.2.2 desk/glass interface to the native Campbell reader."""
from pathlib import Path

def modernize(bundle, src):
    def splice(s,a,b,new):
        i=s.index(a);j=s.index(b,i)
        return s[:i]+new+s[j:]
    pairs=[
        ("s.normalize(", "String(s).normalize("),
        ("entry('Збіг у тексті',c.start+j)", "entry(excerpt(texts[j],q),c.start+j)"),
        ("entry('Закладка',p,0,true)", "entry(sectionName(p),p,0,true)"),
        ("b.onclick=()=>{panel.close();show(p)}", "b.onclick=()=>{rememberJump(p);panel.close();show(p)}"),
        ("Слово або фраза у книзі", "Слово, фраза або номер сторінки"),
        ("let m,n=1,zoom=1,fitMode='width'", "let m,n=1,zoom=1,fitMode=matchMedia('(min-width:900px) and (min-height:650px)').matches?'height':'width'"),
        ("p.textContent=String(node.page)", "p.textContent=pageName(node.page)"),
        ("', сторінка '+node.page", "', '+pageName(node.page)"),
        ("title.textContent='Стор. '+n", "title.textContent=pageName(n)"),
        ("norm(x.page)===norm(query)", "norm(m.pages[x.page-1].label)===norm(query)"),
        ("hint.textContent='Сторінка '+uiProgress.value+' / '+m.pages.length", "hint.textContent=pageName(+uiProgress.value)+' · арк. '+uiProgress.value;paintTrack(+uiProgress.value)"),
        ("hint.hidden=true;uiProgress.value=n", "hint.hidden=true;uiProgress.value=n;paintTrack(n)"),
        ("stage.style.padding='var(--page-inset)'", "stage.style.padding='var(--above) var(--page-inset) var(--below)'"),
        ("function reading(on){", "function reading(on){revealBars();"),
        ("const t=++seq;const previous=lastVisible;", "resetMotion();const t=++seq;const previous=lastVisible;"),
        ("animation=paper.animate([{opacity:.88},{opacity:1}],{duration:170,easing:'cubic-bezier(.2,.75,.25,1)'});", "const offset=previous?Math.sign(target-previous)*Math.min(34,view.clientWidth*.055):0;animation=paper.animate([{transform:'translate3d('+offset+'px,0,0)',opacity:.77},{transform:'translate3d(0,0,0)',opacity:1}],{duration:215,easing:'cubic-bezier(.18,.79,.24,1)'});"),
        ("zoomAt(zoom*Math.exp(-Math.max(-200,Math.min(200,delta))*.005),", "wheelZoom(delta,"),
        ("status.hidden=true;lastVisible=target;", "status.hidden=true;lastVisible=target;waitForReading();"),
        ("if(!e.ctrlKey||!m||isBusy()||paper.hidden)return;", "if(!(e.ctrlKey||e.metaKey)||!m||isBusy()||paper.hidden)return;"),
    ]
    for a,b in pairs:
        assert a in bundle,a
        bundle=bundle.replace(a,b)
    bundle=splice(bundle,"  // Avoid retaining a document image","  // Browser back/escape",(src/'gestures.js').read_text()+"\n")
    desk=(src/'desk.js').read_text()
    desk=splice(desk," const parts=[[1,"," function toggleRail", """ const parts=[],buttons=[];
 function initParts(){
  if(parts.length||!m)return;
  parts.push([1,'Обкладинка']);
  for(const t of m.toc){
   if(t.level!==1||t.page<=1||parts.some(x=>x[0]===t.page))continue;
   parts.push([t.page,t.title]);
  }
  parts.sort((a,b)=>a[0]-b[0]);
  parts.forEach(([p,title],k)=>{
   const b=document.createElement('button');
   const span=document.createElement('span');span.innerHTML=k===0?book:String(k).padStart(2,'0');
   b.append(span,document.createTextNode(title));
   b.onclick=()=>{rememberJump(p);show(p)};
   $('parts').append(b);buttons.push(b);
  });
 }
""")
    desk=desk.replace("if(!m)return;\n  $('mark')","if(!m)return;initParts();\n  $('mark')")
    desk=desk.replace("Третє видання · Український переклад","15-те видання · Український переклад")
    return bundle+"\n;\n"+desk+"\n;\n"+(src/'glass.js').read_text()
