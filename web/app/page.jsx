"use client";
import {sendJSON} from "./transport";
import {useEffect,useRef,useState} from "react";
import {Welcome} from "./welcome";
import {CasePanel,Result} from "./case-panel";
import {Search, Library, Puzzle, Upload, ArrowUpRight, LockKeyhole, Bookmark, Download, ArrowLeft, Files, TextSearch, ArrowRight, Trash2, ScanSearch} from "lucide-react";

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
  const [page,setPage]=useState("Lookup"), [ready,setReady]=useState(false);
  const [library,setLibrary]=useState([]);
  const [active,setActive]=useState(null);
  const [quick,setQuick]=useState("");
  const [exampleCase,setExampleCase]=useState(false);
  const [selectedDoc,setSelectedDoc]=useState("");
  const [limit,setLimit]=useState(50);
  const [reportQuery,setReportQuery]=useState("");
  function go(next){
    const hash={"Lookup":"lookup","Library":"library","Browser tools":"tools","Analysis report":"report"}[next];
    if(location.hash!=="#"+hash)window.history.pushState(null,"","#"+hash);
    setPage(next);notify("");
    window.scrollTo(0,0);
  }
  useEffect(()=>{
    function route(){
      const target={"#library":"Library","#tools":"Browser tools","#report":"Analysis report"}[location.hash]||"Lookup";
      setPage(target==="Analysis report"&&!active?"Library":target);
      notify("");
    }
    route();
    window.addEventListener("hashchange",route);
    return ()=>window.removeEventListener("hashchange",route);
  },[active]);
  const [file,setFile]=useState(null);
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
  const visible=policies.filter(p=>(!selectedDoc||p.docId===selectedDoc)&&
    [p.policyId,p.name,p.conditions,p.category,...(p.keywords||[])].join(" ").toLowerCase().includes(filter.trim().toLowerCase()));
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
      reset();setFile(null);setExampleCase(false);setQuery(value);setIncoming(n=>n+1);go("Lookup");
    }
    window.addEventListener("message",receive);
    return ()=>window.removeEventListener("message",receive);
  },[busy,query]);
  useEffect(()=>{
    let mounted=true;
    function clearPage(event){if(event.persisted) location.reload()}
    window.addEventListener("pageshow",clearPage);
    scripts().then(()=>{
      if(mounted)setReady(true);
    }).catch(e=>notify(e.message));
    return ()=>{mounted=false;window.removeEventListener("pageshow",clearPage)};
  },[]);
  useEffect(()=>{
    if(link.current)link.current.setAttribute("href","javascript:("+bookmark.toString()+")("+JSON.stringify(location.origin)+")");
  },[page]);
  function reset(){setAnswer(null);notify("");setCopied(false)}
  async function runExample(text){
    if(busy||library.length)return;
    setBusy(true);
    try{
      const files=await Promise.all(["orders","accounts","it"].map(async name=>{
        const res=await fetch("/training/"+name+".csv");
        if(!res.ok)throw Error("Could not load the sample. You can still upload policies.");
        return new File([await res.text()],"Sample "+name+".csv",{type:"text/csv"});
      }));
      const rows=await add(files,true);
      if(rows?.length){
        setExampleCase(true);
        if(text)await lookup(text,rows);
        else go("Library");
      }
    }catch(e){notify(e.message)}finally{setBusy(false)}
  }
  async function analyze(rows){
    return sendJSON("/api/report",{policies:rows});
  }
  async function openReport(d){
    setBusy(true);notify("");
    try{
      const data=d.report||await analyze(library.filter(p=>p.docId===d.id));
      setActive({...d,report:data});setReportQuery("");go("Analysis report");
    }catch(e){notify(e.message)}finally{setBusy(false)}
  }
  async function add(files,isTraining=false){
    if(!files.length||(isTraining&&library.length))return;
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
      if(count){
        setLibrary(nextRows);setDocs(nextDocs);setTraining(isTraining);
        setFilter("");setSelectedDoc("");setLimit(50);setQuick("");setActive(null);
        if(!isTraining){
          if(training&&exampleCase){setQuery("");setFile(null);setIncoming(n=>n+1)}
          setExampleCase(false);
          go(page==="Library"?"Library":"Lookup");
        }
      }
      notify(details.join(" "));
      if(count)return nextRows;
    }catch(e){notify(e.message)}finally{setBusy(false)}
  }
  async function lookup(text,rows=policies){
    reset();if(page!=="Lookup")setFile(null);setQuery(text);go("Lookup");setBusy(true);
    try{
      setAnswer(await sendJSON("/api/lookup",{text,policies:rows}));
    }catch(e){notify("Lookup failed. "+e.message)}finally{setBusy(false)}
  }
  async function copy(value){
    try{await navigator.clipboard.writeText(value);setCopied(true)}catch{notify("Clipboard unavailable. Select the text to copy it.")}
  }
  const welcome=page==="Lookup"&&!policies.length;
  const disabled=!ready||busy;
  useEffect(()=>{window.scrollTo(0,0)},[page,welcome]);
  function clearCase(){
    setFile(null);setQuery("");setIncoming(n=>n+1);setExampleCase(false);reset();
  }
  function removeDoc(doc){
    if(!confirm(doc?"Remove "+doc.name+" and its policies from this session?":"Clear all documents and cases from this session?"))return;
    const kept=doc?docs.filter(d=>d.id!==doc.id):[];
    setDocs(kept);setLibrary(doc?library.filter(p=>p.docId!==doc.id):[]);
    setSelectedDoc("");setFilter("");setActive(null);setLimit(50);setQuick("");reset();
    if(!kept.length){setTraining(false);clearCase()}
  }
  function openPolicy(text){
    if(!text?.trim()||disabled)return;
    setFile(null);setIncoming(n=>n+1);setExampleCase(training);setQuick("");
    lookup(text.trim());
  }
  const importButton=<button className="primary" title="Upload policies" aria-label="Upload policies" disabled={disabled} onClick={()=>upload.current.click()}><Upload size={18}/>Upload policies</button>;
  const brand=<button className="brand" disabled={busy} onClick={()=>go("Lookup")}><img src="/policy-lookup.svg?v=3" width="38" height="38" alt=""/>Policy Lookup</button>;
  return <div className={"shell"+(welcome?" home-screen":"")} data-case-ready={ready?"yes":undefined}>
    <header className="bar wrap">
      {brand}
      <nav aria-label="Main">{sections.map(([name,Icon])=><button key={name} disabled={busy} aria-current={(page==="Analysis report"?"Library":page)===name?"page":undefined} onClick={()=>go(name)}><Icon size={17}/>{name}</button>)}</nav>
      <span className="session"><LockKeyhole size={15}/>Session only</span>
    </header>
    <main className={"wrap "+(welcome?"home":"workspace")}>
      <input hidden ref={upload} aria-label="Upload policy documents" type="file" multiple accept=".csv,.tsv,.json,.docx,.xlsx,.pdf,.txt,.md" onChange={e=>{add([...e.target.files]);e.target.value=""}}/>
      {busy&&<div role="status" className="progress">Working…</div>}
      {msg&&<p role="status" className="notice">{msg}</p>}
      {welcome&&<Welcome {...{add,importButton,query,runExample,go,disabled}}/>}
      {page==="Lookup"&&!welcome&&<>
        <div className="page-head">
          <div><h1>Find a policy</h1>
            <button className="library-note" onClick={()=>go("Library")} disabled={busy}>
              <Library size={16}/>{policies.length} {training?"sample ":""}{policies.length===1?"policy":"policies"}<ArrowUpRight size={15}/>
            </button>
          </div>
          <div className="controls">
            <form role="search" className="searchbar" onSubmit={e=>{e.preventDefault();openPolicy(quick)}}>
              <input aria-label="Search policies" type="search" placeholder="Search by title or ID" value={quick} maxLength={300} onChange={e=>setQuick(e.target.value)}/>
              <button disabled={disabled||!quick.trim()} aria-label="Search"><Search size={18}/></button>
            </form>
            {importButton}
          </div>
        </div>
        <div className={"work-grid"+(answer?" matched":"")}>
          <CasePanel key={incoming} {...{query,reset,lookup,busy,setBusy,ready,policies,go,notify,answer,file,setFile}} setQuery={value=>{setExampleCase(false);setQuery(value)}}/>
          {answer&&<div aria-live="polite" ref={resultPanel} className="result-panel">
            <Result key={query} {...{answer,copy,copied}}/>
          </div>}
        </div>
      </>}
      {page==="Library"&&<>
        <div className="page-head">
          <div><h1>Policy library</h1><p className="muted">{docs.length? (training?"Sample library · ":"")+docs.length+" "+(docs.length===1?"document":"documents")+" · "+policies.length+" "+(policies.length===1?"policy":"policies"):"Upload your documents to begin."}</p></div>
          <div className="controls">{!!docs.length&&<button className="secondary" disabled={busy} onClick={()=>go("Lookup")}>Look up a case <ArrowRight size={16}/></button>}{importButton}</div>
        </div>
        {!docs.length?<section className="card empty"><Files size={46}/><h2>Add your first document</h2>
          <p className="muted">CSV, Excel, Word, PDF, JSON or text · 10 MB per file</p>
          {!query&&<button className="textlink" onClick={()=>runExample()} disabled={disabled}>Try sample policies <ArrowRight size={16}/></button>}
        </section>:<div className="library-grid">
          <section className="card doc-list">
            <div className="split"><h2>Documents</h2><button className="subtle" disabled={busy} onClick={()=>removeDoc(null)}>Clear all</button></div>
            {docs.map(d=><div key={d.id} className="doc">
              <div className="split"><b>{d.name}</b>
                <button className="icon-btn" title="Remove document" aria-label={"Remove "+d.name} disabled={busy} onClick={()=>removeDoc(d)}><Trash2 size={17}/></button>
              </div>
              <p className="muted">{d.sectionCount} {d.sectionCount===1?"policy":"policies"} · {d.type}</p>
              <button className="subtle" disabled={busy} onClick={()=>openReport(d)}><TextSearch size={17}/>Analysis report <ArrowUpRight size={14}/></button>
            </div>)}
          </section>
          <section className="card policy-list">
            <div className="split"><h2>Policies</h2><Filter value={filter} change={v=>{setFilter(v);setLimit(50)}}/></div>
            {docs.length>1&&<select aria-label="Filter by document" value={selectedDoc} onChange={e=>{setSelectedDoc(e.target.value);setLimit(50)}}>
              <option value="">All documents</option>{docs.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select>}
            {!visible.length&&<p className="muted mt-5">No matching policies.</p>}
            {visible.slice(0,limit).map(p=><button disabled={busy} className="choice" key={p.id} onClick={()=>openPolicy(p.policyId||p.name||p.conditions||p.mainText)}><span>{p.name||p.conditions?.slice(0,80)||p.pageOrRow}</span><span className="badge">{p.policyId||p.pageOrRow}</span></button>)}
            {visible.length>limit&&<button className="subtle mt-5" onClick={()=>setLimit(limit+50)}>Show more policies</button>}
          </section>
        </div>}
      </>}
      {page==="Analysis report"&&active&&<>
        <button className="subtle mb-5" onClick={()=>go("Library")}><ArrowLeft size={16}/>Back to library</button>
        <div className="page-head"><h1>Analysis report</h1><Filter value={reportQuery} change={setReportQuery}/></div>
        <Report doc={active} library={library} filter={reportQuery}/>
      </>}
      {page==="Browser tools"&&<>
        <div className="page-head"><div><h1>Browser tools</h1><p className="muted">Bring selected text straight into Policy Lookup.</p></div></div>
        <div className="two tools-grid">
          <a ref={link} draggable className="tool-tile" onClick={copyBookmark} title="Drag to bookmarks or click to copy">
            <img src="/bookmark.svg?v=editorial" width="400" height="212" alt="" draggable={false}/>
            <h2><Bookmark/>Selection bookmark</h2>
            <span aria-live="polite">{bookmarkStatus||"Drag to bookmarks or click to copy"} <ArrowUpRight size={17}/></span>
          </a>
          <a className="tool-tile" href="/extension.zip" download>
            <img src="/extension.svg?v=editorial" width="400" height="212" alt="" draggable={false}/>
            <h2><Puzzle/>Browser extension</h2>
            <span><Download size={17}/>Download extension</span>
          </a>
        </div>
      </>}
    </main>
    <footer className="wrap">{brand}<button className="subtle" disabled={busy} onClick={()=>go(page==="Library"?"Lookup":"Library")}>{page==="Library"?"Lookup":"Library"}<ArrowRight size={16}/></button></footer>
  </div>
}

