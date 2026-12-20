"""Pack a portable, offline HTML file. No network or local server required."""
from pathlib import Path
import base64, gzip, json, re, shutil
ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / 'samples'
SOURCE = ROOT / 'src'
VENDOR = ROOT / 'vendor'

def encode(data):
    return base64.b64encode(data).decode('ascii')

def generate():
    import random
    parts = json.loads((ROOT/'build/geometry/parts.json').read_text())
    # Illustrative process plans. In real use these fields come from the shop.
    plans = {
        'LD': ('Polypropylene', 'Rim fixture', ['Face mill', 'Ball end mill', 'Drill']),
        'BT': ('HDPE', 'Contour jaws', ['Face mill', 'Form tool', 'Ball end mill']),
        'TR': ('ABS', 'Vacuum table', ['Face mill', 'End mill', 'Ball end mill']),
        'ST': ('ABS', 'Angle plate', ['End mill', 'Ball end mill', 'Drill']),
        'PL': ('Aluminum 6061', 'Soft jaws', ['Face mill', 'End mill', 'Drill']),
    }
    for p in parts:
        family,index = p['id'].split('-')
        p['material'], p['fixture'], p['tools'] = plans[family]
        if family == 'LD' and index in ('03','06'):
            p['material'] = 'PET'
        if family == 'BT' and index in ('04','06'):
            p['fixture'] = 'Soft jaws'
        if family == 'ST' and index in ('02','05'):
            p['material'] = 'Aluminum 6061'
        if family == 'PL' and index in ('01','04'):
            p['tools'] = ['Form tool','End mill','Drill']
    assert len(parts) == 35
    random.Random(17).shuffle(parts)
    # Anonymous names make a folder import reproduce the mixed input order.
    (SAMPLE/'step').mkdir(exist_ok=True)
    for i,p in enumerate(parts,1):
        raw = ROOT/'build'/'raw_step'/(p['id']+'.step')
        p['id'] = f'P-{i:03}'
        shutil.copyfile(raw,SAMPLE/'step'/(p['id']+'.step'))
    (SAMPLE/'batch.json').write_text(json.dumps(parts, indent=2)+'\n')

def build():
    html = (SOURCE/'index.html').read_text()
    def fill(match):
        name = match.group(1)
        if name == 'steps':
            parts = json.loads((SAMPLE/'demo.json').read_text())['parts']
            assert len(parts) == 35
            files = {}
            for i,p in enumerate(parts,1):
                key = f'P-{i:03}'
                assert p['id'] == key and p['source'] == key+'.step'
                content = (SAMPLE/'step'/(key+'.step')).read_bytes()
                files[key] = encode(gzip.compress(content, mtime=0))
            return json.dumps(files, separators=(',',':'))
        if name == 'wasm':
            return encode(gzip.compress((VENDOR/'occt-import-js.wasm').read_bytes(), mtime=0))
        if name == 'font':
            return encode((VENDOR/'inter.woff2').read_bytes())
        if name == 'worker':
            return '\n'.join(p.read_text() for p in (VENDOR/'occt-import-js.js',SOURCE/'cad.js',SOURCE/'step-worker.js'))
        if name == 'licenses':
            return '\n'.join(p.name+'\n'+p.read_text() for p in sorted(VENDOR.glob('license.*.txt')))
        return (ROOT/name).read_text()
    html = re.sub(r'@@([\w./-]+)@@', fill, html)
    output = 'planner.html'
    (ROOT/output).write_text(html)
    print('Built',output,'%.2f MB' % (len(html.encode()) / 1e6))

if __name__ == '__main__':
    import sys
    if '--geometry' in sys.argv:
        generate()
        import subprocess
        subprocess.run(['node',str(ROOT/'scripts/cache-step.js')],check=True)
    build()
    from build_families import build as build_family_demo
    build_family_demo()
