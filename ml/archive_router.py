"""Refresh the private evaluation archive after both runtime checks."""
import csv
import hashlib
import json
import shutil
from pathlib import Path
from collections import Counter

root=Path(__file__).resolve().parents[1]
out=root/'public'
results=out/'results'
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):
    with path.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
def save(name,text):
    (out/name).write_text(text.strip()+'\n',encoding='utf8')
def preserve(name):
    target=results/('historical_'+name)
    if not target.exists():
        shutil.copyfile(out/name,target)
    return target.read_text(encoding='utf-8-sig')
old=preserve('sources.txt')
preserve('accuracy.txt')
preserve('failure_analysis.txt')
rows=read(results/'parity_local.csv')
errors=[r for r in rows if r['passed']!='True']
stats=json.loads((results/'router_validation.json').read_text())
lines=['Policy Lookup | Local evaluation','',
       'First runs on separately written synthetic cases with the 18 sample policies',
       'The two rounds used different routing revisions. Both were subsequently used for debugging.']
for file in ['first80','first52']:
    cases=read(results/(file+'.csv'))
    lines.append('\n'+file+' | results/'+file+'.csv')
    for k in ['before','deep','linear','combined']:
        good=sum(c[k]==c['expected'] for c in cases)
        lines.append(f'{k:10s} {good}/{len(cases)} ({good/len(cases):.2%})')
lines+=['','Before disables only the new fallback. Deep and linear score standalone classifiers.',
        'Combined includes exact lookup, rules, existing rankers and the guarded fallback.',
        'A correct lookup requires the expected top policy and its stored response, or no match.',
        'These are small synthetic tests. Real customer accuracy remains unknown.',
        '', 'Current regression results after tuning | results/parity_local.csv',
        f'{len(rows)-len(errors)}/{len(rows)} rows passed. {len(set(r["query"] for r in rows))} distinct input strings.',
        'Rows overlap and include development data. Do not use this as a production accuracy estimate.']
for name,count in Counter(r['suite'] for r in rows).items():
    lines.append(f'{name:25s} {count-sum(e["suite"]==name for e in errors)}/{count}')
for prefix,ext in [('parity','csv'),('report','json')]:
    same=digest(results/f'{prefix}_local.{ext}')==digest(results/f'{prefix}_compact.{ext}')
    lines.append(f'Identical local and compact {prefix} files: {same}')
save('accuracy.txt','\n'.join(lines))
save('failure_analysis.txt','Current regression misses | expected -> returned\n\n'+'\n'.join(
    f"{e['suite']} | {e['query']} | {e['expected'] or 'none'} -> {e['actual'] or 'none'}" for e in errors)
    +'\n\nFirst-run errors are preserved in results/first80.csv and results/first52.csv. Compare expected with combined. Historical 74-case analysis is in results/historical_failure_analysis.txt.')
