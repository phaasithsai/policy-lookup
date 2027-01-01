"""Frozen sparse TF-IDF, linear and two-hidden-layer network inference."""
import json
import math
from functools import lru_cache
from pathlib import Path
from lightweight import vector

@lru_cache(maxsize=1)
def weights():
    return json.loads(Path(__file__).with_name('router.json').read_text(encoding='utf8'))

@lru_cache(maxsize=1)
def indices():
    return {k:{t:i for i,t in enumerate(block)} for k,block in weights()['blocks'].items()}

def affine(features,matrix,bias):
    result=bias.copy()
    for i,x in features:
        if x:
            for j,v in enumerate(matrix[i]):
                result[j]+=x*v
    return result

def predict_pair(text,p):
    row=[]
    offset=0
    for kind,idf in p['blocks'].items():
        index=indices()[kind]
        row.extend((offset+index[t],x) for t,x in vector(text,kind,idf).items())
        offset+=len(idf)
    linear=affine(row,p['linear'],p['bias'])
    for w,b in p['layers']:
        z=affine(row,w,b)
        row=[(i,x) for i,x in enumerate(z) if x>0]
    peak=max(z)
    ex=[math.exp(x-peak) for x in z]
    total=sum(ex)
    return [x/total for x in ex],linear

def rescue(text):
    p=weights()
    prob,linear=predict_pair(text,p)
    first,second=sorted(range(len(linear)),key=linear.__getitem__,reverse=True)[:2]
    if prob[first]>=p['prob'] and linear[first]-linear[second]>=p['margin']:
        label=p['classes'][first]
        if label!='other':
            return label
    return None

def supported(label,text,required):
    import re
    evidence = {
        'missing items': r'missing|short|only|fewer|without|forgot|absent|left out|never|not|didn t|no .+ (?:inside|in the)|incomplete|half|instead',
        'order cancellation': r'cancel\w*|stop|halt|void|withdraw|call off|abort|prevent',
        'account deletion': r'delet\w*|erase|remove|close|deactivat\w*|terminat\w*|wipe',
        'duplicate payment': r'twice|two|double|second|duplicate|again|2',
        'missing delivery': r'never|not|didn t|missing|disappeared|nothing|lost|empty|gone',
    }
    for rules in (required,evidence):
        if label in rules and not re.search(r'\b(?:'+rules[label]+r')\b',text):
            return False
    return True