function Filter({value,change}){
  return <label className="searchbar"><Search size={17}/><input type="search" aria-label="Filter policies" placeholder="Search policies" value={value} onChange={e=>change(e.target.value)}/></label>
}

function Report({doc,library,filter}){
  const report=doc.report;
  const otherIds=new Set(library.filter(p=>p.docId!==doc.id&&p.policyId).map(p=>p.policyId.trim().toLowerCase()));
  const records=report.rows.map(r=>otherIds.has(r.id.toLowerCase())?{...r,flags:[...r.flags,"ID also used in another document"]}:r);
  const filtered=records.filter(r=>[r.id,r.name,r.conditions,...r.terms].join(" ").toLowerCase().includes(filter.trim().toLowerCase()));
  return <section className="report">
    <h2><ScanSearch/>{doc.name}</h2>
    <p className="muted mt-2">{Object.entries(report.categories).map(([k,v])=>k+" ("+v+")").join(" · ")||"No categories supplied"}</p>
    <div className="grid grid-cols-2 md:grid-cols-4 my-5 gap-3">
      {[["Policies",report.total],["With responses",report.responses],["With exceptions",report.exceptions],["Need review",records.filter(r=>r.flags.length).length]].map(([title,n])=>
        <div className="stats" key={title}><b className="text-2xl">{n}</b><p className="muted">{title}</p></div>)}
    </div>
    <p className="muted">Expand a policy to compare the extracted fields with the source text.</p>
    {doc.warnings?.map((w,i)=><p key={i} className="text-amber-900">{w}</p>)}
    {!filtered.length&&<p className="notice">No matching policies.</p>}
    {filtered.map((r,i)=><details key={r.id+"-"+i+"-"+r.location} open={i===0} className="mt-3 break-words">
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
