"""Offline, deterministic training. Only validation labels choose the fallback."""
from pathlib import Path
import csv, json, random, re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion
from sklearn.svm import LinearSVC
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import accuracy_score, f1_score
from threadpoolctl import threadpool_limits
from check_lookup import policies, folder, read, lookup

here = Path(__file__).parent
labels = {p['policyId']:p['name'].casefold() for p in policies}
labels['other']='other'
ids = {v:k for k,v in labels.items()}
def norm(q):
    return ' '.join(re.findall(r'[^\W_]+',q.casefold()))
def lines(name):
    for line in (here/(name+'.txt')).read_text(encoding='utf-8-sig').splitlines():
        key,*examples=line.split('|')
        for q in examples:
            yield norm(q),labels.get(key,key.casefold())
def write(file, header, rows):
    with (folder/file).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(header)
        w.writerows(rows)

def dataset():
    rng=random.Random(731)
    rows={}
    def add(q,label,source):
        rows.setdefault(norm(q),(label,source))
    for q,label in [*lines('topics'),*lines('router_samples')]:
        add(q,label,'Policy Lookup seeds')
    for label,objects in {
        'missing items':'item|product|piece|accessory|dish|side|drink|one of the items|part of the order|charger|adapter|fries|one product|sauce|sandwich|cable|headphones',
        'missing delivery':'parcel|shipment|whole order|entire order|delivery|package|order',
        'verification code missing':'otp|verification code|login code|security sms|authentication text|one time password',
        'refund tracking':'refund|reimbursement|money back|refund credit',
        'invoice download':'invoice|tax bill|receipt|purchase receipt',
        'other':'voucher|gift code|discount|tracking number|confirmation mail|promo code|coupon|points|newsletter|order confirmation'
    }.items():
        for obj in objects.split('|'):
            for template in ('never received my {}','my {} did not arrive','still no {}','where is my missing {}','they did not include the {}','my {} has not come','i didnt get the {}','{} not delivered'):
                add(template.format(obj),label,'Synthetic object templates')
    for (q,(label,_)) in list(rows.items()):
        for prefix,suffix in [('please help ',' with this'),('',' what should i do'),('customer says ',' today')]:
            add(prefix+q+suffix,label,'Synthetic context')
        words=q.split()
        for i,w in enumerate(words):
            if len(w)>=5:
                j=rng.randrange(1,len(w)-1)
                add(' '.join(words[:i]+[w[:j]+w[j+1]+w[j]+w[j+2:]]+words[i+1:]),label,'Synthetic typo')
    mapping=dict(get_invoice='invoice download',cancel_order='order cancellation',recover_password='password reset',
                 track_refund='refund tracking',delete_account='account deletion')
    from ranking import OUTSIDE
    examples=read('training/fit.csv')
    rng.shuffle(examples)
    counts={}
    for row in examples:
        intent=row['intent']
        if intent not in mapping and intent not in OUTSIDE: continue
        if counts.get(intent,0)>=(130 if intent in mapping else 22): continue
        counts[intent]=counts.get(intent,0)+1
        add(re.sub(r'\{\{.*?\}\}',' ',row['instruction']),mapping.get(intent,'other'),row['provenance']+' #'+row['record_number'])
    return rows

def fit():
    train=dataset()
    val=list(lines('router_validation'))
    assert not set(train).intersection(q for q,_ in val)
    write('training/router.csv',['query','topic','provenance'],((q,*v) for q,v in train.items()))
    write('validation/router.csv',['query','topic'],val)
    features=FeatureUnion([('topic',TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True,max_features=3000)),
                           ('char',TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),sublinear_tf=True,max_features=5000))])
    x=features.fit_transform(list(train))
    y=[v[0] for v in train.values()]
    vx=features.transform([q for q,_ in val])
    vy=np.array([label for _,label in val])
    models={'svm':LinearSVC(C=2,random_state=731),'logistic':LogisticRegression(C=6,max_iter=500),
            'deep':MLPClassifier(hidden_layer_sizes=(64,32),max_iter=55,batch_size=128,alpha=.004,random_state=731,tol=.0005)}
    scores={}
    for name,m in models.items():
        m.fit(x,y)
        pred=m.predict(vx)
        scores[name]=dict(accuracy=accuracy_score(vy,pred),macro_f1=f1_score(vy,pred,average='macro'))
        print(name,scores[name],flush=True)
    # Only rescue abstentions when independent linear and neural decisions agree.
    best=max(('svm','logistic'),key=lambda k:scores[k]['macro_f1'])
    linear=models[best]
    deep=models['deep']
    assert np.array_equal(linear.classes_,deep.classes_)
    out=dict(training_rows=len(train),validation_rows=len(val),validation=scores,linear=best,epochs=deep.n_iter_)
    hit=deep.predict(vx)
    agreed=(hit==linear.predict(vx)) & (hit!='other')
    confidence=deep.predict_proba(vx).max(axis=1)
    margins=np.sort(linear.decision_function(vx),axis=1)
    gap=margins[:,-1]-margins[:,-2]
    choices=[]
    for cutoff in (.65,.8,.9,.95,.99):
        for margin in (.1,.25,.45,.65,1):
            keep=agreed & (confidence>=cutoff) & (gap>=margin)
            correct=int(sum(keep & (hit==vy)))
            wrong=int(sum(keep & (hit!=vy)))
            choices.append((correct-5*wrong,cutoff,margin,correct,wrong))
    _,prob,margin,good,bad=max(choices)
    out.update(min_probability=prob,min_margin=margin,validation_accepted_correct=good,validation_accepted_wrong=bad)
    print(out,flush=True)
    (folder/'results/router_validation.json').write_text(json.dumps(out,indent=2))
    blocks={name:dict(zip(v.get_feature_names_out(),v.idf_)) for name,v in features.transformer_list}
    def pack(a):
        return a.round(7).tolist()
    params=dict(blocks=blocks,classes=deep.classes_.tolist(),prob=prob,margin=margin,
                linear=pack(linear.coef_.T),bias=pack(linear.intercept_),
                layers=[[pack(w),pack(b)] for w,b in zip(deep.coefs_,deep.intercepts_)])
    (here/'router.json').write_text(json.dumps(params,separators=(',',':')),encoding='utf8')
    from router import predict_pair
    for q,n,l in zip([q for q,_ in val],deep.predict_proba(vx),linear.decision_function(vx)):
        actual=predict_pair(q,params)
        assert np.allclose(actual[0],n,atol=1e-5) and np.allclose(actual[1],l,atol=1e-5)

if __name__=='__main__':
    with threadpool_limits(limits=1):
        fit()
