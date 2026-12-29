"""Local support desk. The service never generates resolution text."""
import json
import math
import re
from collections import Counter
from ranking import COMPACT, KNOWN, topic_for
from normalization import normalize_query, clean_case

if COMPACT:
    from lightweight import ENGLISH_STOP_WORDS, corpus, vector, dot
else:
    from sklearn.feature_extraction.text import TfidfVectorizer, ENGLISH_STOP_WORDS
from intent_features import ROOT, clean, features

MODEL = json.loads((ROOT / 'app/js/intent-weights.js').read_text(encoding='utf8')
                   .split('const IntentWeights = ', 1)[1].split(';\n', 1)[0])
STOP = ENGLISH_STOP_WORDS | {'issue', 'policy', 'please', 'help', 'customer', 'problem', 'request'}


def predict(text):
    scores = [0.] * len(MODEL['labels'])
    norm = 0
    for term, count in Counter(features(clean(text[:4096]))).items():
        row = MODEL['features'].get(term)
        if row:
            value = (1 + math.log(count)) * row[0]
            norm += value ** 2
            for i, weight in enumerate(row[1:]):
                scores[i] += weight * value
    if not norm:
        return None
    ranked = sorted(((s / math.sqrt(norm) + b, label)
                     for s, b, label in zip(scores, MODEL['bias'], MODEL['labels'])), reverse=True)
    (score, label), (second, _) = ranked[:2]
    if score >= 0 and score - second >= .5:
        return label
    return None


def norm(text):
    return ' '.join(text.casefold().split())


def words(text):
    return re.findall(r'[^\W_]+', text.casefold())


def field(p, *keys):
    return next((p[k] for k in keys if isinstance(p.get(k), str) and p[k].strip()), '')


def record(p):
    return {
        'id': field(p, 'policyId', 'id') if p.get('hasExplicitId', True) else '',
        'name': field(p, 'name', 'title'),
        'conditions': field(p, 'conditions', 'problemDescription'),
        'exceptions': field(p, 'exceptions'),
        'resolution': field(p, 'resolution', 'approvedSolution') if p.get('hasExplicitResolution', True) else '',
        'source': field(p, 'sourceDocName', 'sourceDocumentName'),
        'location': field(p, 'pageOrRow'),
    }


def index(documents):
    vocab = {w for doc in documents for w in words(doc)}
    if COMPACT:
        return vocab, [(kind, *corpus(documents,kind)) for kind in ('word','char')]
    else:
        models = []
        for options in [dict(ngram_range=(1, 2), stop_words='english'),
                        dict(analyzer='char_wb', ngram_range=(3, 5))]:
            vectorizer = TfidfVectorizer(sublinear_tf=True, **options)
            try:
                models.append((vectorizer, vectorizer.fit_transform(documents)))
            except ValueError:
                continue
        return vocab, models


def correction(word, vocab):
    # Only unique, single-edit English candidates. Never rewrite numbers or IDs.
    if word in vocab or word in STOP or not re.fullmatch('[a-z]{5,24}', word):
        return word
    candidates = set()
    for i in range(len(word) + 1):
        a, b = word[:i], word[i:]
        candidates.add(a + b[1:])
        candidates.add(a + b[1:2] + b[:1] + b[2:])
        for c in 'abcdefghijklmnopqrstuvwxyz':
            candidates.update([a+c+b, a+c+b[1:]])
    hits = candidates & vocab
    return next(iter(hits)) if len(hits) == 1 else word


def lookup(text, policies):
    if not isinstance(text, str) or not text.strip() or len(text) > 12000:
        raise ValueError('Enter a ticket or policy ID of up to 12,000 characters.')
    cleaned = clean_case(text)
    if not cleaned:
        raise ValueError("Only timestamps or message headers were found. Include the case description.")
    result = match_cleaned(cleaned, policies)
    if cleaned != text.strip():
        result['cleanedText'] = cleaned
    return result


