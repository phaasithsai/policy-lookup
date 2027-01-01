"""Check imported CSVs in isolation and as a combined session, using the actual browser parser."""
from pathlib import Path
import sys,csv,json,subprocess,hashlib,re
from urllib.request import urlopen,Request
from desk import lookup,report,COMPACT
from normalization import clean_case

root=Path(__file__).resolve().parents[1]
archive=root/'public'
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
def norm(q):
    return ' '.join(re.findall(r'[^\W_]+',clean_case(q).casefold()))
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):
    script="""const parser=require('./app/js/document-parser.js');
    const data=require('fs').readFileSync(process.argv[1]);
    parser.parseFile(new File([data],'library.csv')).then(x=>console.log(JSON.stringify(x.policies)));"""
    return json.loads(subprocess.check_output(['node','-e',script,str(p)],cwd=root))
def api(path,data):
    req=Request('http://127.0.0.1:3000/api/'+path,json.dumps(data).encode(),{'Content-Type':'application/json'})
    return json.load(urlopen(req,timeout=15))
def run():
    name=sys.argv[1]
    domains=sys.argv[2].split(',')
    base=archive/'testing'
    files=[base/'libraries'/(d+'.csv') for d in domains]
    result=archive/'results'
    stamp=result/(name+'_lock.json')
    hashes={p.name:digest(p) for p in [*files,*[root/'ml'/n for n in ['library_check.py','library_rank.py','desk.py','evidence.py','ranking.py','normalization.py','lightweight.py','router.py','router.json','rank_weights.json','topics.txt','intent_terms.json']],root/'app/js/intent-weights.js',root/'app/js/document-parser.js']}
    if '--freeze' in sys.argv:
        with stamp.open('x') as f:json.dump(hashes,f,indent=2)
        return
    if '--retest' not in sys.argv:assert hashes==json.loads(stamp.read_text())
    path=base/(name+'.csv')
    rows=read(path)
    prior=set()
    for folder in ('testing','training','validation'):
        for file in (archive/folder).rglob('*.csv'):
            if file==path:continue
            for r in read(file):
                for col in ('query','instruction','Policy Name','Conditions'):
                    if r.get(col):prior.add(norm(r[col]))
    queries={norm(r['query']) for r in rows}
    assert len(queries)==len(rows) and not prior.intersection(queries),prior.intersection(queries)
    live='--live' in sys.argv
    libraries={p.stem:load(p) for p in files}
    policies=sum(libraries.values(),[])
    ref={r['Policy ID']:r for f in files for r in read(f)}
    assert len(policies)==len(ref) and set(ref)=={r['expected_id'] for r in rows if r['expected_id']}
    for lib in [*libraries.values(),policies]:
        details=api('report',dict(policies=lib)) if live else report(lib)
        assert details['total']==details['responses']==len(lib) and not details['flagged']
    counts={}
    mode='live' if live else 'compact' if COMPACT else 'local'
    suffix=('_verified' if '--retest' in sys.argv else '')+'_'+mode
    dest=result/(name+suffix+'.csv')
    with dest.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['library','query','expected','actual','status','passed'])
        for scope,lib in [('combined',policies),*libraries.items()]:
            right=total=0
            for r in rows:
                q,k=r['query'],r['expected_id']
                if scope!='combined' and not k.startswith(scope+'-'):k=''
                a=api('lookup',dict(text=q,policies=lib)) if live else lookup(q,lib)
                top=next(iter(a['results']),{})
                actual=top.get('id','')
                ok=(actual==k and a['status'] in ('review','exact') and top['resolution']==ref[k]['Resolution'] and top['exceptions']==ref[k]['Exceptions']) if k else (a['status']=='none' and not a['results'])
                right+=int(ok)
                total+=1
                if not ok:print(scope,q,k,'=>',actual,flush=True)
                w.writerow([scope,q,k,actual,a['status'],ok])
            counts[scope]=[right,total]
    print(len(prior),'prior texts. Results:',counts)
    dest.with_suffix('.json').write_text(json.dumps(dict(scores=counts,cases=digest(path),matcher=hashes),indent=2))
if __name__=='__main__':run()
