'use strict';
// Enhancement layer; reader.js retains all manifest, links, search and storage behavior.
const uiProgress=$('progress'),hint=$('pageHint');let jumps=[],scrubbing=false;
const coreControls=controls;controls=function(){coreControls();$('quickSearch').disabled=!m;uiProgress.disabled=!m;if(!m)return;uiProgress.max=m.pages.length;if(!scrubbing)uiProgress.value=n;uiProgress.setAttribute('aria-valuetext','Сторінка '+n+' із '+m.pages.length);$('backJump').disabled=!jumps.length};
const stage=$('stage');
const clampUnit=x=>Math.max(0,Math.min(1,x));
let fitted=null;
function updateFitControl(){
  const b=$('fit'),height=fitMode==='height';
  $('zoomValue').textContent=Math.round(zoom*100)+'%';
  b.querySelector('use').setAttribute('href',height?'#i-page':'#i-fit');
  const action=Math.abs(zoom-1)>.001?'Скинути масштаб':height?'Вписати за шириною':'Вписати всю сторінку';
  b.title=action+' · '+(height?'Уся сторінка':'За шириною')+' · '+Math.round(zoom*100)+'%';
  b.setAttribute('aria-label',b.title);
  b.setAttribute('aria-pressed',String(height));
}
function centerPageHorizontal(){
  const r=view.getBoundingClientRect(), b=paper.getBoundingClientRect();
  view.scrollLeft+=b.left+b.width/2-(r.left+view.clientLeft+view.clientWidth/2);
}
function centerPageStart(){
  centerPageHorizontal();
  view.scrollTop=0;
}
function readAnchor(x,y){
  const b=paper.getBoundingClientRect(),r=view.getBoundingClientRect();
  return {fx:b.width?clampUnit((r.left+view.clientLeft+x-b.left)/b.width):.5,
          fy:b.height?clampUnit((r.top+view.clientTop+y-b.top)/b.height):.5};
}
function restoreAnchor(a,x,y){
  const b=paper.getBoundingClientRect(),r=view.getBoundingClientRect();
  view.scrollLeft+=b.left+a.fx*b.width-(r.left+view.clientLeft+x);
  view.scrollTop+=b.top+a.fy*b.height-(r.top+view.clientTop+y);
}
fit=function(){
  if(!m||paper.hidden)return;
  const p=m.pages[n-1],c=getComputedStyle(view);
  // Measure a real CSS length, including clamp() and viewport-relative units.
  // The inset belongs to the scrollable stage, not the browser's scrollport.
  stage.style.padding='var(--page-inset)';
  const g=getComputedStyle(stage);
  const pl=parseFloat(g.paddingLeft)||0,pr=parseFloat(g.paddingRight)||0;
  const pt=parseFloat(g.paddingTop)||0,pb=parseFloat(g.paddingBottom)||0;
  const pw=Number(p.width)||img.naturalWidth,ph=Number(p.height)||img.naturalHeight;
  if(!(pw>0&&ph>0))return;
  const old=fitted;
  const same=old&&old.n===n&&old.mode===fitMode&&old.zoom===zoom;
  const resized=same&&(old.cw!==view.clientWidth||old.ch!==view.clientHeight||old.pl!==pl||old.pt!==pt);
  const a=resized?readAnchor(view.clientWidth/2,view.clientHeight/2):null;
  const wasCentered=resized&&Math.abs(a.fx-.5)<.025;
  stage.hidden=false;
  // Layout can change client dimensions when either scrollbar appears. Settle synchronously.
  let cw,ch,w,h,width,height,sw,sh;
  for(let i=0;i<4;i++){
    cw=view.clientWidth;ch=view.clientHeight;
    w=Math.max(1,Math.floor(cw-pl-pr));h=Math.max(1,Math.floor(ch-pt-pb));
    const base=fitMode==='height'?Math.min(w,h*pw/ph):Math.min(w,pw);
    width=Math.max(1,Math.round(base*zoom));height=Math.max(1,Math.round(width*ph/pw));
    sw=Math.max(cw,Math.ceil(width+pl+pr));sh=Math.max(ch,Math.ceil(height+pt+pb));
    stage.style.width=sw+'px';stage.style.height=sh+'px';
    paper.style.width=width+'px';paper.style.height=height+'px';
    img.style.width=width+'px';img.style.height=height+'px';
    img.style.minWidth=width+'px';img.style.maxWidth='none';img.style.aspectRatio='auto';
    if(view.clientWidth===cw&&view.clientHeight===ch)break;
  }
  fitted={n,mode:fitMode,zoom,cw:view.clientWidth,ch:view.clientHeight,pl,pt,sw,sh,width,height};
  if(a){
    restoreAnchor(a,view.clientWidth/2,view.clientHeight/2);
    if(wasCentered)centerPageHorizontal();
  }
  updateFitControl();
};
function zoomAt(value,x,y){
  if(!m||paper.hidden||!Number.isFinite(value))return;
  const centered=x===undefined||y===undefined;
  if(centered){x=view.clientWidth/2;y=view.clientHeight/2;}
  const a=readAnchor(x,y);
  if(centered)a.fx=.5;
  zoom=Math.max(.75,Math.min(5,value));
  fit();
  restoreAnchor(a,centered?view.clientWidth/2:x,centered?view.clientHeight/2:y);
  if(centered)centerPageHorizontal();
}
$('plus').onclick=()=>zoomAt(zoom*1.25);$('minus').onclick=()=>zoomAt(zoom/1.25);
$('fit').onclick=()=>{
  if(!m)return;
  if(Math.abs(zoom-1)<.001)fitMode=fitMode==='width'?'height':'width';
  zoom=1;fit();centerPageStart();updateFitControl();
};
$('quickSearch').onclick=()=>{panel.showModal();setTab('search');$('search').focus()};
uiProgress.oninput=()=>{scrubbing=true;hint.hidden=false;hint.textContent='Сторінка '+uiProgress.value+' / '+m.pages.length};
uiProgress.onchange=()=>{scrubbing=false;hint.hidden=true;show(Number(uiProgress.value))};
uiProgress.onblur=()=>{if(scrubbing){scrubbing=false;hint.hidden=true;uiProgress.value=n}};
$('page').addEventListener('focus',()=> $('page').select());
function reading(on){document.body.classList.toggle('reading',on);$('exitRead').hidden=!on;requestAnimationFrame(()=>{fit();if(!on)$('full').focus({preventScroll:true})})}
$('full').onclick=()=>reading(true);$('exitRead').onclick=()=>reading(false);
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!panel.open&&document.body.classList.contains('reading'))reading(false)});
view.addEventListener('click',e=>{const a=e.target.closest('#links a[href^="#p="]');if(a){jumps.push(n);if(jumps.length>50)jumps.shift()}},true);
$('backJump').onclick=()=>{if(jumps.length){const p=jumps.pop();panel.close();show(p)}};
const baseSetTab=setTab;setTab=function(t){baseSetTab(t);$('entries').scrollTop=0;$('backJump').disabled=!jumps.length};
const baseTheme=$('theme').onclick;$('theme').onclick=()=>{baseTheme();document.querySelector('meta[name=theme-color]').content=document.body.classList.contains('dark')?'#20262e':'#f9fafb'};
document.querySelector('meta[name=theme-color]').content=document.body.classList.contains('dark')?'#20262e':'#f9fafb';
controls();window.addEventListener('resize',()=>requestAnimationFrame(fit));

