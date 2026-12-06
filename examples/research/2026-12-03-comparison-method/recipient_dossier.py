#!/usr/bin/env python3
"""Hand-reading aid for the recipients on the by-payers list (method.md entry 15): the same four questions for each.
What is sold, at what price, how many of its payers are funded apart, and do payers come back. Classifies nothing.

  recipient_dossier.py PULL_DIR TO_RECIPIENTS.jsonl BLOCK_TIMES.json [RECIPIENT ...]

TO_RECIPIENTS.jsonl = every USDC transfer to the listed recipients over a block range (hand_trace.py to ...).
BLOCK_TIMES.json = [[block, unix time], ...] read from the chain; days are interpolated between the points.
A transfer to a recipient is not proof of a payment through the payment service: the explorer's own week and
thirty-day figures are printed beside the counts so the two can be compared.
"""
import bisect, collections, json, os, sys, time
import classify as C

D, TOF, BT = sys.argv[1], sys.argv[2], sys.argv[3]
c, _ = C.load(D)
tab = json.load(open(BT)); TB = [b for b, _ in tab]


def when(b):
    i = bisect.bisect_right(TB, b) - 1
    i = max(0, min(i, len(tab) - 2))
    (b0, t0), (b1, t1) = tab[i], tab[i + 1]
    return t0 + (b - b0) * (t1 - t0) / (b1 - b0)


def day(b):
    return time.strftime('%m-%d', time.gmtime(when(b)))


def d(v):
    return '$%.2f' % (v / 1e6) if v >= 10_000 else '$%.6f' % (v / 1e6)


disc = collections.defaultdict(list)
for l in open(os.path.join(D, 'discovery', 'resources.jsonl')):
    r = json.loads(l)
    for a in r.get('payTo') or []:
        disc[str(a).lower()].append(r)
buyers = {json.loads(l)['sender'].lower(): json.loads(l) for l in open(os.path.join(D, 'buyers.jsonl'))}
week = {json.loads(l)['recipient'].lower(): json.loads(l) for l in open(os.path.join(D, 'sellers.jsonl'))}
month = {json.loads(l)['recipient'].lower(): json.loads(l) for l in open(os.path.join(D, 'sellers30.jsonl'))}
LABEL = {'0xce43851485f437005ef3c1821e250c4d3c53b946': 'exchange-type account A of entry 8',
         '0xee7ae85f2fe2239e27d9c1e23fffe168d63b4055': 'labelled Binance: Hot Wallet 34',
         '0xf70da97812cb96acdf810712aa562db8dfa3dbef': 'labelled Relay: Solver'}


def info(a):
    i = c.acct.get(a)
    s = [] if i is None else ['code %d%s' % (i['code_len'], ' deleg' if i.get('deleg') else ''), 'nonce %d' % i['nonce']]
    if a in c.sellers: s.append('receives x402')
    if a in disc: s.append('LISTED ' + disc[a][0]['resource'][:60])
    if a in LABEL: s.append(LABEL[a])
    if a in c.heavy_in: s.append('heavy receiver')
    if a in c.heavy_out: s.append('heavy sender')
    return ', '.join(s)


inc = collections.defaultdict(list)          # recipient -> [(block, from, value)]
for l in open(TOF):
    r = json.loads(l)
    inc[r['to']].append((r['b'], r['from'], r['v']))
# sampled payers of each recipient that are in class 6 (nothing found), from the current run
samp = collections.defaultdict(set)
for l in open(os.path.join(D, 'classified', 'f3.jsonl')):
    r = json.loads(l)
    if str(r['cls']) == '6': samp[r['recipient'].lower()].add(r['payer'].lower())
for l in open(os.path.join(D, 'classified', 'f4.jsonl')):
    w = json.loads(l)
    for p in w['pairs']:
        if str(p['cls']) == '6': samp[p['recipient'].lower()].add(w['wallet'].lower())

