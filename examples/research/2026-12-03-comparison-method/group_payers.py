#!/usr/bin/env python3
"""Where the paying wallets behind one funder send their money (method.md entry 24).

  group_payers.py PULL_DIR PER_FUNDER.json WEEK_FROM_BLOCK OUT.json

PER_FUNDER.json = the output of single_funders.py. Reads PULL_DIR/hand/single-funders/from-group-week-payers.jsonl and, if present, from-group-week-payers-new5.jsonl
(every USDC transfer the funded week payers sent, Base blocks 54,000,000 to 65,555,634) and the two funder files.
Per funder with five or more week payers among its receivers: what it sent them, what they sent on, to how many
recipients, the largest recipients and how many of the group's wallets pay each, and what goes back to the funder
or round among the group. Classifies nothing.
"""
import collections, json, os, sys
PULL, PER, WEEK_FROM, OUT = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
D = os.path.join(PULL, 'hand', 'single-funders')
per = json.load(open(PER))
groups = {a: set(per['per_funder'][a]['week_payers']) for a in per['groups_five_or_more_week_payers']}
allf = set(per['per_funder'])
fund = collections.defaultdict(list)          # wallet -> [(block, funder, usd)]
for name in ('from-single-funders.jsonl', 'from-single-funders-rpc.jsonl'):
    for l in open(os.path.join(D, name)):
        r = json.loads(l)
        if (name.endswith('-rpc.jsonl')) == (r['b'] >= 54000000):
            fund[r['to']].append((r['b'], r['from'], r['v'] / 1e6))
sent = collections.defaultdict(list)          # wallet -> [(block, to, usd)]
seen_from = {}
for name in ('from-group-week-payers.jsonl', 'from-group-week-payers-new5.jsonl'):   # the second file: the five wallets
    p = os.path.join(D, name)                                                         # the finished early pull added (entry 28)
    if not os.path.exists(p):
        continue
    for l in open(p):
        r = json.loads(l)
        if seen_from.setdefault(r['from'], name) != name:
            raise SystemExit('wallet %s is in both send files' % r['from'])           # a wallet's sends come from one file only
        sent[r['from']].append((r['b'], r['to'], r['v'] / 1e6))
out = {}
for f, wallets in sorted(groups.items(), key=lambda x: -len(x[1])):
    got = [(b, v) for w in wallets for b, ff, v in fund[w] if ff == f]
    S = [(w, b, to, v) for w in wallets for b, to, v in sent[w]]
    SW = [x for x in S if x[1] >= WEEK_FROM]
    def summary(rows):
        rc = collections.defaultdict(lambda: [0, 0.0, set()])
        for w, b, to, v in rows:
            e = rc[to]; e[0] += 1; e[1] += v; e[2].add(w)
        top = sorted(rc.items(), key=lambda x: -len(x[1][2]))[:6]
        tot = sum(v for _, _, _, v in rows)
        return {'transfers': len(rows), 'usd': round(tot, 2), 'recipients': len(rc), 'wallets_that_sent': len({w for w, _, _, _ in rows}),
                'back_to_funder_usd': round(sum(v for w, b, to, v in rows if to == f), 2),
                'to_other_wallets_of_the_group_usd': round(sum(v for w, b, to, v in rows if to in wallets), 2),
                'to_any_listed_funder_usd': round(sum(v for w, b, to, v in rows if to in allf), 2),
                'top_recipients_by_wallets': [{'recipient': to, 'wallets': len(e[2]), 'transfers': e[0], 'usd': round(e[1], 2)} for to, e in top],
                'recipients_per_wallet_median': sorted(len({to for ww, b, to, v in rows if ww == w}) for w in {w for w, _, _, _ in rows})[len({w for w, _, _, _ in rows}) // 2] if rows else 0}
    # does the wallet pay only after it was funded, and how soon
    lag = []
    for w in wallets:
        fb = min((b for b, ff, v in fund[w] if ff == f), default=None)
        sb = min((b for b, to, v in sent[w] if fb is not None and b >= fb), default=None)
        if fb is not None and sb is not None:
            lag.append(sb - fb)
    lag.sort()
    out[f] = {'week_payers': len(wallets), 'funded_transfers': len(got), 'funded_usd': round(sum(v for b, v in got), 2),
              'funding_first_block': min((b for b, v in got), default=None), 'funding_last_block': max((b for b, v in got), default=None),
              'sent_since_block_54000000': summary(S), 'sent_in_the_week': summary(SW),
              'blocks_from_first_funding_to_next_payment_median': lag[len(lag) // 2] if lag else None, 'wallets_with_a_payment_after_funding': len(lag)}
json.dump(out, open(OUT, 'w'), indent=1)
for f, o in out.items():
    print('\n== funder', f, '| week payers', o['week_payers'], '| it sent them $%.2f in %d transfers, blocks %s..%s' % (o['funded_usd'], o['funded_transfers'], o['funding_first_block'], o['funding_last_block']))
    for key in ('sent_since_block_54000000', 'sent_in_the_week'):
        s = o[key]
        print('  %s: %d transfers $%.2f to %d recipients by %d wallets (median %d recipients a wallet); back to the funder $%.2f; to group wallets $%.2f; to any listed funder $%.2f' % (
            key, s['transfers'], s['usd'], s['recipients'], s['wallets_that_sent'], s['recipients_per_wallet_median'], s['back_to_funder_usd'], s['to_other_wallets_of_the_group_usd'], s['to_any_listed_funder_usd']))
        for t in s['top_recipients_by_wallets']:
            print('      %s  paid by %d of the wallets, %d transfers, $%.2f' % (t['recipient'], t['wallets'], t['transfers'], t['usd']))
    print('  wallets with a payment after their first funding: %d; median blocks between: %s' % (o['wallets_with_a_payment_after_funding'], o['blocks_from_first_funding_to_next_payment_median']))
