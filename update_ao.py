"""Update the previously verified Pages artifact without processing the book again."""
from pathlib import Path
import json,shutil
from ao.modern import modernize

root=Path('dist')
src=Path(__file__).parent/'ao'
out=root/'ao'
m=json.loads((out/'manifest.json').read_text())
assert m['source_sha256']=='f415c7960534c73e2730a88c5ce54c7ec30a084bf6371108038cd1c1d52babfa'
assert len(m['pages'])==6039
assert len(json.loads((out/'chunks.json').read_text())['chunks'])==252
html=(out/'index.html').read_text().replace('campbell-ao1','campbell-722b').replace('campbell-722"','campbell-722b"')
html=html.replace('Налаштування читання</strong>','Вигляд сторінки</strong>')
(out/'index.html').write_text(html)
(out/'style.css').write_text('\n'.join((src/p).read_text() for p in ('style.css','desk.css','glass.css')))
bundle=(out/'reader-native.js').read_text()
assert 'const bars=[document.querySelector' not in bundle
(out/'reader-native.js').write_text(modernize(bundle,src))
shutil.copyfile(src/'chunk-engine.js',out/'chunk-engine.js')
print('Applied AO 7.2.2 to verified 6039-sheet artifact',flush=True)
