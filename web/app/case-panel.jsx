"use client";
import {useRef,useState,useEffect} from "react";
import {UploadCloud,PenLine,FileText,Check,Copy,X,Search,ChevronDown,ArrowRight,LoaderCircle,ShieldCheck} from "lucide-react";

const vercelBuild = process.env.NEXT_PUBLIC_POLICY_VERCEL === "1";
const maxMB = vercelBuild ? 4 : 10;

function FileArt(){
  return <img src="/upload.svg" alt="" width="166" height="103" draggable={false}/>;
}

export function CasePanel({add,importButton,toggle,query,setQuery,reset,lookup,busy,setBusy,ready,policies,go,notify,answer,file,setFile}){
  const input=useRef();
  const [drag,setDrag]=useState(false);

  const [reading,setReading]=useState(false);
  const [editing,edit]=useState(false);
  const [dirty,setDirty]=useState(false);
  function pasteCase(e){
    if(e.target.tagName==="TEXTAREA"||disabled||!hasLibrary||file)return;
    const text=e.clipboardData.getData("text/plain");
    if(!text)return;
    e.preventDefault();
    if(text.length>12000)return notify("Choose up to 12,000 characters.");
    reset();setQuery(text);setDirty(true);
  }
  const disabled=busy||!ready;
  const hasLibrary=policies.length>0;
  useEffect(()=>{
    if(!query&&!file)document.addEventListener("paste",pasteCase);
    return ()=>document.removeEventListener("paste",pasteCase);
  });
  function clear(){
    reset();setFile(null);setQuery("");edit(false);setDirty(false);
  }
  async function receive(files){
    if(disabled||!files.length)return;
    if(files.length!==1)return notify("Choose one case file at a time.");
    const item=files[0];
    if(!item.size||item.size>maxMB*1024*1024)return notify(`Select a nonempty file up to ${maxMB} MB.`);
    clear();setBusy(true);setReading(true);
    try{
      const ext=item.name.split(".").pop().toLowerCase();
      const res=await fetch("/api/case",{method:"POST",body:item,headers:{"Content-Type":"application/octet-stream","X-Case-Type":/^[a-z0-9]{1,10}$/.test(ext)?ext:"txt"}});
      const data=await res.json();
      if(!res.ok)throw Error(data.error||"Could not read this case.");
      setFile({name:item.name,ocr:data.ocr});setQuery(data.text);edit(window.innerWidth>=900);
      setReading(false);
      if(hasLibrary)await lookup(data.text);
    }catch(e){notify(e.message)}finally{setReading(false);setBusy(false)}
  }
  function submit(){
    if(!disabled&&hasLibrary&&query.trim()){setDirty(false);lookup(query)}
  }
  const textarea=<><textarea autoComplete="off" spellCheck={false} autoFocus={!!file} aria-label="Case text" value={answer?.cleanedText||query} maxLength={12000} disabled={busy}
    onPaste={e=>{if(e.clipboardData.getData("text/plain").length+query.length-(e.target.selectionEnd-e.target.selectionStart)>12000){e.preventDefault();notify("Choose up to 12,000 characters.")}}}
    onKeyDown={e=>{if((e.ctrlKey||e.metaKey)&&e.key==="Enter"){e.preventDefault();submit()}}}
    onChange={e=>{reset();setQuery(e.target.value);setDirty(true)}}
    placeholder="Paste a chat, type the issue or enter a policy ID…" rows={5}/>
    {answer?.cleanedText&&<details className="fold"><summary>Original case text <ChevronDown size={15}/></summary>
      <p className="mt-3 whitespace-pre-wrap">{query}</p></details>}</>;
  const search=<button type="button" className="primary" disabled={disabled||!hasLibrary||!query.trim()} onClick={submit}>Find policy <ArrowRight size={17}/></button>;
  if(!hasLibrary)return <section className="upload-card"
    onDragOver={e=>{e.preventDefault();if(!disabled)setDrag(true)}}
    onDragLeave={e=>{if(!e.currentTarget.contains(e.relatedTarget))setDrag(false)}}
    onDrop={e=>{e.preventDefault();setDrag(false);if(!disabled)add([...e.dataTransfer.files])}}>
    <div className={"dropzone "+(drag?"dragging":"")}><FileArt/><h2>Drop policy files here</h2>
      <p className="formats">{query?"Case received. Add policies to match it.":"Documents are processed for this session only."}</p>
      {importButton}
    </div>
    <button className="write-link" disabled={disabled} onClick={toggle}>Try sample policies <ArrowRight size={16}/></button>
  </section>;
  return <section aria-label="Case input" className={"case-panel "+(drag?"dragging":"")}
    onDragOver={e=>{e.preventDefault();if(!disabled)setDrag(true)}}
    onDragLeave={e=>{if(!e.currentTarget.contains(e.relatedTarget))setDrag(false)}}
    onDrop={e=>{e.preventDefault();setDrag(false);receive(e.dataTransfer.files)}}>
    <input type="file" hidden aria-label="Upload case file" ref={input} onChange={e=>{receive([...e.target.files]);e.target.value=""}}/>
    {reading?<div className="dropzone"><LoaderCircle className="animate-spin text-indigo-600"/><b>Reading your case…</b></div>:
      file?<div className={"case-summary "+(drag?"dragging":"")}>
        <div className="flex gap-3 items-center">
          <span className="file-icon"><FileText size={20}/></span>
          <div className="min-w-0 flex-1"><p className="font-semibold truncate">{file.name}</p>
            <button className="subtle" disabled={busy} onClick={()=>edit(!editing)}>{editing?"Hide text":file.ocr?"Check scanned text":"View case text"}<ChevronDown size={14}/></button>
          </div>
          <button disabled={busy} className="icon-btn" aria-label="Remove case" title="Remove case" onClick={clear}><X size={18}/></button>
        </div>
        {editing&&<div className="mt-4">{textarea}</div>}
        {(dirty||!answer)&&!busy&&hasLibrary&&<div className="flex justify-end mt-3">{search}</div>}
      </div>:
      <div className="case-summary">
        <div className="flex items-center justify-between mb-3"><h2><PenLine/>Case details</h2>
          {query&&<button className="subtle" disabled={busy} onClick={clear}>New case <X size={15}/></button>}</div>
        {textarea}
        <div className="flex justify-between gap-2 mt-3">{answer?<button disabled={disabled} className="subtle" onClick={()=>input.current.click()}><UploadCloud size={17}/>Upload file</button>:<span className="muted shortcut">Ctrl + Enter</span>}{search}</div>
      </div>}
      {!answer&&!reading&&!file&&<div className="upload-card">
        <button type="button" className={"dropzone "+(drag?"dragging":"")} disabled={disabled} onClick={()=>input.current.click()}>
          <FileArt/>
          <span className="drop-title">{drag?"Drop to find a policy":"Drop a case file here"}</span>
          <span className="formats">PDF, Word, {vercelBuild ? "" : "screenshots, "}email, spreadsheets or text · {maxMB} MB max</span>
          <span className="btn primary"><UploadCloud size={19}/>Upload case</span>
        </button>

      </div>}
  </section>
}

