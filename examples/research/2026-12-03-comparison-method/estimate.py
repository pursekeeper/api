#!/usr/bin/env python3
"""The wallet estimate of "What is reported": how many Base paying wallets of the week fall under each verdict.

  estimate.py PULL_DIR [PURSE_DEPOSITS.jsonl]

The 100 wallets that spent the most are counted one for one; the other N-100 are scaled from the 300 drawn evenly
from them (f4.json). Intervals are 95 percent Wilson intervals on the drawn share, sampling only. Dollars: the 100
are exact; for the rest the dollars of the 300 are printed as observed and scaled by (N-100)/300 beside the known
total of the rest, so the reader can see how far a sample of 300 carries for dollars (not far: a few wallets decide).
If a deposits file is given (one JSON object a line with "recipient"), wallets filled by that one purse are counted
in the whole week's list (buyers.jsonl), which is a count and not an estimate."""
import collections, json, math, sys
P = sys.argv[1].rstrip('/') + '/'
f4 = json.load(open(P + 'f4.json'))
rows = {}
for l in open(P + 'classified/f4.jsonl'):
    r = json.loads(l); rows[r['wallet'].lower()] = r
N = f4['base_wallets']; top = f4['certain']; drawn = f4['drawn']; rest = N - len(top)
assert len(top) == 100 and len(drawn) == 300 and rest == f4['rest']
def wilson(k, n, z=1.959964):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h
verdicts = ['ruled out', 'nothing found against it', 'unresolved']
out = {'N': N, 'top': len(top), 'rest': rest, 'drawn': len(drawn), 'wallets': {}, 'dollars': {}}
top_d = collections.Counter(); drawn_d = collections.Counter(); top_n = collections.Counter(); drawn_n = collections.Counter()
for c in top:
    v = rows[c['sender'].lower()]['verdict']; top_n[v] += 1; top_d[v] += c['total_amount']
for c in drawn:
    v = rows[c['sender'].lower()]['verdict']; drawn_n[v] += 1; drawn_d[v] += c['total_amount']
rest_dollars = round(f4['base_dollars'] - f4['certain_dollars'], 6)
print(f"Base paying wallets in the week: {N:,}; the 100 largest paid ${f4['certain_dollars']:,.2f} of ${f4['base_dollars']:,.2f}; the other {rest:,} paid ${rest_dollars:,.2f}")
print('\nWALLETS  verdict: 100 largest (counted) + rest (estimate from 300, 95% interval) = all')
for v in verdicts:
    lo, hi = wilson(drawn_n[v], len(drawn))
    est = drawn_n[v] / len(drawn) * rest
    o = {'top': top_n[v], 'drawn': drawn_n[v], 'rest_est': round(est), 'rest_lo': round(lo * rest), 'rest_hi': round(hi * rest),
         'all_est': top_n[v] + round(est), 'all_lo': top_n[v] + round(lo * rest), 'all_hi': top_n[v] + round(hi * rest)}
    out['wallets'][v] = o
    print(f"  {v:26s} {top_n[v]:3d} + {o['rest_est']:6,} ({o['rest_lo']:,} to {o['rest_hi']:,})  [{drawn_n[v]} of 300]  = {o['all_est']:,} ({o['all_lo']:,} to {o['all_hi']:,}), {o['all_est']/N:.1%} of wallets")
print('\nDOLLARS  verdict: 100 largest (exact) | the 300 drawn (observed) | drawn scaled to the rest')
tot_scaled = 0
for v in verdicts:
    sc = drawn_d[v] / 1e6 * rest / len(drawn); tot_scaled += sc
    out['dollars'][v] = {'top': round(top_d[v] / 1e6, 2), 'drawn': round(drawn_d[v] / 1e6, 2), 'rest_scaled': round(sc, 2)}
    print(f"  {v:26s} ${top_d[v]/1e6:12,.2f} | ${drawn_d[v]/1e6:9,.2f} | ${sc:11,.2f}")
out['dollars']['rest_known'] = rest_dollars; out['dollars']['rest_scaled_total'] = round(tot_scaled, 2)
big = sorted(drawn, key=lambda c: -c['total_amount'])[:5]
print(f"  the rest paid ${rest_dollars:,.2f} (known); the 300 scaled give ${tot_scaled:,.2f}; the five largest of the 300: " +
      ', '.join(f"${c['total_amount']/1e6:,.2f} ({rows[c['sender'].lower()]['verdict'].split()[0]})" for c in big))
# what the wallets of each verdict among the 300 pay: recipients by number of drawn wallets
print('\nTHE 300 DRAWN, by verdict and recipient of the first pair (wallets, their week dollars)')
by = collections.defaultdict(lambda: [0, 0])
for c in drawn:
    r = rows[c['sender'].lower()]
    recs = sorted({p['recipient'] for p in r['pairs']})
    key = (r['verdict'], recs[0] if len(recs) == 1 else f'{len(recs)} recipients')
    by[key][0] += 1; by[key][1] += c['total_amount']
out['drawn_by_recipient'] = []
for (v, rc), (n, d) in sorted(by.items(), key=lambda kv: (verdicts.index(kv[0][0]), -kv[1][0])):
    out['drawn_by_recipient'].append({'verdict': v, 'recipient': rc, 'wallets': n, 'dollars': round(d / 1e6, 6)})
    if n >= 3:
        print(f"  {v:26s} {rc:44s} {n:4d} wallets ${d/1e6:10,.4f}")
small = collections.Counter(); small_d = collections.Counter()
for (v, rc), (n, d) in by.items():
    if n < 3: small[v] += n; small_d[v] += d
for v in verdicts:
    if small[v]: print(f"  {v:26s} {'(recipients with one or two drawn wallets)':44s} {small[v]:4d} wallets ${small_d[v]/1e6:10,.4f}")
if len(sys.argv) > 2:
    purse = {json.loads(l)['recipient'].lower() for l in open(sys.argv[2])}
    week = [json.loads(l) for l in open(P + 'buyers.jsonl')]
    wk = [b for b in week if 'base' in b['chains'] and b['sender'].lower() in purse]
    in_top = sum(1 for c in top if c['sender'].lower() in purse); in_drawn = [c for c in drawn if c['sender'].lower() in purse]
    vd = collections.Counter(rows[c['sender'].lower()]['verdict'] for c in in_drawn)
    print(f"\nONE PURSE ({len(purse):,} wallets it filled): {len(wk)} of the week's {N:,} wallets (counted), {sum(b['tx_count'] for b in wk):,} payments, ${sum(b['total_amount'] for b in wk)/1e6:,.2f}; "
          f"{in_top} among the 100 largest, {len(in_drawn)} among the 300 drawn {dict(vd)}")
    out['purse'] = {'filled': len(purse), 'week_wallets': len(wk), 'week_payments': sum(b['tx_count'] for b in wk), 'week_dollars': round(sum(b['total_amount'] for b in wk) / 1e6, 2), 'in_top': in_top, 'in_drawn': len(in_drawn)}
    nf = out['wallets']['nothing found against it']
    print(f"  nothing found, all wallets: {nf['all_est']:,} ({nf['all_lo']:,} to {nf['all_hi']:,}); of these the purse's {len(wk)} are counted; without them {nf['all_est']-len(wk):,} ({nf['all_lo']-len(wk):,} to {nf['all_hi']-len(wk):,})")
json.dump(out, open(P + 'classified/estimate.json', 'w'), indent=1)
