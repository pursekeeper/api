#!/usr/bin/env python3
"""The sampled Base payments counted by recipient instead of by payment (added 2026-12-14 after publication,
method.md entry 33). Classifies nothing: reads the classes of the fifth run as published.
Usage: by_recipient.py PULL_DIR OUT.json
Reads PULL_DIR/classified/f3.jsonl (the 600 sampled payments with their class; private, it names paying wallets)
and PULL_DIR/sellers.jsonl (the explorer's seven-day list of recipients, read 2026-12-03). Writes one row per
recipient: no paying wallet is in the output."""
import json, sys, collections, statistics
D, OUT = sys.argv[1], sys.argv[2]
rows = [json.loads(l) for l in open(D + '/classified/f3.jsonl')]
base = [r for r in rows if r['cls'] != 7]          # class 7 = Solana, not traced
week = {}
for l in open(D + '/sellers.jsonl'):
    s = json.loads(l); week[s['recipient'].lower()] = s
RULED, LEFT = (1, 2, 3, 4), (5, 6)
NAME = {1: 'self', 2: 'funded by the seller', 3: 'funded by the builder', 4: 'paid to buy', 5: 'unresolved', 6: 'nothing found'}
by = collections.defaultdict(list)
for r in base: by[r['recipient'].lower()].append(r)
out_rows = []
for rec, v in by.items():
    c = collections.Counter(r['cls'] for r in v)
    kind = 'every sampled payment ruled out' if all(k in RULED for k in c) else 'no sampled payment ruled out' if all(k in LEFT for k in c) else 'mixed'
    w = week.get(rec, {})
    out_rows.append({'recipient': rec, 'sampled_payments': len(v), 'sampled_payers': len({r['payer'].lower() for r in v}),
                     'by_class': {NAME[k]: n for k, n in sorted(c.items())}, 'reading': kind,
                     'week_payments': w.get('tx_count'), 'week_buyers': w.get('unique_buyers')})
out_rows.sort(key=lambda x: (-x['sampled_payments'], x['recipient']))
n, R = len(base), len(by)
sizes = [x['sampled_payments'] for x in out_rows]
kinds = collections.Counter(x['reading'] for x in out_rows)
pay_by_kind = collections.Counter()
for x in out_rows: pay_by_kind[x['reading']] += x['sampled_payments']
summary = {
    'what': 'the 544 sampled Base payments of the week 26 November to 3 December 2026, counted by recipient; classes as published (fifth run); the draw was by payment, so a recipient is in this table in proportion to the payments it took and the table is not a sample of recipients',
    'sampled_base_payments': n, 'recipients': R, 'sampled_payers': len({r['payer'].lower() for r in base}),
    'recipients_by_reading': dict(kinds), 'sampled_payments_by_reading': dict(pay_by_kind),
    'largest_three_recipients_payments': sizes[:3], 'largest_three_share_pct': round(100 * sum(sizes[:3]) / n, 1),
    'largest_ten_recipients_payments': sizes[:10], 'largest_ten_share_pct': round(100 * sum(sizes[:10]) / n, 1),
    'recipients_with_one_sampled_payment': sum(1 for s in sizes if s == 1),
    'median_sampled_payments_per_recipient': statistics.median(sizes),
    'ruled_out_by_payment_pct': round(100 * sum(1 for r in base if r['cls'] in RULED) / n, 1),
    'ruled_out_by_recipient_pct': round(100 * kinds['every sampled payment ruled out'] / R, 1),
    'week_recipients_on_base_in_the_explorer_list': sum(1 for s in week.values() if 'base' in s.get('chains', [])),
    'week_payments_of_the_table_recipients': sum(x['week_payments'] or 0 for x in out_rows),
    'table_recipients_missing_from_the_week_list': sum(1 for x in out_rows if x['week_payments'] is None),
}
for k in ('every sampled payment ruled out', 'no sampled payment ruled out'):
    xs = [x for x in out_rows if x['reading'] == k]
    summary['week_payments: ' + k] = sum(x['week_payments'] or 0 for x in xs)
json.dump({'summary': summary, 'recipients': out_rows}, open(OUT, 'w'), indent=1)
for k, v in summary.items(): print(k, ':', v)
