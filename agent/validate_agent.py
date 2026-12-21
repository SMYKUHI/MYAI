import hashlib,json,zipfile
from pathlib import Path
a=Path(__file__).resolve().parent
m=json.loads((a/'package_manifest.json').read_text())
assert m['version']=='2.0.0' and len(m['skills'])==5
assert len((a/'instructions.md').read_text())<=8000
for s in m['skills']:
    p=a/s['zip']
    assert hashlib.sha256(p.read_bytes()).hexdigest()==s['sha256']
    with zipfile.ZipFile(p) as z:
        assert z.testzip() is None and sorted(z.namelist())==s['files']
        assert len(z.read('SKILL.md').decode())<20000
print('5 skill packages OK')
