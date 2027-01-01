from pathlib import Path
import sys,json
sys.path.insert(0,'ml')
from check_lookup import *
from desk import report,COMPACT
results=[]
for name in ['challenge_fresh','router_final','router_holdout','receipt_language','receipt_followup','everyday_first','independent108','blind','final','new100','reserved100','audit100','challenge','policy_cases','bitext_lookup','bitext_fresh']:
    passed=0
    rows=read('testing/'+name+'.csv')
    for r in rows:
        group=policies if r.get('expected_status')!='duplicate' else policies+[dict(policies[0],resolution='Conflict')]
        a=lookup(r['query'],group)
        top=next(iter(a['results']),{})
        k=r['expected_id']
        ok=(a['status']=='duplicate' if r.get('expected_status')=='duplicate' else (k==top.get('id','') and (a['status']=='none' if not k else top['resolution']==next(p['resolution'] for p in group if p['policyId']==k))))
        passed+=int(ok)
        results.append([name,r['query'],k,top.get('id',''),a['status'],ok,r.get('provenance','Synthetic regression cases')])
        if not ok and not name.startswith('bitext'):print('miss',r['query'],k,top.get('id'))
    print(name,passed,len(rows),flush=True)
filename='compact' if COMPACT else 'local'
with open(folder/f'results/parity_{filename}.csv','w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f)
    w.writerow(['suite','query','expected','actual','status','passed','provenance'])
    w.writerows(results)
(folder/f'results/report_{filename}.json').write_text(json.dumps(report(policies),sort_keys=True))
