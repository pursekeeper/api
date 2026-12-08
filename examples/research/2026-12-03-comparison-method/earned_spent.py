#!/usr/bin/env python3
"""Step 7 of method.md ("Earned and spent"), the mechanical part: from the explorer's own buyer and seller lists,
for every account that is both a paid wallet and a paying wallet in the same window, min(received, spent); the sum of
those over the sum of all receipts. No tracing. Self-payment is NOT removed here (the lists hold totals per account,
not pairs): the 20 largest overlap accounts are written out for the hand reading that removes it.
Usage: python3 earned_spent.py pull-2026-12-03"""
import json, sys, os
d = sys.argv[1]
def norm(a): return a.lower() if a.startswith('0x') else a
def load(name, key):
    out = {}
    for line in open(os.path.join(d, name)):
        r = json.loads(line); a = norm(r[key])
        o = out.setdefault(a, {'amount': 0, 'tx': 0, 'others': 0, 'chains': set(), 'fac': set()})
        o['amount'] += int(r['total_amount']); o['tx'] += int(r['tx_count'])
        o['others'] += int(r.get('unique_sellers', r.get('unique_buyers', 0)) or 0)
        o['chains'] |= set(r.get('chains') or []); o['fac'] |= set(r.get('facilitator_ids') or [])
    return out
res = {}
for label, bf, sf in (('7', 'buyers.jsonl', 'sellers.jsonl'), ('30', 'buyers30.jsonl', 'sellers30.jsonl')):
    B = load(bf, 'sender'); S = load(sf, 'recipient')
    both = sorted(set(B) & set(S), key=lambda a: -min(B[a]['amount'], S[a]['amount']))
    received = sum(v['amount'] for v in S.values()); spent = sum(v['amount'] for v in B.values())
    overlap = sum(min(B[a]['amount'], S[a]['amount']) for a in both)
    top20 = sum(min(B[a]['amount'], S[a]['amount']) for a in both[:20])
    res[label] = {'paying_wallets': len(B), 'paid_wallets': len(S), 'both': len(both), 'received_usd': received / 1e6, 'spent_usd': spent / 1e6,
                  'min_received_spent_usd': overlap / 1e6, 'share_of_receipts': overlap / received, 'top20_usd': top20 / 1e6,
                  'top20': [{'account': a, 'received_usd': S[a]['amount'] / 1e6, 'spent_usd': B[a]['amount'] / 1e6, 'rx_tx': S[a]['tx'], 'tx_tx': B[a]['tx'],
                             'buyers': S[a]['others'], 'sellers': B[a]['others'], 'chains': sorted(S[a]['chains'] | B[a]['chains']), 'facilitators': sorted(S[a]['fac'] | B[a]['fac'])} for a in both[:20]]}
    r = res[label]
    print(f"{label:>2} days: paying {r['paying_wallets']}, paid {r['paid_wallets']}, both {r['both']}; received ${r['received_usd']:,.2f}, spent ${r['spent_usd']:,.2f}; "
          f"sum of min(received, spent) ${r['min_received_spent_usd']:,.2f} = {100 * r['share_of_receipts']:.2f}% of receipts; top 20 accounts hold ${r['top20_usd']:,.2f} of it")
json.dump(res, open(os.path.join(d, 'earned-spent-raw.json'), 'w'), indent=1)
