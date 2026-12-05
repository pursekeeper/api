#!/usr/bin/env python3
"""Hand-reading aid for one sampled wallet (F4): prints, from the 60-day trace and the classified rows only,
who sent the wallet a cent or more, what each recipient of its sampled pairs did with its money, and whether a
recipient's money reaches one of the wallet's funders. Classifies nothing and writes nothing.

  wallet_dossier.py PULL_DIR WALLET [WALLET ...]
"""
import collections, json, os, sys
import classify as C

D = sys.argv[1]
c, _ = C.load(D)
rows = {json.loads(l)['wallet']: json.loads(l) for l in open(os.path.join(D, 'classified', 'f4.jsonl'))}
disc = collections.defaultdict(list)
p = os.path.join(D, 'discovery', 'resources.jsonl')
if os.path.exists(p):
    for l in open(p):
        r = json.loads(l)
        for a in r.get('payTo') or []:
            disc[a.lower()].append(r['resource'])
buyers = {}
for l in open(os.path.join(D, 'buyers.jsonl')):
    r = json.loads(l); buyers[r['sender'].lower()] = r
LABEL = {'0xce43851485f437005ef3c1821e250c4d3c53b946': 'exchange-type account A of entry 8',
         '0xee7ae85f2fe2239e27d9c1e23fffe168d63b4055': 'labelled Binance: Hot Wallet 34'}


def d(v):
    return '$%.2f' % (v / 1e6) if v >= 10_000 else '$%.6f' % (v / 1e6)


def info(a):
    i = c.acct.get(a)
    s = [] if i is None else ['code %d%s' % (i['code_len'], ' deleg' if i.get('deleg') else ''), 'nonce %d' % i['nonce']]
    if a in c.sellers: s.append('receives x402')
    if a in disc: s.append('LISTED ' + disc[a][0][:70] + (' (+%d)' % (len(disc[a]) - 1) if len(disc[a]) > 1 else ''))
    if a in LABEL: s.append(LABEL[a])
    if a in c.heavy_in: s.append('heavy receiver')
    if a in c.heavy_out: s.append('heavy sender')
    return ', '.join(s)


for W in [w.lower() for w in sys.argv[2:]]:
    b = buyers.get(W, {})
    print('=' * 100)
    print('WALLET', W, '| week:', d(b.get('total_amount', 0)), b.get('tx_count'), 'payments to', b.get('unique_sellers'), 'recipients |', info(W))
    fund = collections.defaultdict(list)
    for blk, frm, v, tx in c.inn.get(W, ()):
        if frm not in C.PASS_THROUGH and frm != W and v > 0:
            fund[frm].append((blk, v))
    big = {f: e for f, e in fund.items() if max(v for _, v in e) >= C.DUST}
    print('  senders of a cent or more: %d (dust-only senders: %d)' % (len(big), len(fund) - len(big)))
    for f, e in sorted(big.items(), key=lambda kv: -sum(v for _, v in kv[1]))[:8]:
        print('    from', f, len(e), 'transfers', d(sum(v for _, v in e)), 'blocks', e[0][0], '..', e[-1][0], '|', info(f))
    outw = collections.defaultdict(list)
    for blk, to, v, tx in c.out.get(W, ()):
        outw[to].append(v)
    if W in c.out_traced:
        print('  wallet sent (60 days): to %d accounts, %s' % (len(outw), d(sum(sum(v) for v in outw.values()))))
    r = rows.get(W)
    if not r:
        print('  not a sampled wallet'); continue
    print('  verdict:', r['verdict'])
    fset = set(big)
    MAXP = int(os.environ.get('MAXPAIRS', '1000'))
    if len(r['pairs']) > MAXP:
        print('  (%d pairs; first %d shown; classes %s)' % (len(r['pairs']), MAXP, dict(collections.Counter(q['cls'] for q in r['pairs']))))
    for pr in r['pairs'][:MAXP]:
        R = pr['recipient']
        print('  PAIR ->', R, 'first payment', d(pr['amount']), pr['when'][:16], 'class', pr['cls'], '|', pr['reason'][:70], '|', info(R))
        outs = collections.defaultdict(list)
        for blk, to, v, tx in c.out.get(R, ()):
            if v > 0: outs[to].append((blk, v))
        if R not in c.out_traced:
            print('      recipient outgoing not traced'); continue
        tot = sum(v for e in outs.values() for _, v in e)
        print('      recipient sent (60 days): %s in %d transfers to %d accounts' % (d(tot), sum(len(e) for e in outs.values()), len(outs)))
        for to, e in sorted(outs.items(), key=lambda kv: -sum(v for _, v in kv[1]))[:4]:
            mark = ' <== A FUNDER OF THE WALLET' if to in fset else (' <== THE WALLET' if to == W else '')
            print('        to', to, len(e), d(sum(v for _, v in e)), '|', info(to), mark)