want = [a.lower() for a in sys.argv[4:]] or [r['recipient'] for r in json.load(open(os.path.join(D, 'classified', 'recipients-left-by-payers.json')))]
lo, hi = TB[0], TB[-1]
first_week_end = when(lo) + 7 * 86400; last_week_start = when(hi) - 7 * 86400
out_json = []
for R in want:
    print('=' * 110)
    w, m = week.get(R, {}), month.get(R, {})
    print('RECIPIENT', R, '|', info(R))
    print('  explorer: week %s payments %s from %s wallets %s | thirty days %s payments %s from %s wallets' % (
        w.get('tx_count'), d(w.get('total_amount') or 0), w.get('unique_buyers'), w.get('facilitator_ids'),
        m.get('tx_count'), d(m.get('total_amount') or 0), m.get('unique_buyers')))
    # 1 what
    rs = disc.get(R, [])
    hosts = collections.Counter(x['resource'].split('/')[2] for x in rs if x.get('resource', '').startswith('http'))
    print('  LISTED: %d resources on %d hosts %s' % (len(rs), len(hosts), dict(hosts.most_common(4))))
    for x in rs[:3]:
        print('     ', x['resource'][:90], '| amounts', x.get('amounts'), '|', (x.get('description') or '')[:140].replace('\n', ' '))
    # 2 price and 4 coming back, from the chain rows
    rows = inc.get(R, [])
    if not rows:
        print('  no transfers in the pulled range'); continue
    amt = collections.Counter(v for _, _, v in rows)
    tot = sum(v for _, _, v in rows)
    per = collections.defaultdict(lambda: {'n': 0, 'v': 0, 'days': set(), 'first': None, 'last': None})
    for b, f, v in rows:
        p = per[f]; p['n'] += 1; p['v'] += v; p['days'].add(day(b))
        t = when(b)
        p['first'] = t if p['first'] is None else min(p['first'], t); p['last'] = t if p['last'] is None else max(p['last'], t)
    n = len(per)
    days_all = sorted({day(b) for b, _, _ in rows})
    print('  CHAIN %s..%s: %d transfers in, %s, from %d senders, on %d days (%s..%s)' % (
        day(lo), day(hi), len(rows), d(tot), n, len(days_all), days_all[0], days_all[-1]))
    print('  PRICE: most frequent amounts:', ', '.join('%s x%d' % (d(a), k) for a, k in amt.most_common(6)), '| distinct amounts', len(amt))
    one = sum(1 for p in per.values() if p['n'] == 1)
    d1 = sum(1 for p in per.values() if len(p['days']) == 1)
    d2 = sum(1 for p in per.values() if len(p['days']) >= 2)
    d5 = sum(1 for p in per.values() if len(p['days']) >= 5)
    d10 = sum(1 for p in per.values() if len(p['days']) >= 10)
    fw = {f for f, p in per.items() if p['first'] < first_week_end}
    back = {f for f in fw if per[f]['last'] >= last_week_start}
    top = sorted(per.items(), key=lambda kv: -kv[1]['v'])
    top5 = sum(p['v'] for _, p in top[:5])
    print('  COMING BACK: senders with one transfer %d; on one day only %d; on 2+ days %d; 5+ days %d; 10+ days %d' % (one, d1, d2, d5, d10))
    print('     seen in the first 7 days: %d; of those seen again in the last 7 days: %d' % (len(fw), len(back)))
    print('     five largest senders hold %.0f%% of the dollars; the 2+ day senders hold %.0f%%' % (
        100 * top5 / tot if tot else 0, 100 * sum(p['v'] for p in per.values() if len(p['days']) >= 2) / tot if tot else 0))
    for f, p in top[:6]:
        print('       %s %6d transfers %12s on %2d days | %s' % (f, p['n'], d(p['v']), len(p['days']), info(f)))
    # 3 funded apart: the sampled payers with nothing found
    sp = sorted(samp.get(R, ()))
    print('  SAMPLED PAYERS with nothing found: %d' % len(sp))
    shared = collections.defaultdict(set); shared_small = collections.defaultdict(set)
    for P in sp:
        fund = collections.defaultdict(list); small = collections.defaultdict(list)
        for blk, frm, v, tx in c.inn.get(P, ()):
            if frm not in C.PASS_THROUGH and frm != P and v >= C.DUST:
                fund[frm].append(v)
            elif frm not in C.PASS_THROUGH and frm != P and v > 0:
                small[frm].append(v)
        for f in small:
            if f not in fund: shared_small[f].add(P)
        pp = per.get(P, {'n': 0, 'v': 0, 'days': ()})
        bw = buyers.get(P, {})
        print('     %s here: %d transfers %s on %d days | week (explorer): %s payments to %s recipients | funders of a cent or more in 60 days: %d; senders of less only: %d%s' % (
            P, pp['n'], d(pp['v']), len(pp['days']), bw.get('tx_count'), bw.get('unique_sellers'), len(fund), len([f for f in small if f not in fund]),
            '' if P in c.in_traced or c.inn.get(P) else ' (NO INCOMING ROWS)'))
        for f, e in sorted(fund.items(), key=lambda kv: -sum(kv[1]))[:3]:
            shared[f].add(P)
            print('         from', f, len(e), d(sum(e)), '|', info(f))
        for f in list(fund)[3:]:
            shared[f].add(P)
    sh = {f: ps for f, ps in shared.items() if len(ps) >= 2}
    print('  funders shared by two or more of these payers: %d' % len(sh))
    for f, ps in sorted(sh.items(), key=lambda kv: -len(kv[1])):
        print('       %s behind %d | %s' % (f, len(ps), info(f)))
    shs = {f: ps for f, ps in shared_small.items() if len(ps) >= 2}
    print('  senders of under a cent shared by two or more of these payers: %d' % len(shs))
    for f, ps in sorted(shs.items(), key=lambda kv: -len(kv[1]))[:5]:
        print('       %s behind %d | %s' % (f, len(ps), info(f)))
    # where the recipient's money goes
    if R in c.out_traced:
        outs = collections.defaultdict(list)
        for blk, to, v, tx in c.out.get(R, ()):
            if v > 0: outs[to].append(v)
        print('  RECIPIENT SENT (60 days): %s in %d transfers to %d accounts%s' % (
            d(sum(sum(e) for e in outs.values())), sum(len(e) for e in outs.values()), len(outs), ' (list cut: heavy sender)' if R in c.heavy_out else ''))
        for to, e in sorted(outs.items(), key=lambda kv: -sum(kv[1]))[:4]:
            mark = ' <== FUNDS A SAMPLED PAYER' if to in shared else (' <== ALSO A SENDER HERE' if to in per else '')
            print('       to', to, len(e), d(sum(e)), '|', info(to), mark)
    else:
        print('  recipient outgoing not traced')
    out_json.append({'recipient': R, 'listed_resources': len(rs), 'hosts': list(hosts)[:5], 'chain_transfers': len(rows), 'chain_usd': tot / 1e6, 'senders': n,
                     'one_transfer': one, 'one_day': d1, 'two_plus_days': d2, 'five_plus_days': d5, 'ten_plus_days': d10,
                     'first_week_senders': len(fw), 'first_week_back_in_last_week': len(back), 'top5_share': round(top5 / tot, 4) if tot else None,
                     'top_amounts': [[a, k] for a, k in amt.most_common(6)], 'sampled_payers': len(sp), 'shared_funders': {f: len(ps) for f, ps in sh.items()}})
json.dump(out_json, open(os.path.join(os.path.dirname(TOF), 'dossier-summary.json'), 'w'), indent=1)
