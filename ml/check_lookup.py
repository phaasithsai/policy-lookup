"""Run the real lookup against frozen before/after cases."""
from pathlib import Path
import csv
from train_intent import ROOT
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
        w.writerow(['query','expected_id','actual_id','status','passed','provenance'])
        w.writerows([*r,c.get('provenance','Synthetic Policy Lookup case')] for r,c in zip(outcomes,cases))
    for positive in [True,False]:
        part=[r for r in outcomes if bool(r[1])==positive]
        print(name,'relevant' if positive else 'unrelated',sum(r[-1] for r in part),'/',len(part))
if __name__=='__main__':
    # Independent lookup audit, preselected intents and deterministic quotas.
    # Do not use the audit rows for model selection.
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
    evaluate('bitext_lookup',cases)
    evaluate('blind_current',read('testing/blind.csv'))
    evaluate('final_current',read('testing/final.csv'))
