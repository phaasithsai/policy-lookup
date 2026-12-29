"use client";
import {useEffect,useRef,useState} from "react";
import {Welcome} from "./welcome";
import {CasePanel,Result} from "./case-panel";
import {Search, Library, Puzzle, Upload, ArrowUpRight, LockKeyhole, Bookmark, Download, TextSearch, ArrowRight, Trash2, ScanSearch} from "lucide-react";

const sections = [["Lookup", Search],["Library", Library],["Browser tools", Puzzle]];
let boot;
function scripts(){
  return boot ??= Promise.all(["/parser.js","/zip.js"].map(src=>new Promise((resolve,reject)=>{
    const script=document.createElement("script");
    script.src=src;
    script.onload=resolve;
    script.onerror=()=>reject(Error("Document tools could not load. Refresh to retry."));
    document.head.appendChild(script);
  })));
}
function bookmark(origin){
  const text=window.getSelection().toString().trim();
  if (!text) return alert("Select the ticket text first.");
  if (text.length>12000) return alert("Select up to 12,000 characters.");
  const child=window.open("","policyLookup");
  if(!child)return alert("Allow this bookmark to open Policy Lookup.");
  try{if(child.location.href==="about:blank")child.location.replace(origin+"/")}catch{}
  child.focus();
  let tries=0;
  const stop=()=>{clearInterval(timer);window.removeEventListener("message",ack)};
  function ack(event){
    if(event.source===child&&event.origin===origin&&event.data==="policy-ready"){
      stop();child.postMessage({type:"policy-selection",text},origin);
    }
  }
  window.addEventListener("message",ack);
  const timer=setInterval(()=>{
    if(child.closed)return stop();
    if(++tries>80){stop();alert("Could not reach Policy Lookup. Reopen the bookmark and try again.");return}
    child.postMessage("policy-ping",origin);
  },150);
}

