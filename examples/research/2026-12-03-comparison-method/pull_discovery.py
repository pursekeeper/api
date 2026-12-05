#!/usr/bin/env python3
"""The payment service's public discovery list (Coinbase CDP x402 Bazaar), paged in full: one line per resource with
its URL and the payTo accounts it names. For the hand reading of unlabelled recipients (method.md): which resource, if
any, names a recipient account. Read-only.
  pull_discovery.py OUT.jsonl [LIMIT]
"""
import json, sys, time, urllib.request
OUT = sys.argv[1]; LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 else 100
B = 'https://api.cdp.coinbase.com/platform/v2/x402/discovery/resources'
def get(off):
    for i in range(6):
        try:
            r = urllib.request.urlopen(urllib.request.Request(f'{B}?limit={LIMIT}&offset={off}', headers={'user-agent': 'research-client'}), timeout=60)
            return json.load(r)
        except Exception as e:  # noqa: BLE001
            err = repr(e)[:160]; time.sleep(2 + 3 * i)
    print(time.strftime('%H:%M:%S'), 'no answer at offset', off, err, flush=True); return None
out = open(OUT, 'w'); off = 0; total = None; n = 0
while True:
    d = get(off)
    if d is None: break
    items = d.get('items') or []
    total = (d.get('pagination') or {}).get('total', total)
    got = (d.get('pagination') or {}).get('limit', LIMIT)
    for it in items:
        acc = it.get('accepts') or []
        out.write(json.dumps({'resource': it.get('resource') or it.get('url'), 'type': it.get('type'), 'lastUpdated': it.get('lastUpdated'),
                              'payTo': sorted({str(a.get('payTo', '')).lower() for a in acc}), 'networks': sorted({str(a.get('network')) for a in acc}),
                              'amounts': sorted({str(a.get('amount') or a.get('maxAmountRequired')) for a in acc})[:4],
                              'description': (it.get('description') or (acc[0].get('description') if acc else '') or '')[:200]}) + '\n')
        n += 1
    out.flush()
    if not items: break
    off += len(items)
    if off % 5000 < len(items): print(time.strftime('%H:%M:%S'), 'rows', n, 'of', total, 'page size served', got, flush=True)
    if total is not None and off >= total: break
print('DONE rows', n, 'total', total, 'complete', total is not None and n >= total, flush=True)
