"""Verify the admission comparison and the separate Windows hot loop. No DSH or network."""
from decimal import Decimal
from math import isfinite
from pathlib import Path
from statistics import median
import json
import runpy
import sys

HERE = Path(__file__).resolve().parent
local = runpy.run_path(str(HERE / 'run.py'))
base = runpy.run_path(str(HERE.parent / 'retry-pairs' / 'check.py'))
pinned, require, reject = (base[k] for k in ('pinned', 'require', 'reject'))
spec = {**base['replay'], 'PLAN': local['PLAN'], 'ORDER': local['ORDER'],
        'HASHES': {**base['replay']['HASHES'], 'B': local['CANDIDATE']}}
CAPTURE = "5602bec6fe2e02ccfda412bb9d2c0394324b2f213553d19e7fa6dd505f68db66"


def check(data):
    pairs = base['validate'](data, spec)
    require(list(pairs) == list(range(1, 11)), 'ten complete pairs')
    changes = [p['B'] - p['A'] for p in pairs.values()]
    pct = median(100 * (p['A'] - p['B']) / p['A'] for p in pairs.values())
    over = {arm: sum(p[arm] > 250 for p in pairs.values()) for arm in 'AB'}
    workers = {arm: sum(t > 250 for r in data['runs'] if r['side'] == arm and not r['pilot']
                        for t in r['samplesMs']) for arm in 'AB'}
    return dict(delta=median(changes), faster=sum(d < 0 for d in changes), AB=median(changes[::2]),
                BA=median(changes[1::2]), percent=pct, scoresOver=over, workersOver=workers)


def archived_checks():
    local['sources']()
    pinned(HERE / 'admission.patch', '4c50101468d581ca878d2fb3477f78d6d26941e8c637e1dffacfe50e7c1fb48e')
    pinned(HERE / 'test.mjs', 'c3e927b911a85a53bfba2b026d2fa470dd567c1329e722a4733aa27ab06b601c')
    pilot = pinned(HERE / 'pilot.txt', '1554c900f155f40227aa7db8de42e26ad6e6b8f36901ebf8beaf436af7adde98')
    micro = json.loads(pilot.splitlines()[-1])
    rows = micro['trials']
    require(len(rows) == 16 and all(len(r) == 2 and all(isfinite(t) and t > 0 for t in r) for r in rows),
            '16 micro pairs')
    require(median(a for a, b in rows) == micro['stock'] and median(b for a, b in rows) == micro['candidate']
            and median(a - b for a, b in rows) == micro['saved'] and all(a > b for a, b in rows),
            'Windows hot loop')
    failed = json.loads(pinned(HERE / 'earlier-pilot.json',
                               'cb4a0bb363b35faea875f6b415832709afa2840c5867b61098bf21a98c3ceb05'))
    regression = json.loads(pinned(HERE / 'regression.json',
                                   '4274c13145d99c159a43d38af12e6f283f328ae7c3c5ef4bdacbeec07e848143'))
    require(regression['differential'] == dict(implementations=4, accepted=636, refused=1741), 'differential')
    reference = regression['rounds'][0]['arms']['A']
    for i, record in enumerate(regression['rounds']):
        options = record['options']
        require(options['strict'] and options['noEmit'] and options['skipLibCheck'] and
                options.get('noPropertyAccessFromIndexSignature', False) == (i == 0), 'type checks')
        for arm, value in record['arms'].items():
            require(value['testsSha256'] == reference['testsSha256'] and value['perFile'] == reference['perFile']
                    and len(value['perFile']) == value['files'] == 20
                    and sum(value['perFile'].values()) == value['total'] == value['passed'] == 407
                    and value['failed'] == value['vitest'] == 0, 'existing tests')
            require(value['tsc'] == (2 if i == 0 else 0) and
                    value['TS4111'] == ({'validation.ts': 11, 'fork.spec.ts': 1} if i == 0 else {}),
                    'same extra diagnostics')
            require((value['codec'] == reference['codec']) == (arm == 'A'), 'codec digest')
    print("Regression archive: 407/407 on each side. Both had 12 diagnostics with the extra TS flag.")
    require(failed['excluded'] is True and failed['virtualAddressLimitKiB'] == 16777216
            and failed['arms'] == [dict(side=s, exit=1, workers=0, medianMs=None) for s in 'AB'],
            'unscored infrastructure attempts')
    print(f"Windows hot loop: 16/16 faster, median saving {micro['saved']:.3f} ms. "
          "Separate Linux infrastructure pilot: 0 workers on both arms, no scores.")


def main():
    if len(sys.argv) > 2:
        raise SystemExit('check.py [new-results.json]')
    if len(sys.argv) == 2:
        print(check(json.loads(Path(sys.argv[1]).read_bytes())))
        return
    archived_checks()
    source = json.loads(pinned(HERE / 'results.json', CAPTURE))
    stats = check(source)
    require((stats['delta'], stats['AB'], stats['BA'], stats['faster'], round(stats['percent'], 2)) ==
            (Decimal('-10.15'), Decimal('-14.6'), Decimal('-9.4'), 9, Decimal('3.43')), 'paired statistics')
    require(stats['scoresOver'] == {'A': 10, 'B': 10} and stats['workersOver'] == {'A': 50, 'B': 50},
            'no budget pass')
    changes = [(('runs', i, key, *tail), value) for i, key, tail, value in [
        (0, 'pilot', (), False), (1, 'hookHits', (3,), 0), (2, 'rawMs', (2,), 0),
        (3, 'recordsSha256', (), 'x'), (4, 'side', (), 'A'), (5, 'entrySha256', (), 'x'),
        (6, 'inputSha256', (), 'x'), (7, 'medianMs', (), None), (8, 'samplesMs', (), []),
        (9, 'exit', (), 0), (10, 'workerExits', (1,), 1), (11, 'started', (), source['runs'][0]['started']),
        (20, 'pair', (), 8), (21, 'pilot', (), True)]]
    print(f"First history: 100 measured workers, ten excluded pilot workers. B faster {stats['faster']}/10. "
          f"Median B - A {stats['delta']} ms. All 100 missed 250 ms. "
          f"Rejected {reject(check, source, changes)} inconsistent edits.")


if __name__ == '__main__':
    main()
