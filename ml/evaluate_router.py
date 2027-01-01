"""Evaluate frozen router weights. This script never fits or selects models."""
import json
import sys
from unittest.mock import patch
from train_router import lines, norm, ids, read, write, folder, lookup, policies
from router import predict_pair, weights
from collections import Counter

def run():
    val='--validation' in sys.argv
    split='validation' if val else ('final' if '--final' in sys.argv else 'holdout')
    cases=list(lines('router_'+split))
    prior={norm(r['query']) for r in read('training/router.csv')}
    if not val:
        prior.update(q for q,_ in lines('router_validation'))
        for path in (folder/'testing').glob('*.csv'):
            if path.stem!='router_'+split:
                prior.update(norm(r.get('query','')) for r in read(path.relative_to(folder)))
    cases=[(q,y) for q,y in cases if q not in prior]
    write(('validation' if val else 'testing')+'/router_'+split+'.csv',['query','expected_id'],((q,ids[y] if y!='other' else '') for q,y in cases))
    rows=[]
    p=weights()
    def result(q):
        a=lookup(q,policies)
        top=next(iter(a['results']),{})
        if top:
            assert top['resolution']==next(x['resolution'] for x in policies if x['policyId']==top['id'])
        else:
            assert a['status']=='none'
        return top.get('id','other')
    for q,label in cases:
        with patch('router.rescue',return_value=None):
            old=result(q)
        new=result(q)
        n,l=predict_pair(q,p)
        def best(scores):
            return ids[p['classes'][scores.index(max(scores))]]
        rows.append([q,ids[label],old,best(n),best(l),new])
        if new!=ids[label] or new!=old: print(q,ids[label],old,'->',new)
    header=['query','expected','before','deep','linear','combined']
    write('results/router_'+split+'.csv',header,rows)
    stats={}
    for i in range(2,6):
        stats[header[i]]=dict(Counter(('unrelated' if r[1]=='other' else 'policy')+('_right' if r[1]==r[i] else '_wrong') for r in rows))
    print(stats)
    (folder/('results/router_'+split+'_scores.json')).write_text(json.dumps(stats,indent=2))

if __name__=='__main__':
    run()
