"""What the four store files of a B2 run actually hold: entries and update counts per routine, knowledge sizes, case
outcomes by failure stage, corrector observation counts. python3 -I store_stats.py from the Friday repo root."""
import json, collections, os
for d in ('outputs/pilot/agent_scene2_B2', 'outputs/pilot/agent_scene1_B2', 'outputs/pilot/agent11_scene2_B2', 'outputs/pilot/agent11_scene1_B2'):
    st = os.path.join(d, 'store'); print('=====', d)
    cap = json.load(open(st + '/capability.json')); ents = cap['entries']
    tot, keys20 = collections.Counter(), collections.Counter()
    for e in ents:
        r = e['key'].split('|')[0]; upd = e['n'] - cap['n0']; tot[r] += upd
        if upd >= 20: keys20[r] += 1
    print(' entries', len(ents), 'updates per routine', dict(tot), 'entries with >=20 updates', dict(keys20))
    k = json.load(open(st + '/' + [f for f in os.listdir(st) if f.startswith('knowledge')][0]))
    print(' knowledge: bindings', len(k['bindings']), 'facts', len(k['facts']), 'extents', {b: len(v) for b, v in k['extents'].items()}, 'clarified', k.get('clarified'))
    rows = [json.loads(l) for l in open(st + '/cases.jsonl')]
    fs = collections.Counter()
    for r in rows:
        v = r.get('verdict')
        if v:
            for e in v['evidence']:
                if e['kind'] == 'physical': fs[(r['outcome'], e['payload'].get('failure_stage'), e['payload'].get('closed_on_nothing'))] += 1
        else: fs[(r['outcome'], 'no-verdict', None)] += 1
    print(' cases', len(rows), collections.Counter(r['outcome'] for r in rows)); [print('   ', k_, v_) for k_, v_ in fs.most_common()]
    c = json.load(open(st + '/corrector.json')); print(' corrector bins', {b: len(v) for b, v in c['state']['obs'].items()}, 'frozen', c['state']['frozen'])
    print(' meta', json.load(open(st + '/meta.json')))