/* Reading-only presentation: suppress native image actions without blocking navigation. */
{
  const guardStyle=document.createElement('style');
  guardStyle.textContent=`
    #viewport,#paper,#sheet,#pageSurface,#entries{
      -webkit-touch-callout:none;-webkit-user-select:none;user-select:none;
      -webkit-user-drag:none;
    }
    #sheet{pointer-events:none}
    #paper.surface-ready #sheet{opacity:0}
    #pageSurface{position:absolute;inset:0;width:100%;height:100%;z-index:1;
      display:block;pointer-events:auto;touch-action:inherit;background:#fff;
      box-shadow:0 1px 12px #0002}
    #links{z-index:2}
    #search,#page{-webkit-user-select:text;user-select:text;-webkit-touch-callout:default}
  `;
  document.head.append(guardStyle);
  const surface=document.createElement('canvas');
  surface.id='pageSurface';
  surface.hidden=true;
  surface.setAttribute('aria-hidden','true');
  surface.setAttribute('draggable','false');
  paper.insertBefore(surface,$('links'));
  function clearSurface(){
    paper.classList.remove('surface-ready');
    surface.hidden=true;
  }
  function paintSurface(){
    if(!img.complete||!img.naturalWidth||!img.naturalHeight)return;
    try{
      surface.width=img.naturalWidth;
      surface.height=img.naturalHeight;
      const ctx=surface.getContext('2d',{alpha:false});
      if(!ctx)throw Error('canvas');
      ctx.drawImage(img,0,0);
      surface.hidden=false;
      paper.classList.add('surface-ready');
    }catch{clearSurface()}
  }
  // The original image remains as the layout/accessibility element; the visible surface is a canvas.
  img.addEventListener('load',paintSurface);
  img.addEventListener('error',clearSurface);
  new MutationObserver(()=>{clearSurface();if(img.complete)paintSurface()})
    .observe(img,{attributes:true,attributeFilter:['src']});
  if(img.complete)paintSurface();
  const editable=t=>t instanceof Element&&!!t.closest('input,textarea,[contenteditable="true"]');
  const suppress=e=>{if(!editable(e.target))e.preventDefault()};
  for(const type of ['contextmenu','dragstart','selectstart','copy','cut']){
    document.addEventListener(type,suppress,{capture:true});
  }
  document.addEventListener('keydown',e=>{
    if(!(e.ctrlKey||e.metaKey))return;
    const k=e.key.toLowerCase();
    if(k==='s'||k==='p'||(!editable(e.target)&&['c','x','a'].includes(k)))e.preventDefault();
  },true);
}

