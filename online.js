export async function loadOnlineDocument(pdfjs) {
  const r=await fetch("manifest.json",{cache:"no-cache"});
  if(!r.ok)throw Error("Online edition not yet available");
  const m=await r.json();
  if(!m.pages||!m.chunks?.length)throw Error("Online manifest invalid");
  const chunkFor=n=>{const c=m.chunks.find(x=>n>=x.first&&n<=x.last);if(!c)throw Error("Page unavailable");return c};
  if(m.partitions===3){
    const readiness=await Promise.all([0,1,2].map(async part=>{
      const path=part===0?"ready.json":`../campbell-ua-data-${part}/ready.json`;
      const r=await fetch(path,{cache:"no-cache"});
      if(!r.ok)throw Error("Online partition not yet available");
      const a=await r.json();
      if(a.source_sha256!==(part===0?m.source_sha256:m.pdf_source_sha256||m.source_sha256)||a.part!==part||a.chunks?.length!==84)throw Error("Online partition incomplete");
      return a;
    }));
    const proof=readiness.map(r=>new Map(r.chunks.map(c=>[c.first,c])));
    if(m.chunks.length!==252||m.chunks.some((c,i)=>{
      const p=i%3, first=p===0?c.first:c.pdfFirst??c.first, last=p===0?c.last:c.pdfLast??c.last;
      return proof[p].get(first)?.last!==last;
    }))throw Error("Online partition coverage invalid");
  }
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
