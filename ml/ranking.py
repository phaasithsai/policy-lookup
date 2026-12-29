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


MODELS=train()
KNOWN={label.casefold() for label in MODELS[0].labels if label!=OTHER}

# Only route independent Bitext intents when the ticket also names the
# relevant object. Do not infer eligibility or take an action.
BRIDGE={
    'get_invoice': ('invoice download',r'invoice|receipt|bill'),
    'cancel_order': ('order cancellation',r'cancel|cancellation|stop|void|abort|withdraw|call off'),
    'track_refund': ('refund tracking',r'refund|reimbursement|money'),
    'recover_password': ('password reset',r'password|passcode|passphrase'),
    'delete_account': ('account deletion',r'account|profile'),
}
OUTSIDE={'change_order','change_shipping_address','check_cancellation_fee',
         'check_payment_methods','check_refund_policy','create_account','delivery_options',
         'edit_account','newsletter_subscription','set_up_shipping_address','switch_account',
         'contact_human_agent','place_order'}

def base_topic(text,aliases,intent=None):
    if intent in OUTSIDE and re.search(r'\b(change|edit|modify|update|newsletter|fee|fees|options|methods|policy|address|quantity|create|switch|agent|place|subscribe|add|shipping|payment methods)\b',text):
        return None
    if intent=='cancel_order' and not re.search(r'\b(orders?|purchase|shipment|delivery)\b',text):
        intent=None
    if intent=='delete_account' and not re.search(r'\b(delete|deletion|erase|remove|terminate|close|deactivate|wipe|cancel)\b',text):
        intent=None
    if intent in BRIDGE:
        topic,object_pattern=BRIDGE[intent]
        if re.search(r'\b(?:'+object_pattern+r')s?\b',text) and not re.search(
                r'\b(?:incorrect|wrong|wifi|router|edit|change|dispute|amend|update|mistake|error)\b',text):
            return topic
    if 'missing items' in aliases:
        return 'missing items'
    # Distinguish connectivity symptoms from the affected product.
    label,value=classify(text,MODELS)
    if label=='VPN connection failure' and not re.search(r"\b(vpn|remote|tunnel|virtual private|company network|corporate network)\b",text):
        return None
    if label=='Software installation' and not re.search(r"\b(install\w*|software|app|application|program|setup|set up)\b",text):
        return None
    if label=='Invoice download' and re.search(r"\b(incorrect|wrong|dispute|amend|update|edit|change|correct|mistake|error)\b",text):
        return None
    if label=='Verification code missing' and re.search(r'\b(promo|promotional|discount|coupon|voucher|gift|error)\b',text):
        return None
    if label=='Order cancellation' and not re.search(r'\b(cancel\w*|stop|void|halt|abort|withdraw|call off|changed my mind|do not ship)\b',text):
        return None
    if label=='Password reset' and re.search(r'\b(router|wifi|modem|wireless)\b',text):
        return None
    if label=='Duplicate payment' and not re.search(r'\b(two|twice|double|duplicate|duplicated|2|repeated|multiple|again)\b',text):
        return None
    if label=='Damaged item' and re.search(r'\b(cracked|smashed|shattered|crushed|defective)\b',text):
        return label.casefold()
    if label!=OTHER and value>=0:
        return label.casefold()
    if aliases and label!=OTHER:
        expanded,confidence=classify(text+' '+' '.join(aliases),MODELS)
        if expanded==label and confidence>=0:
            return label.casefold()
    return None

VOCAB = json.loads(Path(__file__).with_name('intent_terms.json').read_text(encoding='utf8'))['terms']
INTENT_TERMS = {k: frozenset(v) for k,v in VOCAB.items()}
BRIDGED_TOPICS = {v[0] for v in BRIDGE.values()}
PREFIXES = ('canc','acoun','accou','pass','pwd','invoic','reimburs','refund','bill')
CONFLICTS = set('wifi router modem hardware incorrect wrong dispute update change edit error gift card subscription'.split())


def previous_topic(text, aliases, intent=None):
    tokens = set(text.split())
    result = base_topic(text, aliases, intent)
    if result and result not in BRIDGED_TOPICS:
        return result
    evidence = INTENT_TERMS.get(intent, frozenset()) & tokens
    if intent in OUTSIDE and (evidence or intent == 'check_refund_policy'):
        return None
    if intent in BRIDGE and not tokens.intersection(CONFLICTS):
        if evidence or any(t.startswith(PREFIXES) for t in tokens):
            return BRIDGE[intent][0]
    return result