/* App interaction layer: one gesture recognizer, one page transition. */
{
  const motion=matchMedia('(prefers-reduced-motion: reduce)');
  let busy=false, lastVisible=0, animation=null;
    show=async function(p){
    if(!m||!Number.isFinite(Number(p)))return;
    const target=Math.max(1,Math.min(m.pages.length,Math.trunc(Number(p))));
    if(target===lastVisible&&!busy&&!paper.hidden){n=target;controls();return}
    const t=++seq;const previous=lastVisible;n=target;busy=true;
    view.classList.add('loading');view.setAttribute('aria-busy','true');
    $('links').replaceChildren();controls();save('page',n);
    history.replaceState(null,'','#p='+n);
    status.hidden=false;status.textContent='Завантаження сторінки '+target+'…';
    if(!paper.hidden)status.classList.add('floating');
    try{
      const src=await load(target);if(t!==seq)return;
      const pre=new Image();pre.src=src;
      if(typeof pre.decode==='function'){try{await pre.decode()}catch{if(!pre.complete||!pre.naturalWidth)throw Error('decode')}}
      else if(!pre.complete)await new Promise((resolve,reject)=>{pre.onload=resolve;pre.onerror=reject});
      if(t!==seq)return;
      img.src=src;
      if(typeof img.decode==='function'){try{await img.decode()}catch{if(!img.complete||!img.naturalWidth)throw Error('decode')}}
      if(t!==seq)return;
      paper.hidden=false;fit();img.alt='Сторінка '+target;
      centerPageStart();status.hidden=true;lastVisible=target;
      if(animation){animation.cancel();animation=null}
      if(!motion.matches&&typeof paper.animate==='function'){
        animation=paper.animate([{opacity:.88},{opacity:1}],{duration:170,easing:'cubic-bezier(.2,.75,.25,1)'});
      }
      links(target,t);trim(target);
      for(const i of [target-1,target+1])if(i>=1&&i<=m.pages.length)load(i).catch(()=>{});
    }catch{if(t===seq){paper.hidden=true;stage.hidden=true;fitted=null;status.hidden=false;status.textContent='Не вдалося завантажити сторінку. Натисніть для повтору.'}}
    finally{if(t===seq){busy=false;status.classList.remove('floating');view.classList.remove('loading');view.removeAttribute('aria-busy')}}
  };
  // Avoid retaining a document image through many page transitions; the core cache remains bounded.
  const touchPoints=e=>Array.from(e.touches).map(t=>({x:t.clientX,y:t.clientY}));
  const mid=(a,b)=>({x:(a.x+b.x)/2,y:(a.y+b.y)/2});
  const dist=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
  let gesture=null,lastTap=null,blockClickUntil=0;
  // Reset gesture state whenever a toolbar control changes the reading mode.
  for(const id of ['fit','plus','minus','prev','next','full','exitRead']){
    $(id).addEventListener('click',()=>{gesture=null;lastTap=null;blockClickUntil=0},true);
  }
  function tapZoom(x,y){
    const r=view.getBoundingClientRect();
    zoomAt(zoom>1.05?1:2,x-r.left,y-r.top);
  }
  function finishTap(g,t){
    if(g.link||Date.now()-g.at>450||Math.hypot(t.clientX-g.start.x,t.clientY-g.start.y)>12){lastTap=null;return false}
    const now=Date.now();
    if(lastTap&&now-lastTap.t<=420&&Math.hypot(t.clientX-lastTap.x,t.clientY-lastTap.y)<32){
      lastTap=null;blockClickUntil=performance.now()+450;tapZoom(t.clientX,t.clientY);return true;
    }
    lastTap={t:now,x:t.clientX,y:t.clientY};return false;
  }
  const canSwipe=()=>zoom<=1.01&&view.scrollWidth<=view.clientWidth+3;
  const linkTarget=e=>e.target instanceof Element&&!!e.target.closest('a,button,input');
  const stopOld=e=>e.stopImmediatePropagation();
  function applyPinch(a,b){
    if(!gesture||gesture.type!=='pinch')return;
    const center=mid(a,b);
    zoom=Math.max(.75,Math.min(5,gesture.z*dist(a,b)/gesture.distance));
    fit();
    const rect=paper.getBoundingClientRect();
    view.scrollLeft+=rect.left+gesture.fx*rect.width-center.x;
    view.scrollTop+=rect.top+gesture.fy*rect.height-center.y;
    gesture.lastPair=[a,b];
  }
  function startPinch(a,b){
    const center=mid(a,b),rect=paper.getBoundingClientRect();
    if(!rect.width||!rect.height)return;
    gesture={type:'pinch',z:zoom,distance:Math.max(1,dist(a,b)),fx:clampUnit((center.x-rect.left)/rect.width),fy:clampUnit((center.y-rect.top)/rect.height),lastPair:[a,b]};
    lastTap=null;
  }
  function touchStart(e){
    stopOld(e);if(!m||paper.hidden||busy){gesture=null;return}
    const p=touchPoints(e);
    if(p.length>=2){e.preventDefault();startPinch(p[0],p[1]);return}
    if(p.length===1){gesture={type:'undecided',start:p[0],last:p[0],at:Date.now(),link:linkTarget(e),swipe:canSwipe()};}
  }
  function touchMove(e){
    stopOld(e);if(!gesture||busy)return;
    const p=touchPoints(e);
    if(p.length>=2){e.preventDefault();if(gesture.type!=='pinch')startPinch(p[0],p[1]);applyPinch(p[0],p[1]);return}
    if(p.length!==1||gesture.type==='pinch')return;
    const pt=p[0],dx=pt.x-gesture.start.x,dy=pt.y-gesture.start.y;
    if(gesture.type==='undecided'&&Math.hypot(dx,dy)>9){
      gesture.type=gesture.swipe&&Math.abs(dx)>1.4*Math.abs(dy)?'swipe':'pan';
      lastTap=null;
    }
    if(gesture.type==='pan'||gesture.type==='swipe'){
      e.preventDefault();
      if(gesture.type==='pan'){view.scrollLeft-=pt.x-gesture.last.x;view.scrollTop-=pt.y-gesture.last.y;}
      gesture.last=pt;
    }
  }
  function touchEnd(e){
    stopOld(e);if(!gesture)return;
    const g=gesture, remaining=touchPoints(e);
    if(g.type==='pinch'){
      const ended=Array.from(e.changedTouches||[]).map(t=>({x:t.clientX,y:t.clientY}));
      if(remaining.length===0&&ended.length===2)applyPinch(ended[0],ended[1]);
      else if(remaining.length===1&&g.lastPair)applyPinch(g.lastPair[0],g.lastPair[1]);
      else if(g.lastPair)applyPinch(g.lastPair[0],g.lastPair[1]);
    }
    if(remaining.length>=2){startPinch(remaining[0],remaining[1]);return}
    if(remaining.length===1){gesture={type:'pan',start:remaining[0],last:remaining[0],at:Date.now(),swipe:false,link:false};blockClickUntil=performance.now()+350;return}
    gesture=null;
    const t=e.changedTouches[0];if(!t)return;
    if(g.type==='swipe'){
      e.preventDefault();blockClickUntil=performance.now()+350;
      const dx=t.clientX-g.start.x,dy=t.clientY-g.start.y;
      if(Math.abs(dx)>Math.min(85,view.clientWidth*.19)&&Math.abs(dx)>1.4*Math.abs(dy))show(n+(dx<0?1:-1));
    }else if(g.type==='pan'||g.type==='pinch'){
      e.preventDefault();blockClickUntil=performance.now()+350;
    }else if(g.type==='undecided'){
      if(finishTap(g,t))e.preventDefault();
    }else lastTap=null;
  }
  function touchCancel(e){stopOld(e);gesture=null;lastTap=null;blockClickUntil=performance.now()+350;}
  const opts={capture:true,passive:false};
  view.addEventListener('touchstart',touchStart,opts);
  view.addEventListener('touchmove',touchMove,opts);
  view.addEventListener('touchend',touchEnd,opts);
  view.addEventListener('touchcancel',touchCancel,opts);
  view.addEventListener('click',e=>{if(busy||performance.now()<blockClickUntil){e.preventDefault();e.stopImmediatePropagation()}},true);
  view.addEventListener('dblclick',e=>{if(busy||linkTarget(e)||performance.now()<blockClickUntil)return;tapZoom(e.clientX,e.clientY)});
  view.addEventListener('gesturestart',e=>e.preventDefault(),{passive:false});
  view.addEventListener('gesturechange',e=>e.preventDefault(),{passive:false});
  // Browser back/escape closes the dialog; input interaction remains native.
  panel.addEventListener('click',e=>{if(e.target===panel){const r=panel.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)panel.close()}});
  if(typeof ResizeObserver==='function'){const ro=new ResizeObserver(()=>requestAnimationFrame(fit));ro.observe(view)}
}

