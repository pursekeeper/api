#!/usr/bin/env python3
"""Lists every sampled payment and sampled wallet whose class differs between two runs of classify.py.
  moved.py PULL_DIR                      first run (hand tables empty, PULL_DIR/classified-as-run) against PULL_DIR/classified
                                         -> PULL_DIR/moved-by-hand.json
  moved.py PULL_DIR BEFORE AFTER OUT     any two run directories under PULL_DIR -> PULL_DIR/OUT
Prints counts only.
"""
import collections, json, os, sys
D = sys.argv[1]
BEFORE, AFTER, OUT = (sys.argv[2:5] if len(sys.argv) >= 5 else ('classified-as-run', 'classified', 'moved-by-hand.json'))
def rd(p):
    return [json.loads(l) for l in open(p)]
a3 = {v['id']: v for v in rd(os.path.join(D, BEFORE, 'f3.jsonl'))}
b3 = {v['id']: v for v in rd(os.path.join(D, AFTER, 'f3.jsonl'))}
a4 = {v['wallet']: v for v in rd(os.path.join(D, BEFORE, 'f4.jsonl'))}
b4 = {v['wallet']: v for v in rd(os.path.join(D, AFTER, 'f4.jsonl'))}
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
json.dump(out, open(os.path.join(D, OUT), 'w'), indent=1)
print('payments moved', len(out['payments']), dict(collections.Counter((m['was'], m['now'], m['recipient'][:10]) for m in out['payments'])))
print('wallet verdicts moved', len(out['wallets']), dict(collections.Counter((m['was'], m['now']) for m in out['wallets'])))
print('pairs moved', len(out['pairs']), dict(collections.Counter((m['was'], m['now'], m['recipient'][:10]) for m in out['pairs'])))