def match_cleaned(text, policies):
    if not isinstance(policies, list) or not 0 < len(policies) <= 5000 or not all(isinstance(p, dict) for p in policies):
        raise ValueError('Choose a library with 1 to 5,000 policies.')
    rows = [record(p) for p in policies]
    for key in ('id', 'name', 'conditions'):
        matches = [r for i, r in enumerate(rows) if norm(r[key]) == norm(text) and
                   (key != 'name' or policies[i].get('hasExplicitTitle', True))]
        if matches:
            return dict(status='exact' if len(matches) == 1 else 'duplicate', basis=key,
                        total=len(matches), results=matches[:10], corrections={})
    documents = tuple(' '.join([r['name'], r['name'], r['conditions'] or field(p, 'mainText', 'rawText'),
                                field(p, 'category'), ' '.join(k for k in p['keywords'] if isinstance(k, str))
                                if isinstance(p.get('keywords'), list) else ''])
                      for r, p in zip(rows, policies))
    if sum(map(len, documents)) > 2_000_000:
        raise ValueError('Select a smaller document for similarity search.')
    vocab, models = index(documents)
    plain, aliases = normalize_query(text)
    tokens = words(plain)
    changes = {}
    for token in list(dict.fromkeys(tokens))[:80]:
        fixed = correction(token, vocab)
        if fixed != token:
            changes[token] = fixed
    query = ' '.join(changes.get(w, w) for w in tokens)
    # Add only vocabulary found in the active library. Keep exact decisions independent.
    expanded = [w for w in words(' '.join(aliases)) if w in vocab and w not in query.split()]
    query = ' '.join([query, *expanded]).strip()
    useful = set(words(query)) - STOP
    # Match topics by explicit title, never by the sample policy ID. Unknown
    # titles in mixed libraries retain independent document-based retrieval.
    titles=[norm(r['name']) if p.get('hasExplicitTitle',True) else '' for r,p in zip(rows,policies)]
    topic=None
    if KNOWN.intersection(titles):
        topic=topic_for(plain,aliases,predict(plain))
        # Retry confident one-edit corrections only after abstention.
        if not topic and changes:
            corrected=' '.join(changes.get(w,w) for w in tokens)
            if set(changes.values()).intersection({'order','purchase','password','invoice','refund'}):
                topic=topic_for(corrected,aliases,predict(corrected))
    if re.search(r"\b(?:do not|don t|never|not asking to|no need to) (?:want to )?(?:delete|cancel|close|erase|remove|deactivate|terminate|reset)\b",plain):
        topic=None
    if not useful & vocab and topic not in titles:
        return dict(status='none', results=[], corrections=changes)
    scores = [0.] * len(rows)
    if COMPACT:
        for kind, idf, matrix in models:
            weight = .65 if kind == 'word' else .35
            q = vector(query,kind,idf)
            scores = [s + weight * dot(row,q) for s,row in zip(scores,matrix)]
    else:
        for vec, matrix in models:
            weight = .65 if vec.analyzer == 'word' else .35
            similarity = (matrix @ vec.transform([query]).T).toarray().ravel()
            scores = [s + weight * float(v) for s, v in zip(scores, similarity)]
    intent = None if re.search(r"\b(no|not|never|without|don t)\b", query) else predict(query)
    ranked = []
    for row, score, doc, name in zip(rows, scores, documents,titles):
        shared = sorted(useful & set(words(doc)))
        if name in KNOWN:
            if name!=topic:
                continue
        elif score < .095 or not shared:
            continue
        # Require evidence for both action and subject before using the learned intent.
        hints = intent.split('_') if intent else []
        title = words(row['name'])
        supported = len(hints) >= 2 and all(
            any(w.startswith(h[:5]) for w in title) and any(w.startswith(h[:5]) for w in useful)
            for h in hints if h not in STOP)
        rank = score + (.08 if supported else 0) + (.35 if name==topic else 0)
        ranked.append((rank, dict(row, similarity=round(score * 100, 1),
                                  shared=shared[:8], intent=intent if supported else None)))
    ranked.sort(key=lambda pair: -pair[0])
    return dict(status='review' if ranked else 'none', corrections=changes,
                results=[r for _, r in ranked[:3]])


def report(policies):
    """Extract fields separately from learned topics, preserving provenance."""
    if not isinstance(policies, list) or not 0 < len(policies) <= 5000 or not all(isinstance(p, dict) for p in policies):
        raise ValueError('Select a document with 1 to 5,000 policies.')
    rows = [record(p) for p in policies]
    counts = Counter(norm(r['id']) for r in rows if r['id'])
    documents = [' '.join([r['name'], r['conditions'] or field(p, 'mainText', 'rawText')])
                 for r, p in zip(rows, policies)]
    topics = [[] for _ in rows]
    if COMPACT:
        _, matrix = corpus(documents,'report',STOP)
        for i, row in enumerate(matrix):
            topics[i] = sorted(row,key=lambda t:(-row[t],t))[:5]
    else:
        vectorizer = TfidfVectorizer(stop_words=sorted(STOP), sublinear_tf=True, max_features=15000)
        try:
            matrix = vectorizer.fit_transform(documents)
        except ValueError:
            matrix = None
        if matrix is not None:
            terms = vectorizer.get_feature_names_out()
            for i, vector in enumerate(matrix):
                topics[i] = [str(terms[vector.indices[j]]) for j in vector.data.argsort()[::-1][:5]]
    for i, (row, p) in enumerate(zip(rows, policies)):
        flags = ['Missing ' + key for key in ('id', 'conditions', 'resolution') if not row[key]]
        if not row['name'] or not p.get('hasExplicitTitle', True):
            flags.append('No explicit title')
        if row['id'] and counts[norm(row['id'])] > 1:
            flags.append('Duplicate ID')
        row.update(terms=topics[i], flags=flags, category=field(p, 'category'),
                   excerpt=field(p, 'rawText', 'mainText')[:1200])
    return dict(rows=rows, total=len(rows), responses=sum(bool(r['resolution']) for r in rows),
                exceptions=sum(bool(r['exceptions']) for r in rows),
                flagged=sum(bool(r['flags']) for r in rows),
                categories=dict(Counter(r['category'] for r in rows if r['category'])))



if __name__ == '__main__':
    from service import run
    run(lookup, report)
