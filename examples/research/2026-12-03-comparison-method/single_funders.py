#!/usr/bin/env python3
"""What the plain accounts that fund sampled wallets with nothing found sent, and to whom (method.md entry 21 (f)).

  single_funders.py PULL_DIR OUT.json

Reads PULL_DIR/hand/single-funders/from-single-funders.jsonl (SQD gateway, the early blocks) and
from-single-funders-rpc.jsonl (public Base RPC, blocks 54,000,000 on), the funders table funders-info.json, and the
explorer's paying-wallet lists buyers.jsonl (seven days) and buyers30.jsonl (thirty days). Per funder: transfers sent,
distinct receivers, how many receivers are paying wallets of the week and of the thirty days. A funder with five or
more week payers among its receivers is printed as a group (the same line as entries 14, 16 and 21). Classifies nothing.
"""
import collections, json, os, sys
PULL, OUT = sys.argv[1], sys.argv[2]
D = os.path.join(PULL, 'hand', 'single-funders')
info = json.load(open(os.path.join(D, 'funders-info.json')))['funders']
addrs = sorted({l.strip().lower() for l in open(os.path.join(D, 'addr.txt')) if l.strip().startswith('0x')})
def payers(name):
    s = {}
    for l in open(os.path.join(PULL, name)):
        r = json.loads(l)
        if 'base' in r.get('chains', []):
            s[r['sender'].lower()] = r
    return s
week, month = payers('buyers.jsonl'), payers('buyers30.jsonl')
rows = []; seen = set(); cover = {}
for name in ('from-single-funders.jsonl', 'from-single-funders-rpc.jsonl'):
    p = os.path.join(D, name)
    if not os.path.exists(p):
        continue
    n = 0; lo = hi = None
    for l in open(p):
        r = json.loads(l)
        k = (r['tx'], r['from'], r['to'], r['v'], r['b'])
        n += 1
        lo = r['b'] if lo is None else min(lo, r['b']); hi = r['b'] if hi is None else max(hi, r['b'])
        if name.endswith('-rpc.jsonl') and r['b'] < 54000000:
            continue
        if not name.endswith('-rpc.jsonl') and r['b'] >= 54000000:
            continue        # the two sources do not overlap: the gateway file is used only below block 54,000,000
        rows.append(r)
    cover[name] = {'rows': n, 'first_block': lo, 'last_block': hi}
st = os.path.join(D, 'from-single-funders.jsonl.state')
early_next = json.load(open(st))['next'] if os.path.exists(st) else None
per = {}
for a in addrs:
    mine = [r for r in rows if r['from'] == a]
    recv = collections.Counter(r['to'] for r in mine)
    wk = sorted(x for x in recv if x in week); mo = sorted(x for x in recv if x in month)
    per[a] = {'nonce': info.get(a, {}).get('nonce'), 'code': info.get(a, {}).get('code'), 'sampled_wallets_funded': info.get(a, {}).get('left_wallets'),
              'transfers': len(mine), 'usd': round(sum(r['v'] for r in mine) / 1e6, 6), 'receivers': len(recv),
              'receivers_week_payers': len(wk), 'receivers_30d_payers': len(mo),
              'week_payments_of_those': sum(week[x]['tx_count'] for x in wk), 'week_usd_of_those': round(sum(week[x]['total_amount'] for x in wk) / 1e6, 2),
              'first_block': min((r['b'] for r in mine), default=None), 'last_block': max((r['b'] for r in mine), default=None),
              'largest_receiver_share': round(max(recv.values()) / len(mine), 3) if mine else None,
              'week_payers': wk}
groups = {a: v for a, v in per.items() if v['receivers_week_payers'] >= 5}
out = {'coverage': cover, 'early_file_read_up_to_block': early_next, 'early_range_complete': bool(early_next and early_next > 53999999),
       'funders': len(addrs), 'funders_with_any_transfer': sum(1 for v in per.values() if v['transfers']),
       'groups_five_or_more_week_payers': sorted(groups), 'per_funder': per}
json.dump(out, open(OUT, 'w'), indent=1)
print('coverage', json.dumps(cover)); print('early file read up to block', early_next, 'complete' if out['early_range_complete'] else 'NOT COMPLETE')
print(f"{'funder':12s} nonce funds  transfers       usd  receivers  week  30d  wk-payments  wk-usd  top-share")
for a, v in sorted(per.items(), key=lambda x: (-x[1]['receivers_week_payers'], -x[1]['transfers'])):
    print(f"{a[:10]}.. {str(v['nonce']):>5s} {str(v['sampled_wallets_funded']):>5s} {v['transfers']:10d} {v['usd']:9.2f} {v['receivers']:10d} {v['receivers_week_payers']:5d} {v['receivers_30d_payers']:4d} {v['week_payments_of_those']:12d} {v['week_usd_of_those']:7.2f}  {v['largest_receiver_share']}")
print('groups (five or more week payers):', len(groups))
