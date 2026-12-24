// Stable scroll geometry: only opacity and translation change during auto-hide.
const bars=[document.querySelector('header'),document.querySelector('footer')];
const pageBody=document.body;
let idleTimer,mouseStart;
function revealBars(){
  clearTimeout(idleTimer);
  pageBody.classList.remove('quiet');
  for(const b of bars)b.inert=false;
}
function hideBars(){
  if(pageBody.classList.contains('quiet')||pageBody.classList.contains('reading')||
     document.querySelector('dialog[open]')||scrubbing||!m||paper.hidden)return;
  if(document.activeElement?.matches('input:focus'))document.activeElement.blur();
  pageBody.classList.add('quiet');
  for(const b of bars)b.inert=true;
}
function toggleBars(){
  if(pageBody.classList.contains('reading')){reading(false);return}
  if(pageBody.classList.contains('quiet'))revealBars();
  else hideBars();
}
function waitForReading(){
  clearTimeout(idleTimer);
  if(!matchMedia('(pointer:coarse)').matches)return;
  idleTimer=setTimeout(()=>{
    if(!document.activeElement?.matches('input,button:focus-visible')&&!view.hasAttribute('aria-busy'))hideBars()
  },6000);
}
function measureBars(){
  if(pageBody.classList.contains('reading'))return;
  for(const [i,key] of ['--head','--foot'].entries())
    document.documentElement.style.setProperty(key,bars[i].offsetHeight+'px');
  fit();
}
measureBars();
if(window.ResizeObserver){
  const watch=new ResizeObserver(measureBars);
  for(const b of bars)watch.observe(b);
}
window.addEventListener('resize',measureBars);
for(const bar of bars){
  bar.addEventListener('pointerdown',()=>clearTimeout(idleTimer));
  bar.addEventListener('pointerup',waitForReading);
}
for(const dialog of document.querySelectorAll('dialog')){
  dialog.addEventListener('close',()=>{revealBars();waitForReading()});
}
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'||e.key==='Tab'||e.key==='/')revealBars();
  if(!document.querySelector('dialog[open]')&&!e.target.matches('input')&&['ArrowDown','ArrowLeft','ArrowRight','PageDown','PageUp'].includes(e.key))hideBars();
},true);
view.addEventListener('pointerdown',e=>{
  clearTimeout(idleTimer);mouseStart=e.pointerType==='mouse'?{x:e.clientX,y:e.clientY}:null;
},{passive:true});
document.addEventListener('pointermove',e=>{
  if(e.pointerType!=='mouse')return;
  if(e.buttons&&mouseStart&&Math.hypot(e.clientX-mouseStart.x,e.clientY-mouseStart.y)>6)hideBars();
  else if(!e.buttons&&(e.clientY<52||e.clientY>innerHeight-56))revealBars();
},{passive:true});
document.addEventListener('pointerup',()=>{mouseStart=null},{passive:true});
view.addEventListener('wheel',e=>{
  if(e.ctrlKey||e.deltaY>1)hideBars();
  else if(e.deltaY< -2&&view.scrollTop<40)revealBars()
},{passive:true});
view.addEventListener('click',e=>{if(e.target.closest('a'))revealBars()},true);
const themeIcon=()=>{
  const dark=pageBody.classList.contains('dark');
  const icon=dark?'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/>':'<path d="M20.6 14A9 9 0 0 1 10 3.4 9 9 0 1 0 20.6 14Z"/>';
  $('i-theme').innerHTML=icon;
  document.querySelector('meta[name=theme-color]').content=dark?'#0d1923':'#e5edf0';
};
$('theme').addEventListener('click',themeIcon);themeIcon();
$('i-prev').innerHTML='<path d="M19 12H5m6-6-6 6 6 6"/>';
$('i-next').innerHTML='<path d="M5 12h14m-6-6 6 6-6 6"/>';
$('i-back').innerHTML='<path d="M9 5 3 11l6 6M3 11h11a6 6 0 0 1 6 6v2"/>';
$('i-page').innerHTML='<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6m-6 4h6m-6 4h4"/>';
$('i-fit').innerHTML='<path d="M3 5v14M21 5v14M6 12h12M9 9l-3 3 3 3m6-6 3 3-3 3"/>';
$('i-search').innerHTML='<circle cx="10.5" cy="10.5" r="7.25"/><path d="m16 16 5 5"/>';
$('i-full').innerHTML='<path d="M9 4H6a2 2 0 0 0-2 2v3m11-5h3a2 2 0 0 1 2 2v3M4 15v3a2 2 0 0 0 2 2h3m6 0h3a2 2 0 0 0 2-2v-3"/>';
$('viewSettings').querySelector('.settings-content').insertAdjacentHTML('beforeend',
 '<details id="guide"><summary>Жести й клавіші</summary><p>Торкніться сторінки, щоб сховати або повернути панелі. Двічі торкніться потрібного фрагмента, щоб збільшити його або відновити масштаб.</p><p>Гортайте одним пальцем ліворуч або праворуч. На збільшеній сторінці один палець пересуває зображення, а два змінюють масштаб.</p><p>На комп’ютері підведіть курсор до верхнього або нижнього краю, щоб повернути панелі. Клавіші ← → гортають сторінки, + і − змінюють масштаб, 0 скидає його, F вмикає режим читання, / відкриває пошук.</p></details>');
waitForReading();
// Trackpads produce multiple momentum events per gesture. Turn at most once.
let trackTime=-Infinity,trackDistance=0,turned=false,wheelDelta=0,wheelPoint,wheelFrame=0;
view.addEventListener('wheel',e=>{
  if(e.ctrlKey||e.metaKey||e.shiftKey||zoom>1.01||view.scrollWidth>view.clientWidth+3||
     Math.abs(e.deltaX)<=1.7*Math.abs(e.deltaY)||!m)return;
  if(e.cancelable)e.preventDefault();
  const now=performance.now();
  if(now-trackTime>210){turned=false;trackDistance=0}
  trackTime=now;
  if(turned||view.hasAttribute('aria-busy'))return;
  trackDistance+=e.deltaX*(e.deltaMode===1?16:e.deltaMode===2?view.clientWidth:1);
  if(Math.abs(trackDistance)<Math.min(105,view.clientWidth*.16))return;
  turned=true;const target=n+Math.sign(trackDistance);
  if(target>=1&&target<=m.pages.length){hideBars();show(target)}
},{passive:false});
function wheelZoom(delta,x,y){
  wheelDelta+=delta;wheelPoint={x,y};
  if(!wheelFrame)wheelFrame=requestAnimationFrame(()=>{
    wheelFrame=0;
    if(!view.hasAttribute('aria-busy'))zoomAt(zoom*Math.exp(-Math.max(-200,Math.min(200,wheelDelta))*.005),wheelPoint.x,wheelPoint.y);
    wheelDelta=0;
  })
}

