"""Local support desk. The service never generates resolution text."""
import json
import math
import re
from collections import Counter
from ranking import COMPACT, KNOWN, topic_for
import evidence, library_rank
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
    # Recognize common title variants without assuming any policy ID or response.
    title_aliases = {
        'missing item': 'missing items', 'item missing': 'missing items',
        'item not received': 'missing items', 'missing product': 'missing items',
        'missing items policy': 'missing items', 'missing item policy': 'missing items',
        'item missing policy': 'missing items', 'missing parcel': 'missing delivery',
        'order not received': 'missing delivery', 'package not received': 'missing delivery'
    }
    topic=None
    if KNOWN.intersection(titles) or any(t in title_aliases for t in titles):
        plain=evidence.focus(normalize_query(evidence.focus_request(text))[0])
        corrected_case=evidence.credential_typo(plain)
        if corrected_case!=plain:
            changes.update({a:b for a,b in zip(plain.split(),corrected_case.split()) if a!=b})
            plain=corrected_case
        _,aliases=normalize_query(plain)
        intent_hint=predict(plain)
        topic=topic_for(plain,aliases,intent_hint)
        # Retry confident one-edit corrections only after abstention.
        if not topic and changes:
            corrected=' '.join(changes.get(w,w) for w in tokens)
            if set(changes.values()).intersection({'order','purchase','password','invoice','refund'}):
                topic=topic_for(corrected,aliases,predict(corrected))
        if not topic:
            import router
            from ranking import OUTSIDE, REQUIRED
            from normalization import receipt_topic
            # Explicit exclusions take precedence over learned similarity.
            if (receipt_topic(plain) != "exclude" and intent_hint not in OUTSIDE
                    and not re.search(r"\b(?:router|wifi|wireless|coupon|voucher|promo|discount|tracking number|gift card|change address|uninstall|incorrect|wrong size|amend|subscription|requirements|fees?|eligibility)\b",plain)):
                candidate=router.rescue(plain)
                if candidate and router.supported(candidate,plain,REQUIRED):
                    topic=candidate
        if re.search(r"\b(?:arrived safely|delivered safely|works? (?:fine|again|perfectly)|issue resolved|problem solved|all sorted)\b",plain) and not re.search(r"\b(?:but|except|however|without|still|missing|damaged|not|never)\b",plain):
            topic=None
        elif re.search(r"\b(?:want|like|need|please|request)\b.*\b(?:profile|account) (?:to be )?(?:erased|deleted|removed|deactivated)\b",plain):
            topic="account deletion"
        elif re.search(r"\b(?:uninstall\w*|remove (?:an? |the )?(?:app|software|program)|(?:toner|paper|cartridge|ink)\b.*(?:low|empty)|(?:need\w*|out of|more|low on) (?:more )?(?:toner|paper|ink|cartridges?))\b",plain):
            topic=None
        elif re.search(r"\b(?:second|another|extra|duplicate) (?:debit|payment|charge|deduction)\b",plain):
            topic="duplicate payment"
        elif re.search(r"\b(?:2fa|otp|verification|two factor)\b",plain) and re.search(r"\b(?:no|not|never|hasn t|didn t|missing|resend)\b",plain):
            topic="verification code missing"
        elif re.search(r"\bvpn\b",plain) and re.search(r"\b(?:cuts? out|drops?|unstable|intermittent|disconnect\w*)\b",plain):
            topic="vpn connection failure"
        elif re.search(r"\b(?:wrong (?:colour|color|size|product|item)|delivered (?:to me )?in full|not missing|no longer missing)\b",plain):
            topic=None
        elif re.search(r"\b(?:invoice|receipt)\b",plain) and re.search(r"\b(?:typo|incorrect|mistake|amend|correct|edit|wrong|change)\b",plain):
            topic=None
        elif re.search(r"\bduplicate (?:invoice|receipt)\b",plain):
            topic="invoice download"
        elif re.search(r"\b(?:password|login|sign in)\b",plain) and re.search(r"\b(?:blocked|locked|lockout)\b",plain) and "card" not in tokens:
            topic="account lockout"
        elif re.search(r"\b(?:somebody|someone|stranger) (?:else )?(?:signed|logged) (?:in|into)\b",plain):
            topic="unauthorized login"
        elif re.search(r"\b(?:dent|dented)\b",plain) and re.search(r"\b(?:item|product|arrival|arrived|parcel|delivery)\b",plain):
            topic="damaged item"
        topic=evidence.resolve(plain,topic)
        if evidence.reject(plain,topic):
            topic=None
    if re.search(r"\b(?:do not|don t|never|not asking to|no need to) (?:want to )?(?:delete|cancel|close|erase|remove|deactivate|terminate|reset)\b",plain):
        topic=None
    if topic:
        titles=[topic if title_aliases.get(t)==topic else t for t in titles]
    if not useful & vocab and topic not in titles and all(t in KNOWN for t in titles):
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
    query_terms=set(library_rank.terms(plain))
    for row, score, doc, name, policy in zip(rows, scores, documents,titles,policies):
        bonus=0.
        shared = sorted(useful & set(words(doc)))
        if name in KNOWN:
            if name!=topic:
                continue
        else:
            bonus=library_rank.evidence(query_terms,doc,policy,changes)
            if bonus is None or (score<.035 and bonus<.12):
                continue
        # Require evidence for both action and subject before using the learned intent.
        hints = intent.split('_') if intent else []
        title = words(row['name'])
        supported = len(hints) >= 2 and all(
            any(w.startswith(h[:5]) for w in title) and any(w.startswith(h[:5]) for w in useful)
            for h in hints if h not in STOP)
        rank = score + bonus + (.08 if supported else 0) + (.35 if name==topic else 0)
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
    # One tie-breaking rule at the vocabulary cutoff, including large reports.
    from lightweight import corpus as report_corpus
    _, matrix = report_corpus(documents,'report',STOP)
    for i, row in enumerate(matrix):
        topics[i] = sorted(row,key=lambda t:(-round(row[t],12),t))[:5]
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
