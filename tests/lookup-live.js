// Run with node tests/lookup-live.js after starting the Python server.
const parser = require('../app/js/document-parser');
const base = 'http://127.0.0.1:3000';
const cases = [
  ['i did not get my item','ORD-102'],
  ['The box contained only the manual and no device','ORD-102'],
  ['I did not get my tracking number',null,'none'],
  ['My package arrived safely today',null,'none'],
  ['My delivry is 45 minutes late and in transit','ORD-101'],
  ['Two items are missing from my order','ORD-102'],
  ['The product arrived broken','ORD-103'],
  ['Please cancel my order before dispatch','ORD-104'],
  ['I was charged twice for the same order','ORD-105'],
  ['How can I track my pending refund?','ORD-106'],
  ['Tracking shows delivered but my package never arrived','ORD-107'],
  ['I need to download an invoice','ORD-108'],
  ['I forgot my passwrod','ACC-201'],
  ['My account is locked after too many attempts','ACC-202'],
  ['I did not receive the SMS verification code','ACC-203'],
  ['Suspicious login from an unknown device','ACC-204'],
  ['Please delete my account permanently','ACC-205'],
  ['Cannot connect to corporate VPN','IT-301'],
  ['My printer is offline and jobs are stuck','IT-302'],
  ['Outgoing email bounced and mailbox full','IT-303'],
  ['IT-304','IT-304','exact'],
  ['Deleted file recovery','IT-305','exact'],
  ['What is the weather forecast tomorrow?','','none'],
  ['ORD-101','','duplicate']
];
async function post(path,payload){
  const res=await fetch(base+'/api/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  if(!res.ok) throw Error(await res.text());
  return res.json();
}
(async()=>{
  const policies=[];
  for(const name of ['orders','accounts','it']){
    const csv=await (await fetch(base+'/training/'+name+'.csv')).text();
    const {policies:rows}=await parser.parseFile(new File([csv],name+'.csv'));
    const report=await post('report',{policies:rows});
    console.log(name,report.total,'rows,',report.flagged,'flagged');
    if(report.flagged||report.responses!==rows.length)throw Error('Unexpected missing data');
    policies.push(...rows);
  }
  if(policies.length!==18)throw Error('Expected 18 policies');
  let passed=0;
  for(const [text,id,status='review'] of cases){
    const input=status==='duplicate'?[...policies,{...policies[0],resolution:'Conflicting test instruction'}]:policies;
    const data=await post('lookup',{text,policies:input});
    const top=data.results[0];
    const ok=data.status===status && (!id || (top?.id===id && top.resolution===policies.find(p=>p.policyId===id).resolution))
      && (status!=='duplicate'||data.total===2) && (status!=='none'||!top)
      && (!text.includes('passwrod')||data.corrections.passwrod==='password')
      && (!text.includes('delivry')||data.corrections.delivry==='delivery');
    if(ok)passed++;
    console.log(ok?'PASS':'FAIL',text,'=>',data.status,top?.id||'-',JSON.stringify(data.corrections));
  }
  console.log(passed+'/'+cases.length);
  if(passed!==cases.length)process.exitCode=1;
})();
