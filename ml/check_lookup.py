"""Run the real lookup against frozen before/after cases."""
from pathlib import Path
import csv
from train_intent import ROOT
import desk, ranking
from desk import lookup

folder=ROOT/'public'
def read(name):
    with (folder/name).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
policies=[]
for name in ['orders','accounts','it']:
    for r in read('training/policies/'+name+'.csv'):
        policies.append(dict(policyId=r['Policy ID'],name=r['Policy Name'],conditions=r['Conditions'],
            exceptions=r['Exceptions'],resolution=r['Resolution'],keywords=r['Keywords'].split(';'),category=r['Category']))
def evaluate(name,cases):
    outcomes=[]
    for r in cases:
        q,k=r['query'],r['expected_id']
        a=lookup(q,policies)
        top=next(iter(a['results']),{})
        actual=top.get('id','')
        passed=k==actual and (a['status']=='none' if not k else a['status'] in ('exact','review') and
            top['resolution']==next(p['resolution'] for p in policies if p['policyId']==k))
        outcomes.append((q,k,actual,a['status'],passed))
    with (folder/f'results/{name}.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['query','expected_id','actual_id','status','passed','provenance','record_number','intent'])
        w.writerows([*r,c.get('provenance','Synthetic Policy Lookup case'),c.get('record_number',''),c.get('intent','')] for r,c in zip(outcomes,cases))
    for positive in [True,False]:
        part=[r for r in outcomes if bool(r[1])==positive]
        print(name,'relevant' if positive else 'unrelated',sum(r[-1] for r in part),'/',len(part))
if __name__=='__main__':
    # Historical audit. Both original partitions have now informed development.

    mapping={'get_invoice':'ORD-108','delete_account':'ACC-205','cancel_order':'ORD-104',
             'recover_password':'ACC-201','track_refund':'ORD-106'}
    unrelated=['change_shipping_address','check_payment_methods','check_refund_policy',
               'contact_human_agent','create_account','delivery_options','edit_account',
               'newsletter_subscription','place_order','switch_account']
    source=read('testing/held_out.csv')
    cases=[]
    for intent in [*mapping,*unrelated]:
        subset=[r for r in source if r['intent']==intent][:50 if intent in mapping else 25]
        for r in subset:
            cases.append(dict(query=r['instruction'],expected_id=mapping.get(intent,''),record_number=r['record_number'],intent=intent,provenance=r['provenance']))
    with (folder/'testing/bitext_lookup.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(cases[0]))
        w.writeheader()
        w.writerows(cases)
    seen={r['record_number'] for r in cases}
    fresh=[dict(query=r['instruction'],expected_id=mapping.get(r['intent'],''),record_number=r['record_number'],
                intent=r['intent'],provenance=r['provenance']) for r in source
           if r['record_number'] not in seen and r['intent'] in [*mapping,*unrelated]]
    assert len(fresh)==1762 and len(seen)==500
    with (folder/'testing/bitext_fresh.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(fresh[0]))
        w.writeheader()
        w.writerows(fresh)
    evaluate('fresh_current',fresh)
    evaluate('bitext_lookup',cases)
    evaluate('blind_current',read('testing/blind.csv'))
    evaluate('final_current',read('testing/final.csv'))

    evaluate('retest_74',read('results/previous_74.csv'))
    evaluate('new100',read('testing/new100.csv'))
    evaluate('challenge_current',read('testing/challenge.csv'))
    evaluate('reserved100',read('testing/reserved100.csv'))
    evaluate('audit100',read('testing/audit100.csv'))

    from train_intent import clean
    seen=set()
    for path in [*(folder/'testing').glob('*.csv'),folder/'training/fit.csv',folder/'validation/validation.csv']:
        if path.stem!='independent108':
            for row in read(path.relative_to(folder)):
                seen.add(clean(row.get('query',row.get('instruction',''))))
    seen.update(clean(t) for line in (ROOT/'ml/topics.txt').read_text().splitlines() for t in line.split('|'))
    audit=read('testing/independent108.csv')
    normalized={clean(r['query']) for r in audit}
    assert len(normalized)==len(audit)==108 and not normalized.intersection(seen)
    evaluate('independent108',audit)
