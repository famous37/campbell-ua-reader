'use strict';
function pageName(i){
 const label=m.pages[i-1].label;
 return ({Cover:'Обкладинка',Blank:'Вступ'})[label]||'с. '+label;
}
function sectionName(i){
 let title='Обкладинка';
 for(const t of m.toc)if(t.level===1&&t.page<=i)title=t.title;
 return title;
}
function excerpt(text,q){
 const i=Math.max(0,norm(text).indexOf(q)),a=Math.max(0,i-45),b=i+q.length+68;
 return (a?'…':'')+text.slice(a,b)+(b<text.length?'…':'');
}
function rememberJump(p){
 if(p===n)return;
 jumps.push(n);
 if(jumps.length>50)jumps.shift();
}
function paintTrack(p){
 uiProgress.style.setProperty('--pos',100*(p-1)/(m.pages.length-1)+'%');
 uiProgress.setAttribute('aria-valuetext',pageName(p)+' · аркуш '+p+' із '+m.pages.length);
}
(()=>{
 const icon=d=>'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+d+'"/></svg>';
 const book=icon('M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14M5 9l4 1m6 0 4-1');
 const flag=icon('M6 3h12a1 1 0 0 1 1 1v17l-7-4-7 4V4a1 1 0 0 1 1-1Z');
 const railIcon=icon('M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2M9 4v16');
 const header=document.querySelector('header'),sub=header.querySelector('p'),desk=document.createElement('div');
 const credit=sub.textContent;
 desk.id='workspace';view.before(desk);desk.append(view);
 const aside=document.createElement('aside');
 aside.id='rail';aside.ariaLabel='Частини книги';desk.prepend(aside);
 aside.innerHTML='<div class="railTop"><strong>Частини книги</strong><button id="fold" aria-label="Сховати бічну панель" title="Сховати бічну панель">'+railIcon+'</button></div><nav id="parts"></nav><button id="allMarks">'+flag+'Закладки <span></span></button><small></small>';
 aside.querySelector('small').textContent=credit.replace(' · ','\n');
 header.insertAdjacentHTML('afterbegin','<button id="expandRail" aria-label="Відкрити бічну панель" title="Відкрити бічну панель">'+railIcon+'</button>');
 $('toc').innerHTML=book+'<span>Зміст</span>';
 $('quickSearch').insertAdjacentHTML('beforeend','<span>Пошук у книзі</span><kbd>/</kbd>');
 const theme=$('theme');
 const duplicate=theme.cloneNode(true);duplicate.id='themeTop';duplicate.onclick=()=>theme.click();
 header.insertBefore(duplicate,$('full'));
 const ret=$('backJump').cloneNode(true);ret.id='returnPage';ret.onclick=()=>$('backJump').click();
 document.querySelector('.nav-group').prepend(ret);
 const parts=[[1,'Обкладинка'],[2,'Вступні матеріали'],[21,'Філософія та принципи AO'],[91,'Ухвалення рішень і планування'],[135,'Репозиція, доступи та фіксація'],[331,'Загальні питання'],[525,'Ускладнення'],[598,'Переломи за анатомічними ділянками'],[1037,'Глосарій'],[1051,'Предметний покажчик']];
 const buttons=parts.map(([p,title],k)=>{
  const b=document.createElement('button');b.disabled=true;
  const symbol=[book,icon('M5 6h14M5 12h14M5 18h10')][k]||[icon('M3 20l7-16 7 16M6 14h8m3-5h5l-5 7h5'),icon('M4 5h2m4 0h10M4 12h2m4 0h10M4 19h2m4 0h10')][k-8]||String(k-1).padStart(2,'0');
  b.innerHTML='<span>'+symbol+'</span>'+title;
  b.onclick=()=>{rememberJump(p);show(p)};
  $('parts').append(b);return b
 });
 function toggleRail(off){
  desk.classList.toggle('folded',off);header.classList.toggle('folded',off);save('railHidden',off);fit();
 }
 $('fold').onclick=()=>toggleRail(true);$('expandRail').onclick=()=>toggleRail(false);
 toggleRail(read('railHidden',false));
 $('allMarks').onclick=()=>{panel.showModal();setTab('marks')};
 const count=document.querySelector('.count');
 count.prepend($('printed'));$('printed').title='Знайти друковану сторінку';
 $('printed').role='button';$('printed').tabIndex=0;
 $('printed').onclick=()=>$('quickSearch').click();
 $('printed').onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();e.stopPropagation();$('printed').click()}};
 $('page').title='Номер аркуша';
 const before=controls;
 controls=function(){
  before();$('allMarks').disabled=!m;
  if(!m)return;
  $('mark').innerHTML=flag;
  $('mark').title=marks.includes(n)?'Прибрати закладку':'Додати закладку';
  $('allMarks').querySelector('span').textContent=marks.length;
  const title=sectionName(n);
  sub.textContent=n===1?(matchMedia('(min-width:1000px)').matches?'Третє видання · Український переклад':'Переклад · д-р Василь Шлемко'):title;
  sub.title=title;
  $('printed').textContent=pageName(n);
  ret.hidden=!jumps.length;ret.disabled=!jumps.length;
  if(jumps.length)ret.title='Назад · '+pageName(jumps.at(-1));
  buttons.forEach((b,k)=>{
   b.disabled=false;
   if(n>=parts[k][0]&&n<(parts[k+1]?.[0]||Infinity))b.setAttribute('aria-current','location');
   else b.removeAttribute('aria-current');
  });
  if(!scrubbing)paintTrack(n);
 };
 controls();
 const color=()=>document.querySelector('meta[name=theme-color]').content=document.body.classList.contains('dark')?'#0b1722':'#102a40';
 theme.addEventListener('click',color);color();
 document.addEventListener('keydown',e=>{
  if(e.key==='/'&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&!document.querySelector('dialog[open]')&&!e.target.matches('input,textarea')){
   e.preventDefault();$('quickSearch').click()
  }
 });
})();