export default function PolicyLookup(){
  const [page,go]=useState("Lookup"), [ready,setReady]=useState(false);
  const [library,setLibrary]=useState([]),[sample,setSample]=useState([]);
  const [file,setFile]=useState(null);
  const [active,setActive]=useState(null);
  const [docs,setDocs]=useState([]),[filter,setFilter]=useState("");
  const [query,setQuery]=useState(""),[busy,setBusy]=useState(false),[answer,setAnswer]=useState(null);
  const [msg,notify]=useState(""),[copied,setCopied]=useState(false);
  const [bookmarkStatus,setBookmarkStatus]=useState("");
  async function copyBookmark(event){
    event.preventDefault();
    try{
      await navigator.clipboard.writeText(event.currentTarget.getAttribute("href"));
      setBookmarkStatus("Bookmark link copied");
    }catch{setBookmarkStatus("Right-click to copy link")}
    setTimeout(()=>setBookmarkStatus(""),2400);
  }
  const upload=useRef(),link=useRef(),resultPanel=useRef();
  useEffect(()=>{
    if(answer && window.innerWidth < 900)resultPanel.current?.scrollIntoView({block:"start"});
  },[answer]);
  const policies=library;
  const visible=policies.filter(p=>[p.policyId,p.name,p.conditions].join(" ").toLowerCase().includes(filter.toLowerCase()));
  const [training,setTraining]=useState(false);
  const [incoming,setIncoming]=useState(0);
  useEffect(()=>{
    function receive(event){
      if(event.source!==window&&(!window.opener||event.source!==window.opener))return;
      if(event.data==="policy-ping"){
        if(!busy&&event.origin!=="null")event.source.postMessage("policy-ready",event.origin);
        return;
      }
      if(event.data?.type!=="policy-selection"||busy)return;
      const value=event.data.text;
      if(typeof value!=="string"||!value.trim()||value.length>12000)return;
      if(query&&!confirm("Replace the current case with the selected text?"))return;
      reset();setFile(null);setQuery(value);setIncoming(n=>n+1);go("Lookup");
    }
    window.addEventListener("message",receive);
    return ()=>window.removeEventListener("message",receive);
  },[busy,query]);
  useEffect(()=>{
    let mounted=true;
    function clearPage(event){if(event.persisted) location.reload()}
    window.addEventListener("pageshow",clearPage);
    scripts().then(async()=>{
      const examples = await Promise.all(["orders","accounts","it"].map(async name=>{
        const response=await fetch("/training/"+name+".csv");
        if(!response.ok)throw Error("Missing training document.");
        return new File([await response.text()],"Training - "+name+".csv",{type:"text/csv"});
      }));
      if(!mounted)return;
      setSample(examples);
      setReady(true);
    }).catch(e=>notify(e.message));
    return ()=>{mounted=false;window.removeEventListener("pageshow",clearPage)};
  },[]);
  useEffect(()=>{
    if(link.current)link.current.setAttribute("href","javascript:("+bookmark.toString()+")("+JSON.stringify(location.origin)+")");
  },[page]);
  function reset(){setAnswer(null);notify("");setCopied(false)}
  function toggle(){return add(sample,true)}
  async function analyze(rows){
    const res=await fetch("/api/report",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({policies:rows})});
    const data=await res.json();
    if(!res.ok)throw Error(data.error);
    return data;
  }
  async function openReport(d){
    setBusy(true);notify("");
    try{
      const data=d.report||await analyze(library.filter(p=>p.docId===d.id));
      setActive({...d,report:data});
    }catch(e){notify(e.message)}finally{setBusy(false)}
  }
  async function add(files,isTraining=false){
    if(!files.length)return;
    reset();setBusy(true);
    let count=0;
    const details=[];
    try{
      const keep=training===isTraining;
      const nextDocs=keep?[...docs]:[],nextRows=keep?[...library]:[];
      const known=new Set(nextDocs.map(d=>d.digest).filter(Boolean));
      for(const file of files){
        try{
          if(file.size>10485760)throw Error("Policy file exceeds 10 MB.");
          const digest=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",await file.arrayBuffer()))).join("-");
          if(known.has(digest)){details.push(file.name+" already imported.");continue}
          const parsed=await DocumentParser.parseFile(file);
          if(!parsed.policyCount)throw Error("No readable policies found.");
          const id=parsed.docId;
          const rows=parsed.policies.map((p,i)=>({...p,id:id+"_"+i,docId:id,sourceDocName:file.name}));
          if(nextRows.length+rows.length>5000)throw Error("This library exceeds 5,000 policies.");
          if(new Blob([JSON.stringify([...nextRows,...rows])]).size>11800000)throw Error("This library is too large. Use fewer documents.");
          const report=await analyze(rows);
          nextDocs.push({id,digest,report,warnings:parsed.warnings,name:file.name,type:parsed.fileType,size:file.size,uploadDate:new Date().toISOString(),sectionCount:rows.length,status:"Indexed"});
          nextRows.push(...rows);
          known.add(digest);
          count+=rows.length;
          details.push(...parsed.warnings.slice(0,3));
        }catch(e){details.push(file.name+" — "+e.message)}
      }
      if(count){setLibrary(nextRows);setDocs(nextDocs);setTraining(isTraining)}
      setFilter("");setActive(null);
      notify(details.join(" "));
      if(count)return nextRows;
    }catch(e){notify(e.message)}finally{setBusy(false)}
  }
  async function lookup(text,rows=policies){
    reset();if(page==="Library")setFile(null);setQuery(text);go("Lookup");setBusy(true);
    try{
      const res=await fetch("/api/lookup",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({text,policies:rows})});
      const data=await res.json();
      if(!res.ok)throw Error(data.error);
      setAnswer(data);
    }catch(e){notify("Lookup failed. "+e.message)}finally{setBusy(false)}
  }
  async function copy(value){
    try{await navigator.clipboard.writeText(value);setCopied(true)}catch{notify("Clipboard unavailable. Select the text to copy it.")}
  }
  const welcome=page==="Lookup"&&!policies.length;
  async function runExample(text){
    const rows=await add(sample,true);
    if(rows?.length)await lookup(text,rows);
  }
  useEffect(()=>{window.scrollTo(0,0)},[page,welcome]);
  const importButton=<button className="primary" disabled={!ready||busy} onClick={()=>upload.current.click()}><Upload size={16}/>Import policies</button>;
  return <div className={welcome?"min-h-screen home-screen":"min-h-screen"} data-case-ready={ready?"yes":undefined}>
    <header className="topbar"><div className="bar-inner">
      <div className="brand"><img src="/policy-lookup.svg" width="40" height="40" alt=""/>Policy Lookup</div>
      <nav>{sections.map(([name,Icon])=><button key={name} disabled={busy} aria-current={page===name?"page":undefined} onClick={()=>{go(name);notify("")}}><Icon size={17}/>{name}</button>)}</nav>
      <div className="local"><LockKeyhole size={14}/>Session only</div>
    </div></header>
    <main className={page==="Lookup"?(policies.length?"lookup-main workspace":"home-main"):"library-main"}>
      <input hidden ref={upload} type="file" multiple accept=".csv,.tsv,.json,.docx,.xlsx,.pdf,.txt,.md" onChange={e=>{add([...e.target.files]);e.target.value=""}}/>
      {welcome?null:page==="Lookup"?<div className="intro">
        <h1>Find a policy</h1>
        <button className="library-note" onClick={()=>go("Library")} disabled={busy}>
          <Library size={15}/>{policies.length} {training?"sample ":""}policies<ArrowUpRight size={14}/>
        </button>
      </div>:<header className="flex flex-wrap items-center justify-between gap-5 mb-6">
        <div><h1>{page}</h1>{page==="Library"&&<p className="muted mt-2">Uploads clear on refresh.</p>}</div>
        {page==="Library"&&importButton}
      </header>}
      {msg&&<p role="status" className="bg-amber-50 text-amber-950 rounded-xl p-4 mb-5">{msg}</p>}
      {page==="Library"&&<div className="flex items-center justify-between flex-wrap gap-2 mb-4">
        <span className="muted">{docs.length} documents · {policies.length} policies</span>
        {!docs.length&&<button className="text-sm text-[#5642ca]" onClick={toggle} disabled={!ready||busy}>Try sample policies <ArrowRight size={15}/></button>}
      </div>}
      {welcome&&<Welcome {...{add,importButton,toggle,query,runExample}} disabled={!ready||busy}/>}
      {!welcome&&page==="Lookup"&&<>
        <div className="work-grid">
          <CasePanel key={incoming} {...{query,setQuery,reset,lookup,busy,setBusy,ready,policies,go,notify,answer,file,setFile}}/>
          {answer&&<div aria-live="polite" ref={resultPanel} className="result-panel">
            <Result {...{answer,copy,copied}}/>
          </div>}
        </div>
      </>}
      {page==="Library"&&<section className="card">
        {!docs.length&&<p className="muted">Import one or more policy documents first. Each document gets its own analysis report.</p>}
        {docs.map(d=><div key={d.id}>
          <div className="flex flex-wrap justify-between items-center gap-3 border-b border-slate-100 py-4">
            <div><b>{d.name}</b><p className="muted">{d.sectionCount} policies · {d.type}</p></div>
            <div className="flex flex-wrap gap-2">
              <button className="secondary" aria-expanded={active?.id===d.id} disabled={busy} onClick={()=>active?.id===d.id?setActive(null):openReport(d)}><TextSearch size={16}/>{active?.id===d.id?"Close report":"Analysis report"}</button>
              <button className="secondary" disabled={busy} onClick={async()=>{if(confirm("Remove "+d.name+" and its policies from this session?")){setDocs(docs.filter(x=>x.id!==d.id));setLibrary(library.filter(p=>p.docId!==d.id));setActive(null);reset()}}}><Trash2 size={16}/>Remove</button>
            </div>
          </div>
          {active?.id===d.id&&<Report doc={active} library={library}/>}
        </div>)}
        <input type="search" className="my-4 policy-filter" aria-label="Filter policies" value={filter} onChange={e=>setFilter(e.target.value)} placeholder="Filter by title, ID or conditions"/>
        {!visible.length&&<p className="muted">No policies to display.</p>}
        {visible.map((p,i)=><button disabled={busy} className="choice" key={i} onClick={()=>lookup(p.policyId||p.name||p.conditions)}><span>{p.name||p.conditions.slice(0,80)}</span><span className="badge">{p.policyId||p.pageOrRow}</span></button>)}
      </section>}
      {page==="Browser tools"&&<div className="grid sm:grid-cols-2 gap-4">
        <a ref={link} draggable className="tool-tile" onClick={copyBookmark} title="Drag to bookmarks or click to copy">
          <img src="/bookmark.svg" width="400" height="212" alt="" draggable={false}/>
          <span aria-live="polite"><Bookmark size={18}/>{bookmarkStatus||"Drag to bookmarks"}</span>
        </a>
        <a className="tool-tile" href="/extension.zip" download>
          <img src="/extension.svg" width="400" height="212" alt="" draggable={false}/>
          <span><Download size={18}/>Download extension</span>
        </a>
      </div>}
    </main>
  </div>
}


