"""Compare the complete local responses with Vercel's WSGI routes using separate Python environments."""
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[1]


def endpoints():
    if '--serverless' in sys.argv:
        sys.path.insert(0, str(Path.cwd()))
        os.environ.update(VERCEL_URL='lookup-preview.example.org', PUBLIC_ORIGIN='')
        from api.policy import app
        c = app.test_client()
        def call(path, payload):
            r = c.post('/api/policy?endpoint='+path, json=payload, base_url='https://lookup-preview.example.org')
            assert r.status_code == 200, r.data[:100]
            return r.get_json()
        return call
    sys.path.insert(0, str(root/'ml'))
    os.environ['POLICY_COMPACT']='0'
    from desk import lookup, report
    def call(path,payload):
        return (lookup(payload['text'],payload['policies']) if path=='lookup'
                else report(payload['policies']))
    return call


def cases():
    for files,suite in [('orders accounts it','regression'),('BAK CITY MUS','final_blind')]:
        rows=[]
        origin=root/('web/public/training' if suite=='regression' else 'public/testing/libraries')
        for name in files.split():
            with (origin/(name+'.csv')).open(encoding='utf-8-sig') as f:
                for p in csv.DictReader(f):
                    rows.append(dict(policyId=p['Policy ID'],name=p['Policy Name'],conditions=p['Conditions'],
                                     exceptions=p['Exceptions'],resolution=p['Resolution'],
                                     keywords=p['Keywords'].split(';'),category=p['Category']))
        yield 'report',dict(policies=rows)
        file=root/'public'/('results/parity_local.csv' if suite=='regression' else 'testing/final_blind.csv')
        with file.open(encoding='utf-8-sig') as f:
            for row in csv.DictReader(f):
                selected=rows
                if row.get('status')=='duplicate':
                    selected=rows+[dict(rows[0],resolution='Conflict')]
                yield 'lookup',dict(text=row['query'],policies=selected)


def check():
    other='--serverless' in sys.argv
    call=endpoints()
    count=0
    with open(sys.argv[-1],'r' if other else 'w',encoding='utf8') as stream:
        for path,payload in cases():
            result=call(path,payload)
            if other:
                expected=json.loads(next(stream))
                if result!=expected:
                    raise AssertionError(f'Unexpected difference on {path} at row {count+1}')
            else:
                stream.write(json.dumps(result,ensure_ascii=False)+'\n')
            count+=1
        if other:
            assert not stream.read()
            assert not {'scipy','sklearn','numpy'} & sys.modules.keys()
    print('Compared' if other else 'Recorded',count,'complete JSON responses',flush=True)


if __name__=='__main__':
    if '--serverless' in sys.argv or '--reference' in sys.argv:
        check()
    else:
        with TemporaryDirectory() as temp:
            data=str(Path(temp)/'reference.jsonl')
            subprocess.run([sys.executable,'-B',__file__,'--reference',data],check=True)
            subprocess.run([os.getenv('COMPACT_PYTHON',sys.executable),'-B',__file__,'--serverless',data],
                           cwd=os.getenv('COMPACT_ROOT',root),check=True)
