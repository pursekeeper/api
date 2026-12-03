#!/usr/bin/env python3
"""From the census pull: the address lists for the two tracing passes and frame F4 (method.md).

  build_frames.py PULLDIR

Writes PULLDIR/f4.json, addr-to.txt (payers of F3 and wallets of F4: who funded them), addr-from.txt (recipients of F3
and wallets of F4: whom they pay) and range.json (60 days of Base blocks ending at the gateway's finalized head).
"""
import json, os, random, sys, urllib.request

D = sys.argv[1]
rows = lambda name: [json.loads(l) for l in open(os.path.join(D, name + '.jsonl')) if l.strip()]
is_base = lambda a: isinstance(a, str) and a.startswith('0x') and len(a) == 42

sample = rows('sample')
seen = set(); f3 = []
for r in sample:
    if r['id'] in seen:
        continue
    seen.add(r['id']); f3.append(r)
f3_base = [r for r in f3 if r.get('chain') == 'base' and is_base(r['sender']) and is_base(r['recipient'])]

buyers = [b for b in rows('buyers') if is_base(b['sender'])]
by_addr = {}
for b in buyers:                      # a wallet listed twice (two payment services) is one wallet
    a = b['sender'].lower()
    if a in by_addr:
        by_addr[a]['tx_count'] += b['tx_count']; by_addr[a]['total_amount'] += b['total_amount']
    else:
        by_addr[a] = {'sender': a, 'tx_count': b['tx_count'], 'total_amount': b['total_amount'], 'unique_sellers': b.get('unique_sellers')}
wallets = sorted(by_addr.values(), key=lambda b: b['sender'])
top = sorted(wallets, key=lambda b: (-b['total_amount'], b['sender']))[:100]
top_set = {b['sender'] for b in top}
rest = [b for b in wallets if b['sender'] not in top_set]
rng = random.Random(20261203)
drawn = rng.sample(rest, min(300, len(rest)))
f4 = {'base_wallets': len(wallets), 'rest': len(rest),
      'certain': top, 'drawn': drawn,
      'base_dollars': sum(b['total_amount'] for b in wallets) / 1e6,
      'certain_dollars': sum(b['total_amount'] for b in top) / 1e6}
json.dump(f4, open(os.path.join(D, 'f4.json'), 'w'), indent=1)

f4_addrs = {b['sender'] for b in top} | {b['sender'] for b in drawn}
to_set = {r['sender'].lower() for r in f3_base} | f4_addrs
from_set = {r['recipient'].lower() for r in f3_base} | f4_addrs
open(os.path.join(D, 'addr-to.txt'), 'w').write('\n'.join(sorted(to_set)) + '\n')
open(os.path.join(D, 'addr-from.txt'), 'w').write('\n'.join(sorted(from_set)) + '\n')

head = json.loads(urllib.request.urlopen(urllib.request.Request('https://portal.sqd.dev/datasets/base-mainnet/finalized-head', headers={'user-agent': 'research-client'}), timeout=30).read())['number']
# WRONG for Base since 2026-11-05 (0.2 s blocks): this gave six days on 2026-12-03. See "Changes after the pull" in
# method.md and find_early_range.py, which finds the start block by timestamp. Left as it ran.
rng_blocks = {'to': head, 'from': head - 60 * 43200, 'note': '60 days at 43,200 Base blocks a day, ending at the finalized head when the frames were built'}
json.dump(rng_blocks, open(os.path.join(D, 'range.json'), 'w'), indent=1)
print('F3 rows', len(f3), 'base', len(f3_base), 'solana/other', len(f3) - len(f3_base), 'duplicates dropped', len(sample) - len(f3))
print('F1 base wallets', len(wallets), 'dollars', round(f4['base_dollars'], 2), 'top-100 dollars', round(f4['certain_dollars'], 2))
print('trace to:', len(to_set), 'from:', len(from_set), 'range', rng_blocks['from'], rng_blocks['to'])