def route_topic(text, aliases, intent=None):
    # Prefer explicit descriptions of the incident over generic object words.
    if re.search(r'\b(newsletter|unsubscribe|marketing messages|leave (?:a )?review|rate (?:my |the )?courier|shop for|buying|purchasing)\b', text):
        return None
    if re.search(r'\b(?:request|want|need|apply for|get) (?:a |an )?(?:new )?refund\b',text) and not re.search(
            r'\b(status|pending|already|waiting|initiated|issued|track)\b',text):
        return None
    if 'unauthorized login unknown device' in aliases:
        return 'unauthorized login'
    if re.search(r'\b(?:keyboard|headphones?|mouse|monitor|battery|screen|microphone|projector)\b',text) and not re.search(
            r'\b(arrived|shipment|delivery|package|delivered|parcel|order|box|vpn|printer|refund|invoice|payment|charged|reimbursement)\b',text):
        return None
    if re.search(r'\b(?:account|profile|login|sign in|attempts?)\b',text) and re.search(r'\b(locked|blocked|lockout|unlock|frozen)\b',text):
        return 'account lockout'
    if re.search(r'\b(verification|otp|one time|sms)\b',text) and re.search(r'\b(missing|arrived|received|resend|never|no|waiting|hasn t|didn t)\b',text):
        return 'verification code missing'
    if re.search(r'\b(arrived|shipment|delivery|package|delivered|parcel|box|contents)\b',text) and re.search(
            r'\b(shattered|cracked|smashed|broken|damaged|crushed|in pieces)\b',text):
        return 'damaged item'
    if re.search(r'\b(items?|part|bag|contents|some|half)\b',text) and re.search(r'\b(missing|left out|short|omitted)\b',text):
        return 'missing items'
    if re.search(r'\b(refund|reimbursement|rebate)\b',text) and re.search(
            r'\b(how far|pending|track|status|started|still waiting|issued|initiated|credited)\b',text) and 'policy' not in text:
        return 'refund tracking'
    # A confidently classified out-of-library action should not turn into
    # an incident merely because the query mentions a product or profile.
    if intent in {'switch_account', 'place_order', 'newsletter_subscription'}:
        if not re.search(r'\b(missing|damaged|broken|hacked|unfamiliar|suspicious|locked|charged|stolen|unauthorized)\b', text):
            return None
    if intent == 'recover_password' and re.search(r'\b(pin|pass|password|pwd|passcode|access key|key)\b', text):
        if not re.search(r'\b(otp|one time|verification|router|wifi|modem|wireless|bank|card|atm|file|folder|document)\b', text):
            return 'password reset'
    if intent == 'track_refund' and re.search(r'\b(rebate|compensation|restitution|reimbursement)\b', text):
        return 'refund tracking'
    if intent == 'cancel_order' and re.search(r'\b(dont|don t|do not|no longer) want (?:my |the |this |that )?(order|purchase)\b',text):
        return 'order cancellation'
    return previous_topic(text, aliases, intent)

# A single word like "close" or "program" is not sufficient evidence.
REQUIRED = {
    'account deletion': r'account\w*|accou\w*|acount\w*|profile\w*|data|privacy|user|membership',
    'software installation': r'install\w*|software|setup|set up|app|application|computer|workstation|laptop',
    'email delivery failure': r'bounc\w*|fail\w*|return\w*|reject\w*|stuck|outbox|mailbox|undeliver\w*|outgoing|error|cannot|can t|not|unable',
    'delayed delivery': r'late|delay\w*|behind|overdue|transit|waiting|waited|eta|past|hours?|minutes?|slow',
}

def topic_for(text, aliases, intent=None):
    if re.search(r'\b(delivery|package|order|parcel|shipment)\b',text) and re.search(
            r'\b(?:never|did not|didn t|haven t|not) (?:get|got|receive|received|arrived?)\b',text):
        return 'missing delivery'
    if re.search(r'\b(overdue|late|delayed)\b',text) and re.search(
            r'\b(courier|parcel|delivery|order|transit|shipment|driver|package)\b',text):
        return 'delayed delivery'
    label=route_topic(text,aliases,intent)
    if label in REQUIRED and not re.search(r'\b(?:'+REQUIRED[label]+r')\b',text):
        return None
    return label
