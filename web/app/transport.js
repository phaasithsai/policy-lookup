const limited=process.env.NEXT_PUBLIC_POLICY_VERCEL==="1";
const limit=4*1024*1024;

async function post(path,body,headers,ext){
  if(limited && body.size>limit){
    if(typeof CompressionStream!=="undefined"){
      const compressed=await new Response(body.stream().pipeThrough(new CompressionStream("gzip"))).blob();
      if(compressed.size<=limit){
        body=compressed;
        headers["X-Policy-Compression"]="gzip";
      }
    }
    if(body.size>limit){
      if(ext){
        const {reduceCase}=await import("./large-case");
        return reduceCase(body,ext,sendCase,limit);
      }
      throw Error("Select a smaller policy library for this host.");
    }
  }
  const res=await fetch(path,{method:"POST",body,headers});
  if(!res.headers.get("content-type")?.includes("application/json"))
    throw Error(res.status===413?"This file exceeds the host limit.":"The service could not process this request.");
  const data=await res.json();
  if(!res.ok)throw Error(data.error||"Please try again.");
  return data;
}

export function sendCase(file,ext){
  return post("/api/case",file,{"Content-Type":"application/octet-stream","X-Case-Type":ext},ext);
}

// The parser retains source columns and duplicate text for local inspection.
// Send only fields used by the Python matcher and analysis report.
export function policyPayload(row,report){
  const {policyId,id,name,title,hasExplicitTitle,hasExplicitId,hasExplicitResolution,
    category,keywords,conditions,problemDescription,exceptions,resolution,approvedSolution,
    pageOrRow,sourceDocName,sourceDocumentName,mainText,rawText}=row;
  const payload={policyId,id,name,hasExplicitTitle,hasExplicitId,hasExplicitResolution,
    category,conditions,exceptions,resolution,pageOrRow,sourceDocName};
  if(!name)payload.title=title;
  if(!sourceDocName)payload.sourceDocumentName=sourceDocumentName;
  if(!resolution)payload.approvedSolution=approvedSolution;
  if(!conditions)payload.problemDescription=problemDescription;
  if(!(conditions?.trim()||problemDescription?.trim())){
    payload.mainText=mainText;
    if(!mainText?.trim())payload.rawText=rawText;
  }
  if(report){
    // Python slices by Unicode code point, including astral characters.
    const excerpt=rawText?.trim()?rawText:mainText;
    if(excerpt && !payload.rawText)payload.rawText=Array.from(excerpt.slice(0,2400)).slice(0,1200).join("");
  }else payload.keywords=keywords;
  return payload;
}

export function sendJSON(path,payload){
  const body=payload.policies ? {...payload,policies:payload.policies.map(row=>policyPayload(row,path==="/api/report"))} : payload;
  return post(path,new Blob([JSON.stringify(body)]),{"Content-Type":"application/json"});
}