/* Desktop and hybrid-device interaction. Touch remains on the tested recognizer. */
{
  let drag=null, suppressMouseClick=0;
  const isBusy=()=>view.hasAttribute('aria-busy');
  const interactive=t=>t instanceof Element && !!t.closest('a,button,input,textarea,select,[contenteditable="true"]');
  const pannable=()=>view.scrollWidth>view.clientWidth+2||view.scrollHeight>view.clientHeight+2;
  const refreshPan=()=>view.classList.toggle('can-pan',pannable());
  if(typeof ResizeObserver==='function'){const r=new ResizeObserver(refreshPan);r.observe(view);r.observe(paper);}
  view.addEventListener('pointerdown',e=>{
    if(e.pointerType!=='mouse'||e.button!==0||interactive(e.target)||!m||isBusy()||paper.hidden||!pannable())return;
    drag={id:e.pointerId,x:e.clientX,y:e.clientY,left:view.scrollLeft,top:view.scrollTop,moved:false};
  });
  view.addEventListener('pointermove',e=>{
    if(!drag||drag.id!==e.pointerId)return;
    if(!(e.buttons&1)){endDrag(e);return;}
    const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
    if(!drag.moved&&Math.hypot(dx,dy)<5)return;
    if(!drag.moved){drag.moved=true;view.setPointerCapture(e.pointerId);view.classList.add('dragging');}
    view.scrollLeft=drag.left-dx;view.scrollTop=drag.top-dy;e.preventDefault();
  });
  function endDrag(e){
    if(!drag||drag.id!==e.pointerId)return;
    if(drag.moved)suppressMouseClick=performance.now()+300;
    drag=null;view.classList.remove('dragging');
    if(view.hasPointerCapture(e.pointerId))view.releasePointerCapture(e.pointerId);
  }
  for(const type of ['pointerup','pointercancel','lostpointercapture'])view.addEventListener(type,endDrag);
  view.addEventListener('pointerleave',e=>{if(drag&&!drag.moved)endDrag(e)});
  view.addEventListener('click',e=>{if(performance.now()<suppressMouseClick){e.preventDefault();e.stopImmediatePropagation();}},true);
  view.addEventListener('wheel',e=>{
    if(!e.ctrlKey||!m||isBusy()||paper.hidden)return;
    e.preventDefault();
    const r=view.getBoundingClientRect();
    const delta=e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?view.clientHeight:1);
    zoomAt(zoom*Math.exp(-Math.max(-200,Math.min(200,delta))*.005),e.clientX-r.left,e.clientY-r.top);
  },{passive:false});
  document.addEventListener('keydown',e=>{
    if(e.defaultPrevented||!m||panel.open||$('viewSettings').open||(e.target instanceof Element&&!!e.target.closest('input,textarea,select,[contenteditable="true"]'))||e.ctrlKey||e.metaKey||e.altKey||e.isComposing)return;
    const k=e.key;
    let action=null;
    if(k==='+'||k==='=')action=()=>zoomAt(zoom*1.25);
    else if(k==='-'||k==='−')action=()=>zoomAt(zoom/1.25);
    else if(k==='0')action=()=>{zoom=1;fit();centerPageStart()};
    else if(k==='f'||k==='F')action=()=>reading(!document.body.classList.contains('reading'));
    else if(k==='PageDown'||k==='PageUp')action=()=>show(n+(k==='PageDown'?1:-1));
    else if(k==='ArrowLeft'||k==='ArrowRight'){
      const dx=k==='ArrowRight'?1:-1;
      action=()=>{if(view.scrollWidth>view.clientWidth+3)view.scrollLeft+=dx*Math.max(40,view.clientWidth*.15);else show(n+dx)};
    }
    else if(k==='ArrowUp'||k==='ArrowDown')action=()=>{view.scrollTop+=(k==='ArrowDown'?1:-1)*Math.max(40,view.clientHeight*.15)};
    if(action){e.preventDefault();e.stopImmediatePropagation();action();}
  },true);
  $('status').addEventListener('click',()=>{if(!isBusy()&&m&&paper.hidden)show(n)});
}