function Report({doc,library}){
  const report=doc.report;
  const otherIds=new Set(library.filter(p=>p.docId!==doc.id&&p.policyId).map(p=>p.policyId.trim().toLowerCase()));
  const records=report.rows.map(r=>otherIds.has(r.id.toLowerCase())?{...r,flags:[...r.flags,"ID also used in another document"]}:r);
  return <section className="bg-slate-50 rounded-xl p-4 sm:p-6 my-4">
    <h2><ScanSearch/>Analysis report</h2>
    <p className="muted mt-2">{doc.name} · {Object.entries(report.categories).map(([k,v])=>k+" ("+v+")").join(" · ")||"No categories supplied"}</p>
    <div className="grid grid-cols-2 md:grid-cols-4 my-5 gap-3">
      {[["Policies",report.total],["With responses",report.responses],["With exceptions",report.exceptions],["Need review",records.filter(r=>r.flags.length).length]].map(([title,n])=>
        <div className="rounded-xl bg-white p-3 border border-slate-200" key={title}><b className="text-2xl">{n}</b><p className="muted">{title}</p></div>)}
    </div>
    <p className="muted">TF-IDF identifies distinctive terms from titles and conditions. Expand a policy to compare the extracted fields with the source text.</p>
    {doc.warnings?.map((w,i)=><p key={i} className="text-amber-900">{w}</p>)}
    {records.map((r,i)=><details key={i} open={i===0} className="p-4 mt-3 bg-white rounded-lg border border-slate-200 break-words">
      <summary className="font-semibold">{r.id} {r.name} <span className="muted"> · {r.location}</span>
        <span className="block text-amber-800 text-sm">{r.flags.join(" · ")}</span>
      </summary>
      <div className="flex flex-wrap gap-2 mt-3">{r.terms.map(term=><span key={term} className="badge">{term}</span>)}</div>
      <h3>Applies when</h3><p>{r.conditions||"No explicit conditions found."}</p>
      <h3>Stored response</h3><p className="whitespace-pre-wrap">{r.resolution||"No explicit response found."}</p>
      <h3>Exceptions</h3><p>{r.exceptions||"None listed."}</p>
      {r.excerpt&&<details className="mt-4 muted"><summary>Source excerpt</summary><p className="mt-2 whitespace-pre-wrap">{r.excerpt}</p></details>}
    </details>)}
  </section>
}
