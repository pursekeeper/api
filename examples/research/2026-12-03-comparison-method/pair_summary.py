#!/usr/bin/env python3
"""The payout wallet of entry 13 and its successor, read as one set (method.md entries 24 (c), 24 (g) and 28).

  pair_summary.py PULL_DIR PER_FUNDER.json WEEK_FROM_BLOCK DISCOVERY.jsonl [DISCOVERY2.jsonl]

Wallets = the week's paying wallets among the receivers of either account, the two accounts themselves left out.
Prints what the two sent them in the 60 days, what the wallets sent in the week and to whom, and whether any
recipient stands in the payment service's discovery list. Classifies nothing.
"""
import collections, json, os, statistics, sys
PULL, PER, WEEK_FROM = sys.argv[1], sys.argv[2], int(sys.argv[3])
D = os.path.join(PULL, 'hand', 'single-funders')
A, B = '0xe88d13593f6391d97b5f1946010d2093fda09221', '0xb9956087bdf4fd4d9c1ebc3aa32b06f2496d4d5b'
per = json.load(open(PER))['per_funder']
sa, sb = set(per[A]['week_payers']) - {A, B}, set(per[B]['week_payers']) - {A, B}
W = sa | sb
fund = collections.defaultdict(list)
for name in ('from-single-funders.jsonl', 'from-single-funders-rpc.jsonl'):
    for l in open(os.path.join(D, name)):
        r = json.loads(l)
        if (name.endswith('-rpc.jsonl')) == (r['b'] >= 54000000) and r['from'] in (A, B) and r['to'] in W:
            fund[r['to']].append((r['b'], r['from'], r['v'] / 1e6))
sent = collections.defaultdict(list)
for name in ('from-group-week-payers.jsonl', 'from-group-week-payers-new5.jsonl'):
    p = os.path.join(D, name)
    if os.path.exists(p):
        for l in open(p):
            r = json.loads(l)
            if r['from'] in W:
                sent[r['from']].append((r['b'], r['to'], r['v'] / 1e6))
got = [x for w in W for x in fund[w]]
perw = [sum(v for _, _, v in fund[w]) for w in W]
print('wallets', len(W), '| of the first account', len(sa), '| of the successor', len(sb), '| of both', len(sa & sb))
print('sent to them by the two: %d transfers, $%.2f; median wallet $%.2f; wallets with no transfer on file %d' % (len(got), sum(v for _, _, v in got), statistics.median(perw), sum(1 for x in perw if x == 0)))
SW = [(w, b, to, v) for w in W for b, to, v in sent[w] if b >= WEEK_FROM]
rc = collections.defaultdict(lambda: [0, 0.0, set()])
for w, b, to, v in SW:
    e = rc[to]; e[0] += 1; e[1] += v; e[2].add(w)
print('in the week: %d payments, $%.2f, to %d recipients, by %d wallets' % (len(SW), sum(x[3] for x in SW), len(rc), len({x[0] for x in SW})))
nrec = collections.Counter(len({to for ww, b, to, v in SW if ww == w}) for w in {x[0] for x in SW})
print('recipients a wallet:', dict(sorted(nrec.items())))
amt = collections.Counter(round(x[3], 6) for x in SW)
print('most frequent amounts:', amt.most_common(4))
five = {to: e for to, e in rc.items() if len(e[2]) >= 5}
print('recipients paid by five or more of the wallets: %d, taking $%.2f in %d payments' % (len(five), sum(e[1] for e in five.values()), sum(e[0] for e in five.values())))
inside = [x for x in SW if x[2] in W]
print('payments to other wallets of the set: %d, $%.2f' % (len(inside), sum(x[3] for x in inside)))
back = [x for x in SW if x[2] in (A, B)]
print('payments back to the two accounts: %d, $%.2f' % (len(back), sum(x[3] for x in back)))
paidby = set()
for name in ('from-single-funders.jsonl', 'from-single-funders-rpc.jsonl'):
    for l in open(os.path.join(D, name)):
        r = json.loads(l)
        if (name.endswith('-rpc.jsonl')) == (r['b'] >= 54000000) and r['from'] in (A, B):
            paidby.add(r['to'])
rp = {to: e for to, e in rc.items() if to in paidby}
print('recipients that the two accounts themselves sent money to: %d of %d, taking $%.2f' % (len(rp), len(rc), sum(e[1] for e in rp.values())))
for fn in sys.argv[4:]:
    listed = set()
    for l in open(fn):
        for p in json.loads(l).get('payTo') or []:
            listed.add(p.lower())
    hit = {to: e for to, e in rc.items() if to in listed}
    print('recipients in the discovery list %s: %d of %d, taking $%.2f' % (os.path.basename(fn), len(hit), len(rc), sum(e[1] for e in hit.values())))
lag = []
for w in sb:
    fb = min((b for b, ff, v in fund[w] if ff == B), default=None)
    nb = min((b for b, to, v in sent[w] if fb is not None and b >= fb), default=None)
    if fb is not None and nb is not None:
        lag.append(nb - fb)
lag.sort()
wk_b = sum(v for w in sb for b, to, v in sent[w] if b >= WEEK_FROM)
print('successor: %d wallets, %d paid after their first transfer from it, median %s blocks later; it sent them $%.2f, they paid $%.2f in the week' % (
    len(sb), len(lag), lag[len(lag) // 2] if lag else None, sum(v for w in sb for b, ff, v in fund[w] if ff == B), wk_b))