/* Display adjustments: reversible rendering filters only, independent of book assets. */
{
  const dialog=$('viewSettings'), opener=$('viewSettingsOpen'), close=$('viewSettingsClose');
  const group=$('zoomControls'), dock=$('zoomDock'), bar=document.querySelector('.toolbar');
  const compact=matchMedia('(max-width:600px)');
  const defaults={brightness:100,contrast:100,sharpness:0,saturation:100,warmth:0};
  const presets={
    original:{...defaults},
    text:{...defaults,contrast:115,sharpness:20},
    warm:{...defaults,brightness:95,warmth:25},
    mono:{...defaults,saturation:0}
  };
  const key='ao-reader-display-v1';
  const fields=Object.keys(defaults);
  let values={...defaults};
  function clampField(name,number){
    const input=$('adjust-'+name);
    const v=Number(number);
    return Number.isFinite(v)?Math.min(Number(input.max),Math.max(Number(input.min),v)):defaults[name];
  }
  try{
    const saved=JSON.parse(localStorage.getItem(key)||'null');
    if(saved&&typeof saved==='object')for(const name of fields)if(typeof saved[name]==='number')values[name]=clampField(name,saved[name]);
  }catch{}
  function applyDisplay(persist=false){
    const parts=[];
    const amount=values.sharpness/100;
    const side=-amount,center=1+4*amount;
    $('ao-sharp-kernel').setAttribute('kernelMatrix',[0,side,0,side,center,side,0,side,0].join(' '));
    if(amount)parts.push('url("#ao-sharpen")');
    if(values.brightness!==100)parts.push('brightness('+values.brightness+'%)');
    if(values.contrast!==100)parts.push('contrast('+values.contrast+'%)');
    if(values.saturation!==100)parts.push('saturate('+values.saturation+'%)');
    if(values.warmth)parts.push('sepia('+values.warmth+'%)');
    paper.style.setProperty('--ao-display-filter',parts.join(' ')||'none');
    for(const name of fields){
      const input=$('adjust-'+name);
      input.value=String(values[name]);$('value-'+name).textContent=values[name]+'%';
    }
    for(const b of dialog.querySelectorAll('[data-preset]')){
      const match=fields.every(name=>values[name]===presets[b.dataset.preset][name]);
      b.setAttribute('aria-pressed',String(match));
    }
    if(persist){try{localStorage.setItem(key,JSON.stringify(values))}catch{}}
  }
  for(const name of fields){
    $('adjust-'+name).addEventListener('input',e=>{
      values[name]=clampField(name,e.target.value);
      applyDisplay(true);
    });
  }
  for(const b of dialog.querySelectorAll('[data-preset]'))b.addEventListener('click',()=>{
    values={...presets[b.dataset.preset]};applyDisplay(true);
  });
  $('resetDisplay').addEventListener('click',()=>{values={...defaults};applyDisplay(true)});
  function layoutZoom(){
    if(compact.matches){dock.append(group);$('settingsZoom').hidden=false;}
    else{bar.insertBefore(group,bar.querySelector('.mark-group'));$('settingsZoom').hidden=true;}
  }
  layoutZoom();
  if(compact.addEventListener)compact.addEventListener('change',layoutZoom);
  else compact.addListener(layoutZoom);

  // Some engines restore the scroll position saved by showModal() on close,
  // undoing a zoom performed while the modal was open. Preserve the new
  // reading coordinates independently of dialog focus restoration.
  let readingPosition=null, centerAfterClose=false, session=0;
  function rememberPosition(center=false){
    readingPosition={left:view.scrollLeft,top:view.scrollTop,page:n,zoom};
    centerAfterClose=center;
  }
  function restorePosition(position,center){
    if(!position||position.page!==n||position.zoom!==zoom||paper.hidden)return;
    view.scrollLeft=position.left;
    view.scrollTop=position.top;
    if(center)centerPageHorizontal();
  }
  for(const id of ['minus','plus','fit']){
    $(id).addEventListener('click',()=>{
      if(dialog.open)rememberPosition(true);
    });
  }
  opener.setAttribute('aria-expanded','false');
  opener.addEventListener('click',()=>{
    if(dialog.open)return;
    session++;
    rememberPosition();
    dialog.showModal();opener.setAttribute('aria-expanded','true');close.focus({preventScroll:true});
    restorePosition(readingPosition,false);
  });
  function finishSettings(){
    if(!dialog.open)return;
    const position=readingPosition,center=centerAfterClose;
    dialog.close();
    restorePosition(position,center);
  }
  close.addEventListener('click',finishSettings);
  dialog.addEventListener('cancel',e=>{e.preventDefault();finishSettings()});
  dialog.addEventListener('close',()=>{
    if(dialog.open)return;
    const position=readingPosition,center=centerAfterClose,token=session;
    opener.setAttribute('aria-expanded','false');
    opener.focus({preventScroll:true});
    restorePosition(position,center);
    requestAnimationFrame(()=>{
      if(token===session&&!dialog.open)restorePosition(position,center);
    });
  });
  dialog.addEventListener('click',e=>{
    if(e.target!==dialog)return;
    const r=dialog.getBoundingClientRect();
    if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)finishSettings();
  });
  applyDisplay();
}

