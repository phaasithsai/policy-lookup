"use client";
import {useState} from "react";
import {ArrowRight, Check, FileText, MessageSquareText, ShieldCheck, LockKeyhole, ArrowDownToLine} from "lucide-react";

const sampleCase = "I forgot my password. How do I get back into my account?";

export function Welcome({add,importButton,toggle,query,disabled,runExample}){
  const [drag,setDrag]=useState(false);
  return <div className="welcome">
    <section className={"hero"+(drag?" drag-over":"")} aria-labelledby="hero-title"
      onDragOver={e=>{e.preventDefault();if(!disabled)setDrag(true)}}
      onDragLeave={e=>{if(!e.currentTarget.contains(e.relatedTarget))setDrag(false)}}
      onDrop={e=>{e.preventDefault();setDrag(false);if(!disabled)add([...e.dataTransfer.files])}}>
      <div className="home-width hero-layout">
        <div className="hero-copy">
          <h1 id="hero-title">Find the right policy<br/><span>for each case.</span></h1>
          <p>{query?"Your case is ready. Add your policies to look for a match.":"Match a support case to your own policies. Check the conditions and exceptions, then copy the response from the original document."}</p>
          <div className="hero-actions">{importButton}
            <button className="secondary" disabled={disabled} onClick={toggle}>Try sample policies <ArrowRight size={17}/></button>
          </div>
          <div className="hero-note"><LockKeyhole size={15}/>No sign-in. Refresh to clear your session.</div>
        </div>
        <div className="hero-visual">
          <img draggable={false} fetchPriority="high" src="/policy-search.webp" width="1200" height="800" alt=""/>
        </div>
      </div>
      {drag&&<div className="drop-banner"><ArrowDownToLine/> Drop your policy files here</div>}
    </section>
    <section className="home-width guide" aria-labelledby="guide-title">
      <div className="guide-head">
        <h2 id="guide-title">How it works</h2>
        {!query&&<button className="example-link" disabled={disabled} onClick={()=>runExample(sampleCase)}>Run this example <ArrowRight size={16}/></button>}
      </div>
      <ol className="steps">
        <li>
          <div className="step-art papers" aria-hidden="true">
            <div className="mini"><FileText/><span>Account policies.csv<small>5 policies</small></span><Check/></div>
          </div>
          <h3><span>1</span>Build your library</h3>
          <p>Import policy files. Open the analysis report to see what was extracted from each document.</p>
        </li>
        <li>
          <div className="step-art ticket" aria-hidden="true">
            <div className="mini"><MessageSquareText/><span>{sampleCase}</span></div>
          </div>
          <h3><span>2</span>Add a case</h3>
          <p>Paste a conversation, upload a case file, or enter a policy ID for an exact lookup.</p>
        </li>
        <li>
          <div className="step-art matched" aria-hidden="true">
            <div className="mini"><ShieldCheck/><span>Password reset<small>Suggested policy</small></span><b>ACC-201</b></div>
          </div>
          <h3><span>3</span>Review the match</h3>
          <p>Check the suggested policy against the case. If it applies, copy the stored response.</p>
        </li>
      </ol>
    </section>
  </div>
}
