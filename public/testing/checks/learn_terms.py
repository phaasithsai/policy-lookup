"""Rebuild intent vocabulary using only the original training partition."""
import csv, json
from collections import Counter, defaultdict
from train_intent import ROOT, clean

def learn():
    freq=Counter()
    by_class=defaultdict(Counter)
    with (ROOT/'public/training/fit.csv').open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            terms=set(clean(r['instruction']).split())
            freq.update(terms)
            by_class[r['intent']].update(terms)
    return {k:sorted(t for t,n in counts.items() if n>=3 and len(t)>=3 and n/freq[t]>=.55)
            for k,counts in by_class.items()}

if __name__=='__main__':
    data=dict(source='Modified from Bitext by Policy Lookup, CDLA-Sharing-1.0 https://cdla.dev/sharing-1-0/',terms=learn())
    for path in ['ml/intent_terms.json','public/training/intent_terms.json']:
        (ROOT/path).write_text(json.dumps(data,indent=2,sort_keys=True),encoding='utf8')