save('models.txt',f"""Policy Lookup | Model details

The current matcher returns stored policy text. Approximate results require review.
Exact ID, explicit title and condition matches run first. The uploaded library is the only
source of responses. Models cover the sample topics. Other titles use document similarity.

1. Existing components
Word and character TF-IDF rank uploaded policies. The 27-intent Bitext linear SVM supplies
hints. A topic SVM with a logistic rejection gate uses ml/topics.txt. Compact inference
uses ml/rank_weights.json. Retrieval similarity is not calibrated confidence.

2. New supervised fallback
Training rows     {stats['training_rows']} unique normalized texts from training/router.csv
Targets           18 sample topics and other
Validation        {stats['validation_rows']} handwritten examples in validation/router.csv
Features          Word 1-2 grams and character boundary 3-5 grams, sublinear TF-IDF
Candidates        LinearSVC C=2, logistic regression C=6, MLP with 64 and 32 hidden units
Network           ReLU, Adam, batch 128, seed 731, {stats['epochs']} epochs
Validation accuracy and macro F1
"""+'\n'.join(f"{name:12s} {v['accuracy']:.2%}   {v['macro_f1']:.4f}" for name,v in stats['validation'].items())+f"""

Selected linear classifier by validation macro F1: {stats['linear']}.
When the earlier route abstains, the neural and linear predictions must agree, subject
to exclusion and evidence checks. Neural softmax threshold {stats['min_probability']}, minimum linear
score gap {stats['min_margin']}. These thresholds were tuned on validation with a penalty of five
per false suggestion. They do not represent guaranteed precision. No online learning.
The archive contains synthetic paraphrases and related templates. Similar language can
cross splits. New lookup sets exclude normalized matches with the router training rows,
validation rows and prior test queries. Existing regression sets are not independent.

Runtime weights and SHA-256
"""+'\n'.join(digest(root/p)+'  '+p for p in ['ml/router.json','ml/rank_weights.json','ml/intent_terms.json','app/js/intent-weights.js','ml/router.py','ml/desk.py','ml/normalization.py','ml/ranking.py']))
save('sources.txt',"""Policy Lookup | Data sources

Start with accuracy.txt and models.txt. This local archive is excluded from deployment.
The active website uses web/public. No uploaded user documents are in these datasets.

training/router.csv includes the source for each row. Bitext examples are sampled from
training/fit.csv with placeholders stripped and a subset of intents mapped to topics.
Other examples come from ml/topics.txt and ml/router_samples.txt, synthetic object
substitutions, context variants and adjacent-letter errors. See ml/train_router.py.
The original English Bitext source, license and partition details follow below.
New validation and evaluation queries were authored for this project. No customer logs.
See validation/router.csv, testing/router_holdout.csv and testing/router_final.csv.
results/first80.csv and results/first52.csv preserve pre-tuning predictions for each round.
results/router_holdout.csv and results/router_final.csv are retests.
The historical reports describe earlier releases only.

"""+old.split('1. Intent training data',1)[1].split('3. Policy and test sources',1)[0]+"""
Run from the project root after installing ml/requirements.txt with the local archive present
python -B ml/train_router.py
python -B ml/evaluate_router.py --validation
python -B ml/evaluate_router.py
python -B ml/evaluate_router.py --final
$env:POLICY_COMPACT='0'
python -B ml/compare_runtime.py
$env:POLICY_COMPACT='1'
python -B ml/compare_runtime.py
python -B ml/archive_router.py

The training and testing scripts require the local data archive. Inference requires only
the exported model files and application assets. See results/historical_sources.txt for
the origins of earlier regression suites and training/policies for the fictional library.
""")
for f in ('train_router.py','evaluate_router.py','router.py','archive_router.py','compare_runtime.py'):
    shutil.copyfile(root/'ml'/f,out/'testing/checks'/f)
for f in ('topics.txt','router_samples.txt'):
    shutil.copyfile(root/'ml'/f,out/'training'/f)