export function Result({answer,copy,copied}){
  const [selected,select]=useState(0);
  const [confirmed,confirm]=useState(false);
  const row=answer.results[selected];
  if(!row)return <div className="case-summary text-center"><Search className="mx-auto mb-2 text-indigo-500"/><strong>No matching policy</strong><p className="muted mt-1">Check the case text or try a policy ID.</p></div>;
  const duplicate=answer.status==="duplicate";
  const exact=answer.status==="exact";
  const alternatives=answer.results.length>1;
  const close=alternatives&&!exact&&!duplicate&&Math.abs(answer.results[0].similarity-answer.results[1].similarity)<5;
  const review=duplicate||close;
  return <article className="answer">
    <div className="flex items-center gap-2 mb-3">
      <span className={exact?"match exact":"match"}><ShieldCheck size={15}/>{exact?"Exact match":duplicate?"Duplicate policies":close?"Check both matches":"Suggested policy"}</span>
    </div>
    <h2>{row.name||row.id||"Policy response"}</h2>
    {review&&<p className="mt-2 text-sm text-amber-800">Compare the sources before using a response.</p>}
    <p className="response">{row.resolution||"This policy has no stored response."}</p>
    <div className="flex items-center justify-between flex-wrap gap-3">
      {row.resolution&&!duplicate&&<button className="primary" onClick={()=>{copy(row.resolution);confirm(true)}}>{copied&&confirmed?<Check size={16}/>:<Copy size={16}/>}{copied&&confirmed?"Copied":"Copy response"}</button>}
      {row.id&&<span className="muted text-xs">{row.id}</span>}
    </div>
    <details className="fold" open={review||undefined} key={selected}>
      <summary>Policy details <ChevronDown size={17}/></summary>
      {row.conditions&&<><h3>Applies when</h3><p>{row.conditions}</p></>}
      {row.exceptions&&<><h3>Exceptions</h3><p>{row.exceptions}</p></>}
      <h3>Source</h3><p>{row.source} · {row.location}</p>
      {Object.entries(answer.corrections).map(([a,b])=><p className="muted mt-3" key={a}>Spelling correction · {a} → {b}</p>)}
    </details>
    {alternatives&&<details className="fold" open={review||undefined}><summary>{duplicate?"Compare sources":"Other matches"} <ChevronDown size={17}/></summary>
      {answer.results.map((r,i)=><button className="choice" key={i} onClick={()=>{select(i);confirm(false)}}>{r.name||r.id} · {r.source} {r.location}{i===selected?<Check size={16}/>:<ArrowRight size={16}/>}</button>)}
    </details>}
  </article>
}
