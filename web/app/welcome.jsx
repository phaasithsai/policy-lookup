"use client";
import {useState,useEffect,useRef} from "react";
import {Pause, Play, LockKeyhole, Files, PenLine, Search, CircleCheck, ArrowUpRight, MessageSquareMore, ArrowRight, ArrowDownToLine, Bookmark, Puzzle} from "lucide-react";

const examples=[
  ["Orders","My order arrived, but one item was missing.","ORD-102","Missing items","Compare the receipt with the items received."],
  ["Accounts","I forgot my password and can’t sign in.","ACC-201","Password reset","Direct the user to Forgot password on the sign-in page and follow the verified recovery link."],
  ["IT support","My printer is offline and the print queue is stuck.","IT-302","Printer offline","Check the printer connection and selected queue."]
];
const steps=[
  [Files,"Add your documents","Import your policies and review the analysis report."],
  [PenLine,"Describe the case","Paste a conversation, type a question or upload a file."],
  [Search,"Review the match","Check the conditions and exceptions, then copy the stored response."]
];
function ExampleWords({index,field}){
  return <span className="example-words">{examples.map(row=>
    <span key={row[2]} aria-hidden={row!==examples[index]}>{row[field]}</span>)}</span>
}

export function Welcome({add,importButton,query,disabled,runExample,go}){
  const [drag,setDrag]=useState(false);
  const [index,setIndex]=useState(0);
  const [,text,id]=examples[index];
  const showcase=useRef(null);
  const [paused,setPaused]=useState(false);
  const [visible,setVisible]=useState(false);
  const [reading,setReading]=useState(false);
  useEffect(()=>{
    const motion=window.matchMedia("(prefers-reduced-motion: reduce)");
    const update=()=>setPaused(motion.matches);
    update();
    motion.addEventListener("change",update);
    return ()=>motion.removeEventListener("change",update);
  },[]);
  useEffect(()=>{
    if(query)return;
    const observer=new IntersectionObserver(([entry])=>setVisible(entry.intersectionRatio>=.25),{threshold:.25});
    observer.observe(showcase.current);
    return ()=>observer.disconnect();
  },[query]);
  useEffect(()=>{
    if(!visible||paused||reading||disabled||query)return;
    const timer=setTimeout(()=>setIndex(i=>(i+1)%examples.length),7000);
    return ()=>clearTimeout(timer);
  },[visible,paused,reading,disabled,query,index]);
  return <>
    <section className="hero" onDragOver={e=>{e.preventDefault();if(!disabled)setDrag(true)}}
      onDragLeave={e=>{if(!e.currentTarget.contains(e.relatedTarget))setDrag(false)}}
      onDrop={e=>{e.preventDefault();setDrag(false);if(!disabled)add([...e.dataTransfer.files])}}>
      <div className="lead">
        <h1>Every case has<br/>a story.<br/><em>Find its policy.</em></h1>
        <p className="sub">{query?"Your case is ready. Upload policies to find a match.":"Upload your policies, then paste a case to find the right response."}</p>
        <div className="actions">{importButton}
          {!query&&<button className="textlink" disabled={disabled} onClick={()=>runExample(text)}>Try a sample <ArrowUpRight size={17}/></button>}
        </div>
        <p className="small"><LockKeyhole size={16}/>No account needed</p>
      </div>
      <div className="paperart"><img src="/editorial.webp" alt="A blue magnifying glass over highlighted policies in a green file organizer" fetchPriority="high"/></div>
      {drag&&<div className="drop-banner"><ArrowDownToLine/>Drop your policies here</div>}
    </section>
    <section className="steps"><h2>How it works</h2><ol>{steps.map(([Icon,label,desc],i)=>
      <li key={label}><Icon/><div><b>0{i+1}</b><h3>{label}</h3><p>{desc}</p></div></li>)}</ol></section>
    {!query&&<section className="showcase" ref={showcase}>
      <h2>See a case in action</h2>
        <div className="demo" aria-live={paused?"polite":"off"}>
          <article className="box"><h3><MessageSquareMore/>Sample case</h3><p className="quote"><ExampleWords index={index} field={1}/></p></article>
          <div className="connector"><Search/></div>
          <article className="box"><h3><CircleCheck/>Suggested policy <code key={id}>{id}</code></h3>
            <strong><ExampleWords index={index} field={3}/></strong><p><ExampleWords index={index} field={4}/></p>
            <button className="textlink" disabled={disabled} onFocus={()=>setReading(true)} onBlur={()=>setReading(false)} onClick={()=>runExample(id)}>Review policy <ArrowUpRight size={16}/></button>
          </article>
        </div>
        <div className="modes" role="group" aria-label="Example cases">{examples.map(([name],i)=>
          <button key={name} aria-pressed={i===index} onClick={()=>setIndex(i)}>{name}</button>)}
          <button className="cycle" aria-label={paused?"Play examples":"Pause examples"} onClick={()=>setPaused(!paused)}>
            {paused?<Play size={16}/>:<Pause size={16}/>}
          </button>
        </div>
    </section>}
    <section className="home-tools">
      <div><h2>From your browser.</h2><p>Select case text on a page and bring it straight into Policy Lookup.</p></div>
      <div className="two">{[[Bookmark,"Selection bookmark"],[Puzzle,"Browser extension"]].map(([Icon,name])=>
        <button className="mini-tool" key={name} disabled={disabled} onClick={()=>go("Browser tools")}><Icon/>{name}<ArrowRight size={16}/></button>)}</div>
    </section>
    <section className="faq"><h2>Good to know</h2><div>
      <details><summary>What happens to my documents?</summary><p>The library stays in this tab. Python processes cases and policies in memory. Refresh to clear your session.</p></details>
      <details><summary>Where do answers come from?</summary><p>The response comes from your policy document. Check the conditions and exceptions before using a suggested match.</p></details>
      <details><summary>Can I try it without a document?</summary><p>Choose Try a sample to explore 18 fictional policies. Your first successful upload replaces the sample library.</p></details>
    </div></section>
  </>
}
