"""Produce the self-contained page from the public evidence. Uses only Python 3.12+."""
from pathlib import Path
import json
import runpy
from hashlib import sha256
import argparse

HERE=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--check",action="store_true",help="Compare in memory. Never write a file.")
args=parser.parse_args()
BASE=HERE.parent
def read(file):
    return json.loads((BASE/file).read_text(encoding='utf8'))
def asset(file):
    return (HERE/file).read_text(encoding="utf8").strip()
exercise=runpy.run_path(str(BASE/'blind/exercise.py'))
ex,labels=exercise["cases"]()
model=read('blind/review-first.json')
assert sha256(ex.encode()).hexdigest()==model["promptSha256"]
review={s.split(" ",1)[0]:json.loads(s.split(" ",1)[1]) for s in ex.splitlines() if s.startswith("R") and s[1:3].isdigit()}
assert len(review)==18
plugin=read('trip-card/results.json')
assert [x['plan'] for x in plugin['runs'][1:]]==["A","B","C","D","invalid","Z"]
grid=read('kit/records/grid.json')
payload=dict(grid=grid,events=read('kit/records/rc4.json')['results'],model=model["output"],exercise=review,
    answers={k:v['label'] for k,v in labels.items()},plugin=plugin,skills=read('skills/results.json'),
    text=read('windows-text/observed.json'),bmk=read('research/community-bmk.json')['loopback']['rows'],
    runs=read('research/session-open.json')['runs'],
    firstRequest=read('research/host-timings.json')['runs'][0]['results'][0]['ms'],discussions=read('research/discussions.json'))
data=json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace("<",r"\u003c")
template=asset('page.tpl')
for name in ('base.css','more.css','main.js','grid.js','notes.js'):
    key='/*'+name.split('.')[0].upper()+'*/'
    assert template.count(key)==1
    template=template.replace(key,asset(name)+'\n')
assert template.count("/*DATA*/")==1
html=template.replace('/*DATA*/',data)
license_text=(BASE/"LICENSE").read_text(encoding="utf-8").strip()
assert "-->" not in license_text
html=html.replace("<!doctype html>", "<!doctype html>\n<!--\n"+license_text+"\n-->")
out=BASE/'index.html'
expected=(html+"\n").encode("utf-8")
if args.check:
    if out.read_bytes()!=expected:
        raise SystemExit("Page differs from input records or source. Rebuild with demo/build.py")
else:
    out.write_bytes(expected)
print("Checked" if args.check else "Built","index.html",len(expected),sha256(expected).hexdigest())
