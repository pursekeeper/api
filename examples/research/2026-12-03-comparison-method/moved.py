#!/usr/bin/env python3
"""Lists every sampled payment and sampled wallet whose class differs between the first run (hand tables empty,
PULL_DIR/classified-as-run) and the run with builders.json / rewards.json (PULL_DIR/classified).
  moved.py PULL_DIR  -> PULL_DIR/moved-by-hand.json ; prints counts only
"""
import collections, json, os, sys
D = sys.argv[1]
def rd(p):
    return [json.loads(l) for l in open(p)]
a3 = {v['id']: v for v in rd(os.path.join(D, 'classified-as-run', 'f3.jsonl'))}
b3 = {v['id']: v for v in rd(os.path.join(D, 'classified', 'f3.jsonl'))}
a4 = {v['wallet']: v for v in rd(os.path.join(D, 'classified-as-run', 'f4.jsonl'))}
b4 = {v['wallet']: v for v in rd(os.path.join(D, 'classified', 'f4.jsonl'))}
out = {'payments': [], 'wallets': [], 'pairs': []}
for i, b in b3.items():
    a = a3[i]
    if a['cls'] != b['cls']:
        out['payments'].append({'id': i, 'recipient': b.get('recipient'), 'payer': b.get('payer'), 'tx': b.get('tx'), 'was': a['cls'], 'now': b['cls'], 'reason': b['reason'], 'evidence': b['evidence']})
for w, b in b4.items():
    a = a4[w]
    if a['verdict'] != b['verdict']:
        out['wallets'].append({'wallet': w, 'was': a['verdict'], 'now': b['verdict']})
    for pa, pb in zip(a['pairs'], b['pairs']):
        if pa['cls'] != pb['cls']:
            out['pairs'].append({'wallet': w, 'recipient': pb['recipient'], 'tx': pb['tx'], 'was': pa['cls'], 'now': pb['cls'], 'reason': pb['reason']})
json.dump(out, open(os.path.join(D, 'moved-by-hand.json'), 'w'), indent=1)
print('payments moved', len(out['payments']), dict(collections.Counter((m['was'], m['now'], m['recipient'][:10]) for m in out['payments'])))
print('wallet verdicts moved', len(out['wallets']), dict(collections.Counter((m['was'], m['now']) for m in out['wallets'])))
print('pairs moved', len(out['pairs']), dict(collections.Counter((m['was'], m['now'], m['recipient'][:10]) for m in out['pairs'])))
