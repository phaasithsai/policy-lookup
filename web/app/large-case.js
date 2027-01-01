// Only loaded for cloud uploads that still exceed the request limit after gzip.
export async function reduceCase(file,ext,send,limit){
  const smaller=()=>Error("Export a smaller case or choose a file under 4 MB.");
  const bounded=(body,type)=>{
    if(body.size>limit)throw smaller();
    return send(body,type);
  };
  async function image(canvas){
    for(const quality of [.93,.8,.65]){
      const jpg=await new Promise(resolve=>canvas.toBlob(resolve,"image/jpeg",quality));
      if(jpg && jpg.size<=limit)return send(jpg,"jpg");
    }
    throw smaller();
  }
  function canvasFor(w,h){
    if(!(w>0&&h>0)||w*h>24000000||Math.max(w,h)>16384)throw smaller();
    const canvas=document.createElement("canvas");
    canvas.width=Math.ceil(w);canvas.height=Math.ceil(h);
    const ctx=canvas.getContext("2d");
    ctx.fillStyle="white";ctx.fillRect(0,0,w,h);
    return {canvas,ctx};
  }
  if(ext==="pdf"){
    const pdf=await import(/* webpackIgnore: true */ "/pdfjs/pdf.min.mjs");
    pdf.GlobalWorkerOptions.workerSrc="/pdfjs/pdf.worker.min.mjs";
    const task=pdf.getDocument({data:new Uint8Array(await file.arrayBuffer()),isEvalSupported:false,
      cMapUrl:"/pdfjs/cmaps/",cMapPacked:true,standardFontDataUrl:"/pdfjs/standard_fonts/",
      wasmUrl:"/pdfjs/wasm/",maxImageSize:24000000});
    task.onPassword=()=>task.destroy();
    try{
      const doc=await task.promise;
      if(doc.numPages>30)throw Error("Choose up to 30 pages.");
      let text="",scans=0;
      for(let i=1;i<=doc.numPages;i++){
        const page=await doc.getPage(i);
        const content=await page.getTextContent();
        let part=content.items.map(t=>(t.str||"")+(t.hasEOL?"\n":" ")).join("").trim();
        if(!part){
          if(++scans>5)throw Error("Choose up to five scanned pages.");
          const size=page.getViewport({scale:1});
          const viewport=page.getViewport({scale:Math.min(3,2400/Math.max(size.width,size.height))});
          const {canvas,ctx}=canvasFor(viewport.width,viewport.height);
          await page.render({canvasContext:ctx,viewport}).promise;
          part=(await image(canvas)).text;
        }
        text+=part+"\n";
        page.cleanup();
        if(text.trim().length>12000)throw Error("Choose up to 12,000 characters.");
      }
      return {ocr:scans>0,text:text.trim()};
    }finally{await task.destroy()}
  }
  if(["png","jpg","jpeg","bmp","webp"].includes(ext)){
    const bitmap=await createImageBitmap(file);
    try{
      const {canvas,ctx}=canvasFor(bitmap.width,bitmap.height);
      ctx.drawImage(bitmap,0,0);
      return image(canvas);
    }finally{bitmap.close()}
  }
  if(["tif","tiff"].includes(ext)){
    const {default:UTIF}=await import("utif");
    const buffer=await file.arrayBuffer();
    const pages=UTIF.decode(buffer);
    if(pages.length!==1)throw smaller();
    const page=pages[0];
    const {canvas,ctx}=canvasFor(page.t256[0],page.t257[0]);
    UTIF.decodeImage(buffer,page);
    ctx.putImageData(new ImageData(new Uint8ClampedArray(UTIF.toRGBA8(page)),canvas.width,canvas.height),0,0);
    return image(canvas);
  }
  if(ext==="eml"){
    const {default:PostalMime}=await import("postal-mime");
    const mail=await PostalMime.parse(await file.arrayBuffer());
    const subject=mail.subject||"";
    if(mail.text)return bounded(new Blob([subject,"\n",mail.text]),"txt");
    return bounded(new Blob([subject.replace(/[<>]/g," ")," <br>",mail.html||""]),"html");
  }
  if(["docx","xlsx"].includes(ext)&&window.JSZip){
    const zip=await window.JSZip.loadAsync(await file.arrayBuffer());
    const entries=Object.values(zip.files);
    if(entries.length>1500||entries.reduce((sum,e)=>sum+(e._data?.uncompressedSize||0),0)>32000000)throw smaller();
    for(const entry of entries){
      if(/^(word\/media\/|xl\/media\/|docProps\/thumbnail)/i.test(entry.name))
        zip.file(entry.name,new Uint8Array(0));
    }
    return bounded(await zip.generateAsync({type:"blob",compression:"DEFLATE"}),ext);
  }
  throw smaller();
}
