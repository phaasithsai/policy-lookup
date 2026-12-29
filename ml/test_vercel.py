import io, os, sys, json, zipfile
from pathlib import Path
from unittest.mock import patch
from unittest import TestCase

class DeploymentRoutes(TestCase):
    def test_flat_requirements(self):
        root = Path(__file__).resolve().parents[1]
        packages = (root / 'requirements.txt').read_text(encoding='ascii').splitlines()
        local = (root / 'ml/requirements.txt').read_text().splitlines()
        self.assertEqual(packages, [line for line in local if not line.startswith(('scikit-learn','waitress'))])
        self.assertTrue(packages)
        for package in packages:
            self.assertRegex(package, r'^[a-zA-Z0-9][a-zA-Z0-9_.-]*==[0-9][a-zA-Z0-9_.-]*$')

    def test_runtime_does_not_load_training_libraries(self):
        import subprocess
        root = Path(__file__).resolve().parents[1]
        subprocess.run([sys.executable, '-B', '-c',
            "import sys, api.policy; assert not {'numpy','scipy','sklearn'} & set(sys.modules)"],
            cwd=root, check=True)

    def test_vercel(self):
        root=Path(__file__).resolve().parents[1]
        sys.path.insert(0,str(root))
        host='https://policy-preview.example.org'
        with patch.dict(os.environ,{'VERCEL_URL':host[8:],'PUBLIC_ORIGIN':''}):
            from api.policy import app
        client=app.test_client()
        routes=json.loads((root/'vercel.json').read_text())['rewrites']
        policies=[dict(policyId='IT-301',name='VPN connection failure',resolution='Check VPN')]
        for route in routes:
            for path in [route['source'],route['destination']]:
                source=route['source']
                if source=='/healthz':
                    assert client.get(path,base_url=host).json['status']=='ready'
                elif source=='/extension.zip':
                    resp=client.get(path,base_url=host)
                    assert host.encode() in zipfile.ZipFile(io.BytesIO(resp.data)).read('worker.js')
                elif source=='/api/case':
                    resp=client.post(path,base_url=host,data=b'VPN error',content_type='application/octet-stream',headers={'X-Case-Type':'txt','Origin':host})
                    assert resp.json['text']=='VPN error'
                else:
                    payload=dict(text='IT-301',policies=policies)
                    resp=client.post(path,base_url=host,json=payload,headers={'Origin':host})
                    assert resp.status_code==200
                    if source=='/api/report':
                        assert resp.json['total']==1
                    else:
                        assert resp.json['results'][0]['resolution']=='Check VPN'
                    assert client.post(path,base_url=host,json=payload,headers={'Origin':'https://wrong.example.org'}).status_code==403
                    assert client.post(path,base_url='https://wrong.example.org',json=payload).status_code==403
