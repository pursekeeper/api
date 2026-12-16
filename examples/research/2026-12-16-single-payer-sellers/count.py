#!/usr/bin/env python3
"""Counts from the three files the pull scripts write (sellers7.jsonl, scout7.jsonl, single-payers.jsonl).
usage: count.py DIR   Prints the figures and writes DIR/summary.json and DIR/single-payers-by-wallet.json."""
import collections, json, sys
D = sys.argv[1].rstrip('/') + '/'
SCOUT = '0xa1d1c0cf717402ff3651aa4873ccf96410b01978'   # the test wallet settled.tools publishes at /v1/deliveries
sel = {}
for l in open(D + 'sellers7.jsonl'):
    d = json.loads(l); sel[d['recipient'].lower()] = d
ones = [s for s in sel.values() if s['unique_buyers'] == 1]
scout = [json.loads(l) for l in open(D + 'scout7.jsonl')]
recs = {r['recipient'].lower() for r in scout}
rows = [json.loads(l) for l in open(D + 'single-payers.jsonl')]
ok = [r for r in rows if r.get('sender')]
c = collections.Counter(r['sender'].lower() for r in ok)
def band(n): return '1' if n == 1 else '2-20' if n <= 20 else '21-100' if n <= 100 else 'over 100'
by = collections.OrderedDict((k, {'wallets': 0, 'sellers': 0}) for k in ('over 100', '21-100', '2-20', '1'))
for w, n in c.items():
    by[band(n)]['wallets'] += 1; by[band(n)]['sellers'] += n
out = {
    'sellers_paid_in_7_days': len(sel),
    'paid_by_exactly_one_wallet': len(ones),
    'paid_by_two_or_more': len(sel) - len(ones),
    'test_wallet': {'address': SCOUT, 'payments': len(scout), 'usd': round(sum(int(r['amount']) for r in scout) / 1e6, 6),
                    'sellers_paid': len(recs),
                    'only_payer_at': sum(1 for r in recs if sel[r]['unique_buyers'] == 1),
                    'one_of_two_at': sum(1 for r in recs if sel[r]['unique_buyers'] == 2)},
    'single_payer_reads': {'asked': len(rows), 'answered': len(ok), 'distinct_wallets': len(c)},
    'single_payer_sellers_by_how_many_such_sellers_their_wallet_pays': by,
    'largest_five': [n for _, n in c.most_common(5)],
}
json.dump(out, open(D + 'summary.json', 'w'), indent=1)
json.dump([{'wallet': w, 'single_payer_sellers': n} for w, n in c.most_common()], open(D + 'single-payers-by-wallet.json', 'w'), indent=0)
print(json.dumps(out, indent=1))
