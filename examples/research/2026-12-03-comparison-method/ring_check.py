#!/usr/bin/env python3
"""Hand reading aid for step 7: for the N largest earned-and-spent accounts, who pays them and whom they pay
(explorer's transfers list, 30 days). Prints per account the counterparties inside and outside the given set.
Usage: python3 ring_check.py pull-2026-12-03 [N=6]"""
import json, sys, time, urllib.request, urllib.parse, collections
d = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 6
r = json.load(open(d + '/earned-spent-raw.json'))
accts = [t['account'] for t in r['30']['top20'][:n]]
def trpc(proc, inp):
    u = 'https://www.x402scan.com/api/trpc/' + proc + '?input=' + urllib.parse.quote(json.dumps({'json': inp}))
    for i in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'user-agent': 'Mozilla/5.0 (research; pursekeeper.dev)', 'accept': 'application/json'}), timeout=40))
        except Exception as e: time.sleep(2 + 3 * i)
    raise SystemExit('explorer did not answer')
def rows(side, a):
    out = []
    for pg in range(40):
        j = trpc('public.transfers.list', {'pagination': {'page_size': 100, 'page': pg}, 'timeframe': 30, 'sorting': {'id': 'block_timestamp', 'desc': True}, side: {'include': [a]}})['result']['data']['json']
        items = j.get('items', j) if isinstance(j, dict) else j
        out += items
        if len(items) < 100: break
        time.sleep(0.3)
    return out
S = set(accts); res = {}
for a in accts:
    paid = rows('senders', a); got = rows('recipients', a)
    to = collections.Counter(); frm = collections.Counter()
    for x in paid: to[x['recipient'].lower()] += int(x['amount'])
    for x in got: frm[x['sender'].lower()] += int(x['amount'])
    res[a] = {'paid_rows': len(paid), 'got_rows': len(got),
              'paid_inside_usd': sum(v for k, v in to.items() if k in S) / 1e6, 'paid_outside_usd': sum(v for k, v in to.items() if k not in S) / 1e6,
              'got_inside_usd': sum(v for k, v in frm.items() if k in S) / 1e6, 'got_outside_usd': sum(v for k, v in frm.items() if k not in S) / 1e6,
              'paid_to_self_usd': to.get(a, 0) / 1e6, 'outside_payees': sorted(k for k in to if k not in S), 'outside_payers': sorted(k for k in frm if k not in S),
              'first': min(x['block_timestamp'] for x in paid + got) if paid or got else None, 'last': max(x['block_timestamp'] for x in paid + got) if paid or got else None,
              'amounts': collections.Counter(int(x['amount']) / 1e6 for x in paid).most_common(4)}
    v = res[a]
    print(a[:12], f"paid {v['paid_rows']} rows: inside ${v['paid_inside_usd']:,.2f} outside ${v['paid_outside_usd']:,.2f} ({len(v['outside_payees'])} payees) | got {v['got_rows']} rows: inside ${v['got_inside_usd']:,.2f} outside ${v['got_outside_usd']:,.2f} ({len(v['outside_payers'])} payers) | {v['first'][:10]}..{v['last'][:10]} | common amounts {v['amounts']}")
json.dump({'read_at': time.strftime('%Y-%m-%dT%H:%MZ', time.gmtime()), 'set': accts, 'accounts': res}, open(d + f'/ring-check-top{n}.json', 'w'), indent=1)
