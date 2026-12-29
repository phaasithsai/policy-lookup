from pathlib import Path
import sys, csv, json, hashlib, ast, re, math
from collections import Counter
import numpy as np
from sklearn.metrics import classification_report
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'ml'))
from train_intent import SHA, clean, features, split, URL
from desk import MODEL, predict, lookup
out=root/'public'
def write(name,header,data):
    f=out/name
    f.parent.mkdir(parents=True,exist_ok=True)
    with f.open('w',newline='',encoding='utf-8-sig') as fp:
        w=csv.writer(fp)
        w.writerow(header.split())
        w.writerows(data)
def read(f):
    with f.open(encoding='utf-8-sig',newline='') as fp:
        return list(csv.DictReader(fp))
raw=out/'source/bitext.csv'
assert hashlib.sha256(raw.read_bytes()).hexdigest()==SHA
data=read(raw)
groups=np.array([' '.join(sorted(set(clean(r['instruction']).split()))) for r in data])
dev,test=split(np.arange(len(data)),groups,.15)
fit,val=split(dev,groups,.15/.85)
assert len(set(groups[fit]))+len(set(groups[val]))+len(set(groups[test]))==len(set(groups))
assert sorted([*fit,*val,*test])==list(range(len(data)))
notice='Modified by Policy Lookup from Bitext (CDLA-Sharing-1.0 https://cdla.dev/sharing-1-0/)'
for name,ids in [('training/fit',fit),('validation/validation',val),('testing/held_out',test)]:
    write(name+'.csv','record_number instruction intent provenance',((i+1,data[i]['instruction'],data[i]['intent'],notice) for i in ids))
def forced(text):
    scores=np.zeros(len(MODEL['labels']))
    norm=0
    for t,n in Counter(features(clean(text))).items():
        row=MODEL['features'].get(t)
        if row:
            v=(1+math.log(n))*row[0]
            norm+=v*v
            scores+=np.array(row[1:])*v
    return MODEL['labels'][np.argmax(scores/(math.sqrt(norm) or 1)+MODEL['bias'])]
pred=[]
for i in test:
    q=data[i]['instruction']
    pred.append((i+1,data[i]['intent'],forced(q),predict(q) or 'abstain',notice))
write('results/intent_predictions.csv','record_number expected forced runtime provenance',pred)
write('results/intent_errors.csv','record_number expected forced runtime provenance',[r for r in pred if r[1]!=r[2]])
rep=classification_report([r[1] for r in pred],[r[2] for r in pred],output_dict=True)
write('results/per_intent.csv','intent precision recall f1 support',[(k,*rep[k].values()) for k in MODEL['labels']])
ok=sum(a==b for _,a,b,c,_ in pred)
accepted=sum(c!='abstain' for _,a,b,c,_ in pred)
correct=sum(a==c for _,a,b,c,_ in pred)
summary=f"""Policy Lookup evaluation
Shipped {MODEL['algorithm']} weights, {len(MODEL['labels'])} English intents
Fit {len(fit)}, validation {len(val)}, held out {len(test)}. Zero shared normalized groups.
Forced top choice accuracy {ok}/{len(test)} ({ok/len(test):.4%}), macro F1 {rep['macro avg']['f1-score']:.6f}.
Runtime intent hint coverage {accepted}/{len(test)} ({accepted/len(test):.2%}), abstentions {len(test)-accepted}.
Correct accepted hints {correct}/{accepted} ({correct/accepted:.2%}). Correct across all rows {correct/len(test):.2%}.
The matcher can still retrieve a policy when the hint abstains.
"""
pol=[]
for f in ['orders','accounts','it']:
    for r in read(out/f'training/policies/{f}.csv'):
        pol.append(dict(policyId=r['Policy ID'],name=r['Policy Name'],keywords=r['Keywords'].split(';'),category=r['Category'],conditions=r['Conditions'],exceptions=r['Exceptions'],resolution=r['Resolution']))
assert len(pol)==18
cases=[]
for item in ast.literal_eval((root/'tests/lookup-live.js').read_text().split('const cases = ')[1].split('];')[0]+']'):
    cases.append(('regression',*item[:2],item[2] if len(item)>2 else 'review'))
for node in ast.walk(ast.parse((root/'ml/test_public.py').read_text(encoding='utf8'))):
    if isinstance(node,ast.Assign) and getattr(node.targets[0],'id','')=='examples':
        cases.extend(('paraphrase',q,k,'review') for q,k in ast.literal_eval(node.value))
for p in pol:
    cases.extend(('exact',p[f],p['policyId'],'exact') for f in ('policyId','name','conditions'))
for r in read(out/'testing/challenge.csv'):
    cases.append(('challenge',r['query'],r['expected_id'], 'review' if r['expected_id'] else 'none'))
write('testing/policy_cases.csv','suite query expected_id expected_status',cases)
results=[]
for suite,q,k,s in cases:
    rows=pol if s!='duplicate' else pol+[dict(pol[0],resolution='Conflicting test instruction')]
    a=lookup(q,rows)
    top=next(iter(a['results']),{})
    actual=top.get('id','')
    success=s==a['status'] and ((s=='duplicate' and a['total']==2) or (s!='duplicate' and actual==k and (not k or top['resolution']==next(p['resolution'] for p in pol if p['policyId']==k))))
    results.append((suite,q,k,s,actual,a['status'],success))
write('results/policy_predictions.csv','suite query expected_id expected_status actual_id actual_status passed',results)
write('results/policy_errors.csv','suite query expected_id expected_status actual_id actual_status passed',[r for r in results if not r[-1]])
summary+='\nPolicy lookup with 18 fictional policies. Checks status, first policy and stored wording where applicable.\n'
for group in ['regression','paraphrase','exact','challenge','challenge-positive','challenge-unrelated']:
    subset=[r[-1] for r in results if r[0]==group or (group.startswith('challenge-') and r[0]=='challenge' and bool(r[2])==(group=='challenge-positive'))]
    summary+=f'{group} {sum(subset)}/{len(subset)} ({sum(subset)/len(subset):.2%})\n'
summary+='The final two lines break down the challenge set. Development tests and artificial cases do not measure real customer accuracy. Similar templates can occur across Bitext splits.\n'
(out/'accuracy.txt').write_text(summary,encoding='utf8')
print(summary)
