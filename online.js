export async function loadOnlineDocument(pdfjs) {
  const r=await fetch("manifest.json",{cache:"no-cache"});
  if(!r.ok)throw Error("Online edition not yet available");
  const m=await r.json();
  if(!m.pages||!m.chunks?.length)throw Error("Online manifest invalid");
  const chunkFor=n=>{const c=m.chunks.find(x=>n>=x.first&&n<=x.last);if(!c)throw Error("Page unavailable");return c};
  const docs=new Map(), texts=new Map();
  const getMeta=async c=>{
    if(!texts.has(c.first)){
      const p=fetch(c.text).then(r=>{if(!r.ok)throw Error("Text index unavailable");return r.json()}).catch(e=>{texts.delete(c.first);throw e});
      texts.set(c.first,p);
      if(texts.size>12)texts.delete(texts.keys().next().value);
    }
    return texts.get(c.first);
  };
  const tree=[],stack=[];
  for(const [depth,title,n] of m.toc){
    const item={title,dest:[n-1],items:[]};
    while(stack.length&&stack.at(-1).depth>=depth)stack.pop();
    (stack.length?stack.at(-1).item.items:tree).push(item);
    stack.push({depth,item});
  }
  let dead=false;
  const result={
    numPages:m.pages,
    sourceChecksum:m.source_sha256,
    optimization:m.image_optimization,
    async getPage(n){
      if(dead)throw Error("Closed document");
      const c=chunkFor(n);
      let task=docs.get(c.first);
      if(!task){task=pdfjs.getDocument({url:new URL(c.url,location.href).href,disableAutoFetch:true,disableStream:true,rangeChunkSize:1024*1024});docs.set(c.first,task);}
      else {docs.delete(c.first);docs.set(c.first,task);}
      try{
        const d=await task.promise,p=await d.getPage(n-c.first+1);
        if(docs.size>4){const old=docs.keys().next().value;if(old!==c.first){const t=docs.get(old);docs.delete(old);t.destroy().catch(()=>{});}}
        return {getViewport:o=>p.getViewport(o),render:o=>p.render(o),getTextContent:()=>p.getTextContent(),cleanup:()=>p.cleanup(),getAnnotations:async()=>((await getMeta(c)).links[String(n)]||[])};
      }catch(e){if(docs.get(c.first)===task){docs.delete(c.first);task.destroy().catch(()=>{})}throw e;}
    },
    async getTextForPage(n){const c=chunkFor(n);return (await getMeta(c)).texts[n-c.first]||""},
    async getOutline(){return tree},
    async getPageLabels(){return m.labels},
    async destroy(){dead=true;await Promise.allSettled([...docs.values()].map(t=>t.destroy()));docs.clear();texts.clear()}
  };
  return result;
}
