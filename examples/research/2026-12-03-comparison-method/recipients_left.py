#!/usr/bin/env python3
"""The recipients with the most class-6 dollars in the two samples together, as the list for the hand reading.

  recipients_left.py PULL_DIR [N]

Dollars per recipient = the amounts of the sampled payments themselves that are in class 6: F3 rows, plus the first
payment of each F4 pair (the payment the test was applied to). A payment that is in both samples is counted once (by
transaction hash). Beside each: how many sampled payers, the explorer's own week figures for the recipient
(sellers.jsonl) and whether the payment service's discovery list names its address (first resource URL)."""
import collections, json, sys
P = sys.argv[1].rstrip('/') + '/'; N = int(sys.argv[2]) if len(sys.argv) > 2 else 20
seen = set(); d = collections.defaultdict(lambda: {'usd': 0, 'payments': 0, 'payers': set(), 'f3': 0, 'f4': 0})
for l in open(P + 'classified/f3.jsonl'):
    r = json.loads(l)
    if str(r['cls']) != '6': continue
    seen.add(r['tx']); x = d[r['recipient'].lower()]
    x['usd'] += int(r['amount']); x['payments'] += 1; x['payers'].add(r['payer'].lower()); x['f3'] += 1
for l in open(P + 'classified/f4.jsonl'):
    w = json.loads(l)
    for p in w['pairs']:
        if str(p['cls']) != '6': continue
        x = d[p['recipient'].lower()]; x['payers'].add(w['wallet'].lower())
        if p['tx'] in seen: continue
        seen.add(p['tx']); x['usd'] += int(p['amount']); x['payments'] += 1; x['f4'] += 1
week = {}
for l in open(P + 'sellers.jsonl'):
    s = json.loads(l); week[s['recipient'].lower()] = s
listed = {}
for l in open(P + 'discovery/resources.jsonl'):
    r = json.loads(l)
    url = r.get('resource') or r.get('url') or ''
    for pt in r.get('payTo') or []:
        pt = str(pt).lower()
        if pt and pt not in listed: listed[pt] = url
rows = sorted(d.items(), key=lambda kv: -kv[1]['usd'])
tot = sum(v['usd'] for v in d.values())
print(f"class-6 sampled payments: {sum(v['payments'] for v in d.values())} to {len(d)} recipients, ${tot/1e6:,.2f}")
out = []
for rc, v in rows[:N]:
    s = week.get(rc, {})
    o = {'recipient': rc, 'class6_usd': v['usd'] / 1e6, 'sampled_payments': v['payments'], 'sampled_payers': len(v['payers']), 'from_f3': v['f3'], 'from_f4': v['f4'],
         'week_payments': s.get('tx_count'), 'week_usd': (s.get('total_amount') or 0) / 1e6, 'week_buyers': s.get('unique_buyers'), 'service': s.get('facilitator_ids'), 'listed_as': listed.get(rc)}
    out.append(o)
    print(f"{rc} ${o['class6_usd']:>10,.3f} in {v['payments']:3d} sampled payments from {len(v['payers']):3d} payers | week: {o['week_payments']} payments ${o['week_usd']:,.2f} from {o['week_buyers']} wallets {o['service']} | {o['listed_as'] or 'not in the discovery list'}")
json.dump(out, open(P + 'classified/recipients-left.json', 'w'), indent=1)
# the same recipients ranked by how many sampled payers with nothing found paid them
many = [kv for kv in d.items() if len(kv[1]['payers']) >= 3]
print(f"\nrecipients with three or more sampled payers: {len(many)} of {len(d)}")
out2 = []
for rc, v in sorted(many, key=lambda kv: (-len(kv[1]['payers']), kv[0])):
    s = week.get(rc, {})
    out2.append({'recipient': rc, 'sampled_payers': len(v['payers']), 'week_payments': s.get('tx_count'), 'week_usd': (s.get('total_amount') or 0) / 1e6,
                 'week_buyers': s.get('unique_buyers'), 'service': s.get('facilitator_ids'), 'listed_as': listed.get(rc)})
    print(f"{rc} {len(v['payers']):3d} sampled payers | week: {s.get('tx_count')} payments ${(s.get('total_amount') or 0)/1e6:,.2f} from {s.get('unique_buyers')} wallets {s.get('facilitator_ids')} | {listed.get(rc) or 'not in the discovery list'}")
json.dump(out2, open(P + 'classified/recipients-left-by-payers.json', 'w'), indent=1)
