// Shared touch recognizer. Apply the newest position only once per display frame.
const pts=e=>Array.from(e.touches,t=>({x:t.clientX,y:t.clientY}));
const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
const center=(a,b)=>({x:(a.x+b.x)/2,y:(a.y+b.y)/2});
const linkTarget=e=>!!e.target.closest('a,button,input,#status');
const clock=()=>performance.now();
let g=null,lastTap=null,blocked=0,frame=0,coast=0,zoomFrame=0,clickTimer=0;
function stopKinetics(){
  cancelAnimationFrame(coast);cancelAnimationFrame(zoomFrame);
  cancelAnimationFrame(frame);frame=coast=zoomFrame=0;
  clearTimeout(clickTimer);
}
function resetMotion(){
  stopKinetics();g=lastTap=null;paper.style.translate='';
}
function settle(){
  const from=paper.style.translate;
  paper.style.translate='';
  if(from&&!motion.matches)paper.animate([{translate:from},{translate:'0px'}],{duration:165,easing:'ease-out'});
}
function tapZoom(x,y){
  resetMotion();
  const r=view.getBoundingClientRect(),sx=x-r.left,sy=y-r.top;
  const from=zoom,to=zoom>1.05?1:2;
  const anchor=readAnchor(sx,sy),start=clock();
  function tick(now){
    const t=motion.matches?1:Math.min(1,Math.max(0,(now-start)/190));
    zoom=from+(to-from)*(1-(1-t)**3);
    fit();restoreAnchor(anchor,sx,sy);
    if(t<1)zoomFrame=requestAnimationFrame(tick);
    else {zoomFrame=0;if(to===1)centerPageHorizontal()}
  }
  tick(start);
}
function pinch(a,b){
  const c=center(a,b),r=view.getBoundingClientRect();
  settle();lastTap=null;
  g={type:'pinch',pair:[a,b],dist:Math.max(8,distance(a,b)),startZoom:zoom,
     anchor:readAnchor(c.x-r.left,c.y-r.top)};
}
function renderMove(){
  frame=0;
  if(!g||busy)return;
  if(g.type==='pinch'){
    const [a,b]=g.pair,c=center(a,b),r=view.getBoundingClientRect();
    zoom=Math.max(.75,Math.min(5,g.startZoom*distance(a,b)/g.dist));
    fit();restoreAnchor(g.anchor,c.x-r.left,c.y-r.top);
  }else if(g.type==='pan'){
    view.scrollLeft=g.left+g.origin.x-g.last.x;
    view.scrollTop=g.top+g.origin.y-g.last.y;
  }else if(g.type==='swipe'&&!motion.matches){
    const d=g.last.x-g.origin.x;
    const edge=d>0?n===1:n===m.pages.length;
    paper.style.translate=(edge?10:48)*Math.tanh(d/140)+'px';
  }
}
function flush(){
  if(frame){cancelAnimationFrame(frame);renderMove()}
}
function drift(end){
  if(motion.matches||clock()-end.time>90)return;
  let vx=end.vx,vy=end.vy,at=clock();
  function step(now){
    const dt=Math.min(34,now-at);at=now;
    const decay=Math.exp(-dt/185);
    vx*=decay;vy*=decay;
    const x=view.scrollLeft,y=view.scrollTop;
    view.scrollLeft=x-vx*dt;view.scrollTop=y-vy*dt;
    if((x!==view.scrollLeft||y!==view.scrollTop)&&Math.hypot(vx,vy)>.04)coast=requestAnimationFrame(step);
    else coast=0;
  }
  if(Math.hypot(vx,vy)>.12)coast=requestAnimationFrame(step);
}
function single(pt,type,link=false){
  return {type,origin:pt,last:pt,time:clock(),start:clock(),vx:0,vy:0,link,
    left:view.scrollLeft,top:view.scrollTop,swipe:zoom<=1.01&&view.scrollWidth<=view.clientWidth+3};
}
function startTouch(e){
  e.stopImmediatePropagation();
  flush();stopKinetics();
  if(!m||busy||paper.hidden){g=null;return}
  const p=pts(e);
  if(p.length>=2){e.preventDefault();pinch(...p)}
  else if(p.length===1)g=single(p[0],'pending',linkTarget(e));
}
function moveTouch(e){
  e.stopImmediatePropagation();
  if(!g||busy)return;
  const p=pts(e);
  if(p.length>=2){
    if(g.type!=='pinch')pinch(...p);
    g.pair=p;
  }else if(p.length===1&&g.type!=='pinch'){
    const pt=p[0],dx=pt.x-g.origin.x,dy=pt.y-g.origin.y;
    if(g.type==='pending'){
      if(Math.hypot(dx,dy)<8)return;
      g.type=g.swipe&&Math.abs(dx)>1.45*Math.abs(dy)?'swipe':'pan';
      lastTap=null;
    }
    const now=clock(),dt=Math.max(6,now-g.time);
    const v=(prev,d)=>.4*prev+.6*Math.max(-2.6,Math.min(2.6,d/dt));
    g.vx=v(g.vx,pt.x-g.last.x);g.vy=v(g.vy,pt.y-g.last.y);
    g.last=pt;g.time=now;
  }else return;
  e.preventDefault();hideBars();
  if(!frame)frame=requestAnimationFrame(renderMove);
}
function endTouch(e){
  e.stopImmediatePropagation();
  if(!g)return;
  flush();
  const end=g,p=pts(e),t=e.changedTouches[0];
  if(p.length>=2){pinch(...p);return}
  if(p.length===1){g=single(p[0],'pan');blocked=clock()+300;return}
  g=null;
  if(end.type==='pending'){
    if(end.link||!t||clock()-end.start>400){lastTap=null;blocked=0;return}
    e.preventDefault();blocked=clock()+420;
    const point={x:t.clientX,y:t.clientY,at:clock()};
    if(lastTap&&point.at-lastTap.at<315&&distance(lastTap,point)<34){
      clearTimeout(clickTimer);lastTap=null;hideBars();tapZoom(point.x,point.y)
    }else{
      lastTap=point;clickTimer=setTimeout(()=>{lastTap=null;toggleBars()},315)
    }
    return;
  }
  e.preventDefault();blocked=clock()+320;
  if(end.type==='swipe'){
    const dx=t.clientX-end.origin.x,dy=t.clientY-end.origin.y;
    const flick=Math.abs(dx)>36&&Math.abs(dx)/Math.max(1,clock()-end.start)>.55;
    const change=(flick||Math.abs(dx)>Math.min(95,view.clientWidth*.18))&&Math.abs(dx)>1.45*Math.abs(dy);
    const target=n+(dx<0?1:-1);
    settle();if(change&&target>=1&&target<=m.pages.length)show(target);
  }else if(end.type==='pan')drift(end);
  else if(end.type==='pinch'&&Math.abs(zoom-1)<.04){zoom=1;fit();centerPageHorizontal()}
}
const opts={capture:true,passive:false};
view.addEventListener('touchstart',startTouch,opts);
view.addEventListener('touchmove',moveTouch,opts);
view.addEventListener('touchend',endTouch,opts);
view.addEventListener('touchcancel',e=>{e.stopImmediatePropagation();settle();resetMotion();blocked=clock()+300},opts);
view.addEventListener('click',e=>{
  if(busy||clock()<blocked){e.preventDefault();e.stopImmediatePropagation()}
},true);
view.addEventListener('click',e=>{
  if(linkTarget(e)||e.detail!==1||e.defaultPrevented)return;
  clearTimeout(clickTimer);clickTimer=setTimeout(toggleBars,270)
});
view.addEventListener('dblclick',e=>{
  if(busy||linkTarget(e)||clock()<blocked)return;
  clearTimeout(clickTimer);tapZoom(e.clientX,e.clientY)
});
for(const k of ['gesturestart','gesturechange'])view.addEventListener(k,e=>e.preventDefault(),{passive:false});
document.addEventListener('pointerdown',e=>{if(!view.contains(e.target))resetMotion()},true);
window.addEventListener('blur',resetMotion);

