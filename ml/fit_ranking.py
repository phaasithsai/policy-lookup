"""Learn topic ranking and when to abstain. No uploaded data enters these models."""
from pathlib import Path
import json
import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer, ENGLISH_STOP_WORDS
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.pipeline import FeatureUnion
from sklearn.model_selection import StratifiedKFold

OTHER = 'other'
PAIRS = [(q,topic) for line in Path(__file__).with_name('topics.txt').read_text(encoding='utf-8-sig').splitlines()
         for topic,*samples in [line.split('|')] for q in [topic,*samples]]
STOP = ENGLISH_STOP_WORDS | {'please','need','want','customer','help','issue','problem','user','request','just','like','did','does','gotten','today'}

def clean_topic(text):
    tokens=re.findall('[a-z]+|[0-9]+',text.lower())
    counts={'one','two','three','four','five','six','seven','eight','nine','ten'}
    quantities=sum(w in counts or w.isdigit() for w in tokens)>=2 and any(w in tokens for w in ('only','received','got','ordered','arrived'))
    return ' '.join('quantity' if quantities and (w in counts or w.isdigit()) else w for w in tokens
                    if (w not in STOP and len(w)>1) or w in counts or w.isdigit() or w=='only')

def samples():
    return np.array([clean_topic(q) for q,_ in PAIRS]),np.array([y for _,y in PAIRS])

class Ranker:
    def __init__(self,x,y,kind):
        self.vec=FeatureUnion([
            ('words',TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True)),
            ('chars',TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),sublinear_tf=True))])
        self.mat=self.vec.fit_transform(x)
        self.y=y
        self.model=(LinearSVC(C=1,random_state=42) if kind=='svc' else
                    LogisticRegression(C=4,max_iter=300,solver='lbfgs')).fit(self.mat,y)
        self.other=y==OTHER
        self.labels=self.model.classes_

    def score(self,x):
        m=self.vec.transform(x)
        scores=self.model.decision_function(m)
        sim=(m@self.mat.T).toarray()/2
        order=scores.argsort(axis=1)
        rows=np.arange(len(x))
        best=scores[rows,order[:,-1]]
        labels=self.labels[order[:,-1]]
        same=self.y[None,:]==labels[:,None]
        evidence=np.column_stack([best,best-scores[rows,order[:,-2]],
            (sim*same).max(axis=1),sim[:,self.other].max(axis=1),
            scores[:,self.labels==OTHER].ravel()])
        return labels,evidence

def train(kind='svc',gate='logistic'):
    x,y=samples()
    features,ok=[],[]
    for a,b in StratifiedKFold(4,shuffle=True,random_state=42).split(x,y):
        labels,evidence=Ranker(x[a],y[a],kind).score(x[b])
        features.extend(evidence)
        ok.extend((labels==y[b]) & (y[b]!=OTHER))
    reject=(LogisticRegression(C=4,class_weight='balanced') if gate=='logistic'
            else LinearSVC(C=2,class_weight='balanced',random_state=42))
    return Ranker(x,y,kind),reject.fit(features,ok)

def classify(text,models):
    ranker,gate=models
    labels,evidence=ranker.score([clean_topic(text)])
    return labels[0],float(gate.decision_function(evidence)[0])



def export():
    ranker,gate=train()
    blocks=[]
    for name,vec in ranker.vec.transformer_list:
        blocks.append(dict(terms=vec.get_feature_names_out().tolist(),idf=vec.idf_.tolist()))
    data=dict(blocks=blocks, labels=ranker.labels.tolist(), weights=ranker.model.coef_.T.tolist(),
              intercept=ranker.model.intercept_.tolist(), gate=gate.coef_[0].tolist(),
              bias=float(gate.intercept_[0]), stop=sorted(ENGLISH_STOP_WORDS))
    Path(__file__).with_name('rank_weights.json').write_text(
        json.dumps(data,separators=(',',':')),encoding='utf8')

if __name__=='__main__':
    export()
