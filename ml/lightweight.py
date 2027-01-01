"""Sparse TF-IDF and frozen classifier inference using the standard library."""
import json
import math
import re
from collections import Counter
from pathlib import Path

WEIGHTS = json.loads(Path(__file__).with_name("rank_weights.json").read_text(encoding="utf8"))
ENGLISH_STOP_WORDS = frozenset(WEIGHTS["stop"])
TOKEN = re.compile(r"(?u)\b\w\w+\b")


def terms(text, kind, stop=None):
    text = text.lower()
    if kind == "char":
        for word in text.split():
            padded = " " + word + " "
            for size in (3, 4, 5):
                for start in range(len(padded) - size + 1):
                    yield padded[start:start+size]
                if size >= len(padded):
                    break
        return
    if stop is None:
        stop = ENGLISH_STOP_WORDS if kind == "word" else ()
    previous = None
    for word in TOKEN.findall(text):
        if word in stop:
            continue
        yield word
        if previous and kind != "report":
            yield previous + " " + word
        previous = word


def vector(text, kind, idf, stop=None):
    counts = Counter(terms(text, kind, stop))
    row = {t: (1 + math.log(n)) * idf[t] for t,n in counts.items() if t in idf}
    length = math.sqrt(sum(x*x for x in row.values())) or 1
    return {t: x/length for t,x in row.items()}


def corpus(documents, kind, stop=None):
    df = Counter()
    totals = Counter()
    for doc in documents:
        if kind == "report":
            counts = Counter(terms(doc,kind,stop))
            df.update(counts.keys())
            totals.update(counts)
        else:
            df.update(set(terms(doc, kind, stop)))
    if kind == "report" and len(df) > 15000:
        df = {t:df[t] for t in sorted(totals,key=lambda t:(-totals[t],t))[:15000]}
    idf = {t: 1 + math.log((1 + len(documents))/(1 + n)) for t,n in df.items()}
    return idf, (vector(doc,kind,idf,stop) for doc in documents)


def dot(a,b):
    if len(a) > len(b):
        a,b = b,a
    return sum(value * b.get(key,0.) for key,value in a.items())


class FrozenRanker:
    """Use the two separately normalized feature blocks and the fitted rejection gate."""
    def __init__(self, pairs, clean):
        self.blocks = []
        offset = 0
        for kind,block in zip(("topic","char"),WEIGHTS["blocks"]):
            vocab = block["terms"]
            self.blocks.append((kind,dict(zip(vocab,block["idf"])),
                                {t:offset+i for i,t in enumerate(vocab)}))
            offset += len(vocab)
        self.examples = [(label,self.transform(clean(q))) for q,label in pairs]

    def transform(self,text):
        return {indices[t]:value for kind,idf,indices in self.blocks
                for t,value in vector(text,kind,idf).items()}

    def predict(self,text):
        row = self.transform(text)
        scores = WEIGHTS["intercept"].copy()
        for idx,value in row.items():
            for j,w in enumerate(WEIGHTS["weights"][idx]):
                scores[j] += w*value
        best,second = sorted(range(len(scores)),key=scores.__getitem__)[-2:][::-1]
        labels = WEIGHTS["labels"]
        label = labels[best]
        def nearest(group):
            return max(dot(row,v) for category,v in self.examples if category==group)/2
        inputs = (scores[best], scores[best]-scores[second], nearest(label),
                  nearest("other"), scores[labels.index("other")])
        return label, WEIGHTS["bias"] + sum(w*x for w,x in zip(WEIGHTS["gate"],inputs))
