"""Package the self-contained two-round sequencing demo from the cached STEP meshes."""
import base64
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def build(sample=ROOT / 'samples/eighty', output=ROOT / 'demo.html'):
    parts = json.loads((sample / 'demo.json').read_text())['parts']
    meshes = json.loads((sample / 'meshes.json').read_text())
    ids = {p['id'] for p in parts}
    if not parts or len(ids) != len(parts) or set(meshes) != ids:
        raise ValueError('Each STEP model needs one unique ID and one cached mesh')
    if sample == ROOT / 'samples/eighty' and len(parts) != 80:
        raise ValueError('Expected exactly 80 STEP models')
    for part in parts:
        if not (sample / 'step' / part['source']).is_file():
            raise FileNotFoundError(part['source'])

    def inline(match):
        name = match[1]
        if name == 'font':
            return base64.b64encode((ROOT / 'vendor/inter.woff2').read_bytes()).decode('ascii')
        if name in ('demo.json', 'meshes.json'):
            return (sample / name).read_text().replace('<', r'\u003c')
        return (ROOT / name).read_text()

    page = re.sub(r'@@([\w./-]+)@@', inline, (ROOT / 'src/families.html').read_text())
    output.write_text(page)
    print(f'Built {output.name} with {len(parts)} models ({output.stat().st_size / 1e6:.2f} MB)')


if __name__ == '__main__':
    build()
