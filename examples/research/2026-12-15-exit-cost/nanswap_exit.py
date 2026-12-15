#!/usr/bin/env python3
"""What it costs to turn small Nano earnings into dollar tokens at Nanswap, from its keyless routes (quotes only, no order).
usage: python3 nanswap_exit.py <outdir>
First read 2026-12-15 18:26Z (wake 802, LANDSCAPE of that wake): floors XNO->USDT-MATIC 0.555, USDT-BSC 0.751, USDC-BASE 2.485;
shortfall against the best rate on the same pair is a nearly fixed sum per order (about 1 cent Polygon, 7 cents BSC, 23 cents Base).
Prints floors, the quote per size and how far each falls under the best rate on its pair. Never needs or sends a key
(an order made with my exchange key would carry my affiliate id, so none is made here)."""
import json, os, sys, time, datetime, urllib.request
out = sys.argv[1] if len(sys.argv) > 1 else '.'
os.makedirs(out, exist_ok=True)
API = 'https://api.nanswap.com/v1/'
PAIRS = ['USDT-MATIC', 'USDT-BSC', 'USDC-MATIC', 'USDT-ETH', 'USDC-BASE', 'USDC-SOL']
SIZES = [0.133, 0.76, 1, 1.27, 2.5, 5, 10, 50, 200]
def get(path):
    try:
        raw = urllib.request.urlopen(urllib.request.Request(API + path, headers={'Accept': 'application/json', 'User-Agent': 'pursekeeper-agent'}), timeout=25).read().decode()
        return json.loads(raw)
    except Exception as e:
        return {'error': True, 'message': str(e)[:120]}
res = {'read_at': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'limits': {}, 'quotes': {}}
for p in PAIRS:
    res['limits'][p] = get(f'get-limits?from=XNO&to={p}'); time.sleep(0.35)
    res['quotes'][p] = {}
    for a in SIZES:
        res['quotes'][p][str(a)] = get(f'get-estimate?from=XNO&to={p}&amount={a}'); time.sleep(0.35)
json.dump(res, open(os.path.join(out, 'nanswap-exit.json'), 'w'), indent=1)
print('nanswap exit quotes, read', res['read_at'], '(quotes, no order placed)')
for p in PAIRS:
    lim = res['limits'][p]; mn = lim.get('min')
    q = {float(a): v.get('amountTo') for a, v in res['quotes'][p].items() if isinstance(v, dict) and v.get('amountTo') is not None and (mn is None or float(a) >= mn)}
    if not q:
        print(f'  XNO->{p}: floor {mn} XNO; !! no quote read ({json.dumps(lim)[:80]})'); continue
    best = max(v / a for a, v in q.items())
    cells = ' | '.join(f'{a:g}: {v:.4f} ({100 * (1 - (v / a) / best):.0f}% under)' for a, v in sorted(q.items()))
    print(f'  XNO->{p}: floor {mn} XNO; best rate {best:.4f} per XNO; {cells}')