# Keep new case accuracy separate from iterative development scores.
if (results/'final_blind_live.csv').exists():
    audit=['Policy Lookup | New library evaluation','',
           'Final frozen revision, first run on 126 new synthetic cases',
           '18 fictional policies across bakery, city services and museum documents.',
           'The policies were used during development. The final cases were not.',
           'Same-author evaluation, not a blind external benchmark. Templates and wording may overlap.',
           'No production or user data was used. Normalized exact duplicate cases were rejected.',
           'The combined library is the primary metric. Other scopes test the same cases with documents absent.',
           'Each positive needs the expected top ID, stored response and exceptions. Negatives require no result.','']
    final=read(results/'final_blind_live.csv')
    assert final==read(results/'final_blind_compact.csv')
    for scope in ['combined','BAK','CITY','MUS']:
        sample=[r for r in final if r['library']==scope]
        correct=sum(r['passed']=='True' for r in sample)
        audit.append(f'{scope:10s} {correct}/{len(sample)} ({correct/len(sample):.2%})')
    audit+=['','Both the local HTTP service and compact Python produced identical rows.',
            'See results/final_blind_live.csv and results/final_blind_lock.json for predictions and checksums.',
            '', 'First combined runs across successive revisions, including the pilot']
    total=correct=0
    for label in ['pilot_local','transfer_local','unseen_local','mixed_compact','holdout4_local','final_blind_live']:
        summary=json.loads((results/(label+'.json')).read_text())
        passed,n=summary['scores']['combined']
        correct+=passed
        total+=n
        audit.append(f'{label:22s} {passed}/{n} ({passed/n:.2%})')
    audit += [f'Pooled across revisions {correct}/{total} ({correct/total:.2%}). This mixes different matchers.',
              'The four distinct library groups contain 72 policies in 12 CSV files. Mixed reuses the first nine libraries.',
              'First runs are preserved. Files containing verified are post-tuning checks.', '',
              'Original 18 policies, first additional challenge before tuning: 115/120.',
              'After tuning this set is included in the separate regression checks below.',
              '', 'Earlier results and regression details', '']
    checked=read(results/'final_blind_verified_live.csv')
    assert checked==read(results/'final_blind_verified_compact.csv')
    assert len(checked)==504 and all(r['passed']=='True' for r in checked)
    audit[15:15]=['After fixing the map and photo errors, the live and compact retests each passed 126/126',
                  'in each of the four scopes. These are repeated cases, not a new accuracy estimate.',
                  'Results are in results/final_blind_verified_live.csv and results/final_blind_verified_compact.csv.','']
    save('accuracy.txt','\n'.join(audit+lines))
    failures=['Final new-case failures by library scope (the map case repeats across scopes)']
    for row in final:
        if row['passed']=='False':
            failures.append(f"{row['library']} | {row['query']} | {row['expected'] or 'none'} -> {row['actual'] or 'none'}")
    failures+=['','The three-letter word map provided too little evidence under the short-term filter.',
               'With only museum policies loaded, a request to upload a graffiti photo matched the photography policy.',
               'The wider library correctly offered the graffiti policy. Both issues passed after the final corrections.',
               '', 'Original regression review',
               'A short credential transposition and an implicit late food delivery are now resolved.',
               'Two occurrences of the same ambiguous bill typo remain unmatched. A payment problem is labeled',
               'as cancellation in the source. The matcher abstains without a clear request to cancel.',
               '',(out/'failure_analysis.txt').read_text(encoding='utf8')]
    save('failure_analysis.txt','\n'.join(failures))
    save('models.txt',(out/'models.txt').read_text(encoding='utf8')+"""
3. Revised retrieval
No neural weights were refitted in this evaluation. ml/evidence.py checks the action and subject,
negated requests, competing topics and credential typos. For previously unknown titles,
ml/library_rank.py compares normalized words and keyword groups with document TF-IDF matches.
It can reject weak overlaps. The reported 99.21% measures the complete lookup pipeline for one
set of documents and cases, not neural network accuracy. Keywords affect the results.
"""+'\n'.join(digest(root/p)+'  '+p for p in ['ml/library_rank.py','ml/evidence.py','ml/library_check.py']))
    save('sources.txt',(out/'sources.txt').read_text(encoding='utf8')+"""
New libraries and tests
The 12 CSV files under testing/libraries were written for this evaluation. They are fictional
and do not represent employer, venue, government or commercial terms. They are unrelated to Bitext.
HOT LIB HR   Hotel, public library and HR (pilot.csv)
CYC EVT PET  Bicycle rental, ticketed events and pet boarding (transfer.csv)
ART NET FIT  Pottery studio, mobile carrier and fitness club (unseen.csv)
mixed.csv    All nine earlier documents
BAK CITY MUS Bakery, city services and museum (holdout4.csv and final_blind.csv)

Import BAK.csv, CITY.csv and MUS.csv together in the website Library to try the final cases.
A blank expected_id means there is no relevant policy. Do not import case CSVs as policies.
The Node document parser processed the CSVs. Python checked the analysis report, policy ID,
response and exception text. The live test used the local API. The compact test ran in process.
No public deployment was performed. Study data and reports stay in the ignored public folder.
The lock files fingerprint the local revisions. They are not external preregistration.
""")
    for f in ('library_rank.py','library_check.py','evidence.py'):
        shutil.copyfile(root/'ml'/f,out/'testing/checks'/f)
catalog=root/'ml/models.txt'
if catalog.is_file():
    save('models.txt',catalog.read_text(encoding='utf-8-sig')+'\n\nRuntime file SHA-256\n'+
         '\n'.join(digest(root/p)+'  '+p for p in [
         'app/js/intent-weights.js','ml/intent_terms.json','ml/rank_weights.json',
         'ml/router.json','ml/tessdata/eng.traineddata','ml/desk.py','ml/evidence.py',
         'ml/library_rank.py','ml/ranking.py','ml/normalization.py','ml/router.py']))
files=sorted(p for p in out.rglob('*') if p.is_file() and p.name!='sha256.txt')
save('sha256.txt','\n'.join(digest(p)+'  '+p.relative_to(out).as_posix() for p in files))
print(len(files),'archive files hashed')
