import csv
import io
import os
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from service import create_app, WEB
from desk import lookup, report

ORIGIN = 'https://lookup.example.org'


class PublicSite(unittest.TestCase):
    def setUp(self):
        with patch.dict(os.environ, {'PUBLIC_ORIGIN': ORIGIN}):
            self.client = create_app(lookup, report).test_client()
        self.rows = []
        for filename in (WEB / 'training').glob('*.csv'):
            with filename.open(encoding='utf-8-sig') as f:
                for r in csv.DictReader(f):
                    self.rows.append(dict(policyId=r['Policy ID'], name=r['Policy Name'],
                                          keywords=r['Keywords'].split(';'), category=r['Category'],
                                          conditions=r['Conditions'], exceptions=r['Exceptions'], resolution=r['Resolution']))
        self.assertEqual(len(self.rows), 18)

    def test_public(self):
        for path in ['/', '/healthz', '/parser.js', '/extension.zip']:
            with self.client.get(path, base_url=ORIGIN) as result:
                self.assertEqual(result.status_code, 200)
                self.assertNotIn('Set-Cookie', result.headers)
                if path == '/extension.zip':
                    archive = ZipFile(io.BytesIO(result.data))
                    self.assertIn(ORIGIN.encode(), archive.read('worker.js'))
        self.assertEqual(self.client.get('/', base_url='https://other.example.org').status_code, 403)
        self.assertEqual(self.client.get('/storage.js', base_url=ORIGIN).status_code, 404)
        self.assertEqual(self.client.post('/api/case', base_url=ORIGIN, headers={'Origin':'https://other.example.org'}).status_code,403)

    def test_compressed_requests(self):
        import gzip,json
        headers={'X-Policy-Compression':'gzip','X-Case-Type':'txt'}
        def post(data):
            return self.client.post('/api/case',base_url=ORIGIN,data=data,headers=headers,
                                    content_type='application/octet-stream')
        self.assertEqual(post(gzip.compress(b'case example')).json['text'],'case example')
        self.assertEqual(post(b'bad gzip').status_code,400)
        self.assertEqual(post(gzip.compress(b'a'*11000000)).status_code,413)
        payload=json.dumps(dict(text='i did not get my item',policies=self.rows)).encode()
        res=self.client.post('/api/lookup',base_url=ORIGIN,data=gzip.compress(payload),
                             headers=headers,content_type='application/json')
        self.assertEqual(res.json['results'][0]['id'],'ORD-102')

    def test_api(self):
        res=self.client.post('/api/case',base_url=ORIGIN,content_type='application/octet-stream',
                             data=b'I lost my passcode',headers={'X-Case-Type':'txt','Origin':ORIGIN})
        self.assertEqual(res.json['text'],'I lost my passcode')
        self.assertEqual(res.headers['Cache-Control'],'no-store')
        self.assertNotIn('Set-Cookie',res.headers)
        self.assertEqual(self.client.post('/api/lookup',base_url=ORIGIN,json={}).status_code,400)
        self.assertEqual(self.client.post('/api/report',base_url=ORIGIN,json={'policies':self.rows}).json['total'],18)
        self.assertEqual(self.client.post('/api/case',base_url=ORIGIN,content_type='application/octet-stream',data=b'a'*10500000).status_code,413)

    def test_paraphrases(self):
        examples = [
            ("I can’t remember my login details","ACC-201"),
            ("I lost my passcode","ACC-201"),
            ("I've been locked out","ACC-202"),
            ("My OTP hasn't arrived","ACC-203"),
            ("Someone else signed in","ACC-204"),
            ("Erase my profile","ACC-205"),
            ("My food is overdue","ORD-101"),
            ("They left out my drink","ORD-102"),
            ("It came in pieces","ORD-103"),
            ("Call off my purchase","ORD-104"),
            ("They billed me twice","ORD-105"),
            ("Still waiting for my refund","ORD-106"),
            ("My parcel never arrived","ORD-107"),
            ("Please send me a receipt","ORD-108"),
            ("My remote tunnel is down","IT-301"),
            ("The printer is unresponsive","IT-302"),
            ("My emails are bouncing","IT-303"),
            ("I need to install an app","IT-304"),
            ("Can you retrieve my document?","IT-305")
        ]
        for q,expected in examples:
            with self.subTest(q=q):
                res=self.client.post('/api/lookup',base_url=ORIGIN,json={'text':q,'policies':self.rows})
                self.assertEqual(res.json['status'],'review')
                self.assertEqual(res.json['results'][0]['id'],expected)


if __name__=='__main__':
    unittest.main()