/* Hierarchical TOC. The source manifest remains unchanged. */
{
  const list=$('entries'), input=$('search'), tools=$('tocTools'), locationBox=$('tocLocation');
  let source=null,nodes=[],roots=[],expanded=new Set(),current=null,query='',limit=100,active=false,hasOpened=false;
  const norm=s=>String(s??'').normalize('NFC').toLocaleLowerCase('uk').replace(/[’‘`ʼ]/g,"'").replace(/\s+/g,' ').trim();
  function normalizeEntry(raw,i){
    let title,page,level;
    if(Array.isArray(raw)){
      title=raw.find(v=>typeof v==='string'&&v.trim()&&!/^\d+$/.test(v));
      const nums=raw.filter(v=>typeof v==='number'||typeof v==='string'&&/^\d+$/.test(v)).map(Number);
      // Typical outline tuples: [depth,title,page] or [title,page,depth].
      if(typeof raw[0]==='number'&&typeof raw[1]==='string'){level=Number(raw[0]);page=Number(raw[2]);}
      else{page=nums[0];level=nums[1];}
    }else if(raw&&typeof raw==='object'){
      title=raw.title??raw.text??raw.label??raw.name??raw.t??raw.heading;
      page=raw.page??raw.p??raw.n??raw.pageNumber??raw.page_number??raw.target;
      level=raw.level??raw.depth??raw.l??raw.indent??raw.d;
      if(page&&typeof page==='object')page=page.page??page.p??page.n;
    }
    title=String(title??'').trim();page=Number(page);
    if(!title||!Number.isInteger(page)||page<1||page>m.pages.length)throw Error('Unexpected TOC record '+i+': '+JSON.stringify(raw).slice(0,200));
    const d=level==null||level===''?null:Number(level);
    return {id:i,title,page,level:Number.isFinite(d)?d:null,depth:0,parent:null,children:[],key:norm(title)};
  }
  function ensureTree(){
    if(!m||!Array.isArray(m.toc))return false;
    if(source===m.toc)return nodes.length>0;
    source=m.toc;expanded.clear();hasOpened=false;
    try{
      nodes=source.map(normalizeEntry);
      const levels=nodes.map(x=>x.level).filter(x=>x!==null);
      const explicit=levels.length===nodes.length&&new Set(levels).size>1;
      const stack=[];roots=[];
      for(const node of nodes){
        let d=node.level;
        if(!explicit){
          // Fallback only when the source has no useful outline depth.
          if(/^частина\s+\d+/i.test(node.title))d=0;
          else if(/^\d+\.\d+(?:\.\d+)*\s/.test(node.title))d=node.title.match(/^\d+(?:\.\d+)*/)[0].split('.').length-1;
          else d=stack.length?Math.min(stack.length,3):0;
          if(/^\d+\.\s/.test(node.title))d=stack.findLastIndex(x=>/^\d+\.\d+/.test(x.title))+1;
        }
        while(stack.length&&stack[stack.length-1].level>=d)stack.pop();
        node.level=d;node.parent=stack.at(-1)||null;node.depth=node.parent?node.parent.depth+1:0;
        (node.parent?node.parent.children:roots).push(node);stack.push(node);
      }
      if(!roots.length||!nodes.some(x=>x.children.length))throw Error('No hierarchical TOC detected');
      return true;
    }catch(e){console.error('TOC hierarchy',e);nodes=[];roots=[];return false;}
  }
  function ancestors(node){const arr=[];for(let x=node?.parent;x;x=x.parent)arr.unshift(x);return arr}
  function findCurrent(){
    let best=null;
    for(const x of nodes)if(x.page<=n&&(!best||x.page>best.page||x.page===best.page&&x.depth>=best.depth))best=x;
    return best;
  }
  function currentPath(){
    current=findCurrent();
    locationBox.replaceChildren();
    const title=document.createElement('strong');title.textContent='Стор. '+n;
    locationBox.append(title,document.createTextNode(current?' · '+[...ancestors(current),current].map(x=>x.title).join(' / '):' · Початок книги'));
  }
  function expandCurrent(){currentPath();for(const a of ancestors(current))expanded.add(a.id)}
  function scrollCurrent(){
    requestAnimationFrame(()=>list.querySelector('[data-current="true"]')?.scrollIntoView({block:'nearest',inline:'nearest'}));
  }
  function jump(node){
    if(n!==node.page){jumps.push(n);if(jumps.length>50)jumps.shift()}
    panel.close();show(node.page);
  }
  const arrow=()=>{const s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('viewBox','0 0 24 24');s.setAttribute('aria-hidden','true');const p=document.createElementNS(s.namespaceURI,'path');p.setAttribute('d','m9 5 7 7-7 7');s.append(p);return s};
  function rowFor(node,flat){
    const row=document.createElement('div');row.className='toc-node';row.dataset.depth=String(flat?0:node.depth);row.dataset.node=String(node.id);row.style.setProperty('--depth',flat?'0':String(node.depth));
    if(node===current)row.dataset.current='true';
    if(ancestors(current).includes(node))row.dataset.ancestor='true';
    if(!flat&&node.children.length){
      const toggle=document.createElement('button');toggle.type='button';toggle.className='toc-toggle';toggle.setAttribute('aria-expanded',String(expanded.has(node.id)));toggle.setAttribute('aria-label',(expanded.has(node.id)?'Згорнути: ':'Розгорнути: ')+node.title);toggle.append(arrow());
      toggle.onclick=()=>{const old=list.scrollTop;if(expanded.has(node.id))expanded.delete(node.id);else expanded.add(node.id);render();list.scrollTop=old;list.querySelector('[data-node="'+node.id+'"] .toc-toggle')?.focus({preventScroll:true})};row.append(toggle);
    }else if(!flat){const spacer=document.createElement('span');spacer.className='toc-spacer';spacer.setAttribute('aria-hidden','true');row.append(spacer)}
    const go=document.createElement('button');go.type='button';go.className='toc-go';go.setAttribute('aria-label',node.title+', сторінка '+node.page);
    if(node===current)go.setAttribute('aria-current','location');
    const labels=document.createElement('span');labels.className='toc-go-label';const title=document.createElement('span');title.className='toc-go-title';title.textContent=node.title;labels.append(title);
    if(flat&&node.parent){const ctx=document.createElement('span');ctx.className='toc-go-context';ctx.textContent=ancestors(node).map(x=>x.title).join(' › ');labels.append(ctx)}
    const p=document.createElement('span');p.className='toc-page';p.textContent=String(node.page);go.append(labels,p);go.onclick=()=>jump(node);row.append(go);return row;
  }
  function render(){
    if(!active||!nodes.length)return;
    currentPath();
    const tree=document.createElement('div');tree.className='toc-tree';
    if(query){
      const words=norm(query).split(' ').filter(Boolean);
      const matches=nodes.filter(x=>words.every(w=>x.key.includes(w))||norm(x.page)===norm(query));
      for(const node of matches.slice(0,limit))tree.append(rowFor(node,true));
      $('note').textContent='Знайдено: '+matches.length+' із '+nodes.length;
      if(!matches.length){const e=document.createElement('div');e.className='toc-empty';e.textContent='Нічого не знайдено. Спробуйте інший запит.';tree.append(e)}
      if(matches.length>limit){const more=document.createElement('button');more.type='button';more.className='toc-more';more.textContent='Показати ще '+Math.min(100,matches.length-limit);more.onclick=()=>{const y=list.scrollTop;limit+=100;render();list.scrollTop=y};tree.append(more)}
    }else{
      function visit(x){tree.append(rowFor(x,false));if(expanded.has(x.id))for(const c of x.children)visit(c)}
      for(const x of roots)visit(x);
      $('note').textContent=nodes.length+' пунктів змісту · '+roots.length+' основних розділів';
    }
    list.replaceChildren(tree);
    tools.hidden=false;locationBox.hidden=false;
  }
  function activate(locate=false){
    if(!ensureTree()){active=false;tools.hidden=true;locationBox.hidden=true;return}
    active=true;query=input.value.trim();limit=100;
    if(locate||!hasOpened){query='';input.value='';expandCurrent();hasOpened=true}
    render();
    if(locate)scrollCurrent();
  }
  const oldSetTab=setTab;
  setTab=function(t){
    active=false;tools.hidden=true;locationBox.hidden=true;
    oldSetTab(t);
    if(t==='toc')activate(false);
  };
  function onTocInput(e){
    if(!active||$('tabToc').getAttribute('aria-pressed')!=='true')return;
    e.stopImmediatePropagation();query=input.value.trim();limit=100;render();list.scrollTop=0;
  }
  input.addEventListener('input',onTocInput,true);
  $('searchForm').addEventListener('submit',e=>{if(active&&$('tabToc').getAttribute('aria-pressed')==='true'){e.preventDefault();e.stopImmediatePropagation();query=input.value.trim();limit=100;render()}},true);
  $('tocLocate').onclick=()=>{if(!active)return;query='';input.value='';expandCurrent();render();scrollCurrent()};
  $('tocCollapse').onclick=()=>{if(!active)return;query='';input.value='';expanded.clear();render();list.scrollTop=0};
  // The existing core can open the last-used tab. Respect that choice.
  $('toc').addEventListener('click',()=>{if($('tabToc').getAttribute('aria-pressed')==='true')activate(true)});
  $('tabToc').addEventListener('click',()=>{if($('tabToc').getAttribute('aria-pressed')==='true'&&!active)activate(false)});
  // Some core paths refresh the flat contents after a delayed fetch. Reapply only
  // when the active TOC is replaced; don't observe our own tree updates recursively.
  new MutationObserver(()=>{
    if(active&&$('tabToc').getAttribute('aria-pressed')==='true'&&!list.querySelector('.toc-tree'))render();
  }).observe(list,{childList:true});
}
