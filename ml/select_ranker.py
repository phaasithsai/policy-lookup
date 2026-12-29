"""Choose on the development set only. Never read the final evaluation here."""
import csv
from fit_ranking import train, classify, OTHER
from train_intent import ROOT
from threadpoolctl import threadpool_limits

folder=ROOT/'public'
def read(path):
    with path.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
titles={r['Policy ID']:r['Policy Name'] for p in (folder/'training/policies').glob('*.csv') for r in read(p)}
dev=read(folder/'testing/challenge.csv')
rows=[]
with threadpool_limits(limits=1):
    for ranker in ['svc','logistic']:
        for gate in ['logistic','svc']:
            models=train(ranker,gate)
            scores=[classify(r['query'],models) for r in dev]
            for cutoff in [0,.25,.5]:
                tp=tn=0
                for r,(label,value) in zip(dev,scores):
                    selected=label if value>=cutoff else OTHER
                    if r['expected_id']:
                        tp+=int(selected==titles[r['expected_id']])
                    else:
                        tn+=int(selected==OTHER)
                rows.append([ranker,gate,cutoff,tp,tn,round((tp/18+tn/6)/2,5)])
            print(ranker,gate,rows[-3:])
            if ranker=='svc' and gate=='logistic':
                for r,(label,value) in zip(dev,scores):
                    print(r['expected_id'],label,round(value,2))
with (folder/'results/model_selection.csv').open('w',newline='') as f:
    writer=csv.writer(f)
    writer.writerow(['ranker','gate','cutoff','positive_18','unrelated_6','balanced_score'])
    writer.writerows(rows)
