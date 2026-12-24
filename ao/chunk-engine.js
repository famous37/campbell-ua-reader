/* PDF.js renders source PDF pages at the current scale. No static page image is loaded. */
(() => {
'use strict';
let surface=null,active=null,openToken=0,renderToken=0,task=null,timer=0,lastKey='';
const root=new URL('.',location.href);
const docs=new Map();
// The December design refresh preserves page identities across all three sites.
// During deployment accept a block with its live, verified partition receipt;
// the published master PDF remains private.
const allowedSource=new Set(['f415c7960534c73e2730a88c5ce54c7ec30a084bf6371108038cd1c1d52babfa','1708cd56c74cc47e902d2bc10acb0ac0bd6a659528e65b3a6cd4c91fbaed0198','5f8f64cf6c2afd20ebeb8d2fe9615479da1ee059b5428c9e25a9b12caae85695']);
async function verifiedLength(c,bytes){
  if(bytes.length===c.bytes)return true;
  const readyURL=new URL('../ready.json',new URL(c.url,root));
  const response=await fetch(readyURL,{cache:'reload'});
  if(!response.ok)return false;
  const ready=await response.json();
  const row=ready.chunks?.find(x=>x.first===c.first&&x.last===c.last);
  return allowedSource.has(ready.source_sha256)&&row?.bytes===bytes.length;
}
let configPromise,enginePromise;
const config=()=>configPromise??=fetch(new URL('chunks.json',root)).then(r=>{if(!r.ok)throw Error('PDF index '+r.status);return r.json()});
const engine=()=>enginePromise??=import(new URL('_pdfjs/build/pdf.mjs',root).href).then(pdf=>{
  pdf.GlobalWorkerOptions.workerSrc=new URL('_pdfjs/build/pdf.worker.mjs',root).href;
  return pdf;
});
function cancelRender(){
  clearTimeout(timer);++renderToken;
  if(task){task.cancel();task=null;}
}
async function dispose(entry){
  if(!entry)return;
  try{await entry.loading?.destroy();}catch{}
}
async function getDoc(c,index){
  let entry=docs.get(c.url);
  if(!entry){
    entry={loading:null,promise:null};
    docs.set(c.url,entry);
    entry.promise=(async()=>{
      const pdf=await engine();
      let failure;
      for(let attempt=0;attempt<2;attempt++){
        try{
          // Read only this small block as verified bytes. Avoid the interaction
          // between PDF.js streaming and browser HTTP cache on repeat visits.
          const response=await fetch(new URL(c.url,root),{cache:attempt?'reload':'no-cache'});
          if(!response.ok)throw Error('PDF block HTTP '+response.status);
          const bytes=new Uint8Array(await response.arrayBuffer());
          if(String.fromCharCode(...bytes.subarray(0,5))!=='%PDF-'||!(await verifiedLength(c,bytes)))throw Error('Incomplete PDF block '+c.url+' ('+bytes.length+' bytes)');
          // Keep parsing in the PDF worker, but use the mature main-thread canvas
          // renderer. Avoid separate renderer-worker lifetime races on reload.
          const options={data:bytes,password:'',cMapPacked:true,isEvalSupported:false,
            disableWorkerRendering:true,isOffscreenCanvasSupported:false,
            isImageDecoderSupported:false,useWorkerFetch:false,enableHWA:false};
          if(attempt)options.useWasm=false;
          for(const [key,path] of Object.entries(index.assets||{}))options[key]=new URL(path,root).href;
          entry.loading=pdf.getDocument(options);
          const d=await entry.loading.promise;
          if(d.numPages!==c.last-c.first+1)throw Error('Incorrect page coverage '+c.url);
          return d;
        }catch(error){
          failure=error;
          console.warn('PDF block attempt '+(attempt+1),c.url,error);
          await dispose(entry);entry.loading=null;
        }
      }
      throw failure;
    })();
    entry.promise.catch(()=>{if(docs.get(c.url)===entry)docs.delete(c.url)});
  }
  docs.delete(c.url);docs.set(c.url,entry);
  return entry.promise;
}
async function invalidate(n){
  cancelRender();
  const index=await config();
  const c=index.chunks.find(x=>n>=x.first&&n<=x.last);
  if(!c)return;
  const entry=docs.get(c.url);docs.delete(c.url);
  if(active?.url===c.url){active=null;lastKey='';}
  await dispose(entry);
}
async function open(n){
  const id=++openToken;
  cancelRender();
  const index=await config();
  const c=index.chunks.find(x=>n>=x.first&&n<=x.last);
  if(!c)throw Error('No PDF chunk for page '+n);
  const doc=await getDoc(c,index);
  const page=await doc.getPage(n-c.first+1);
  if(id!==openToken)return;
  active={n,page,url:c.url};lastKey='';
  // At most the current and most recently visited chunk remain in memory.
  for(const [url,entry] of [...docs]){
    if(docs.size<=2)break;
    if(url!==c.url){docs.delete(url);dispose(entry);}
  }
}
async function draw(n){
  if(!surface||!active||active.n!==n)return;
  const width=Math.max(1,surface.clientWidth||surface.parentElement.clientWidth);
  const height=Math.max(1,surface.clientHeight||surface.parentElement.clientHeight);
  const density=Math.min(window.devicePixelRatio||1,3,Math.sqrt(12000000/(width*height)),4096/Math.max(width,height));
  const key=[n,width,height,density].join(':');
  if(key===lastKey&&!surface.hidden)return;
  cancelRender();
  const id=renderToken,page=active.page;
  const base=page.getViewport({scale:1});
  const viewport=page.getViewport({scale:width*density/base.width});
  const temp=document.createElement('canvas');
  temp.width=Math.max(1,Math.ceil(viewport.width));temp.height=Math.max(1,Math.ceil(viewport.height));
  const ctx=temp.getContext('2d',{alpha:false});
  if(!ctx)throw Error('Canvas unavailable');
  const render=page.render({canvasContext:ctx,canvas:temp,viewport,background:'rgb(255,255,255)'});
  task=render;
  try{await render.promise;}catch(e){if(id!==renderToken)return;throw e;}
  finally{if(task===render)task=null;}
  if(id!==renderToken||!active||active.n!==n)return;
  surface.width=temp.width;surface.height=temp.height;
  surface.getContext('2d',{alpha:false}).drawImage(temp,0,0);
  surface.hidden=false;surface.parentElement.classList.add('surface-ready');
  surface.dataset.pdfPage=String(n);surface.dataset.pdfScale=String(viewport.scale);
  lastKey=key;
  temp.width=0;temp.height=0;
}
function schedule(n){
  if(!active||active.n!==n)return;
  clearTimeout(timer);
  timer=setTimeout(()=>{if(!document.getElementById('viewport')?.hasAttribute('aria-busy'))draw(n).catch(e=>console.error('PDF zoom render',e));},140);
}
window.aoNative={attach:c=>{surface=c},open,draw,schedule,invalidate};
})();
