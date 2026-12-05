#!/usr/bin/env python3
"""Every bridge deposit made by one depositor, from the Across bridge's public index. Read-only.
  pull_deposits.py DEPOSITOR OUT.json
The index returns the newest rows first and stops at skip=1000; older rows are reached with endBlock set to one
below the oldest origin block seen, until a round returns nothing new."""
import json, sys, time, urllib.request
D, OUT = sys.argv[1].lower(), sys.argv[2]
def get(u):
    err = None
    for _ in range(6):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={'user-agent': 'research-client'}), timeout=40).read())
        except Exception as e:  # noqa: BLE001
            err = repr(e)[:160]; time.sleep(8)
    raise SystemExit('failed ' + err)
rows, seen, bound = [], set(), None
while True:
    got, skip = [], 0
    while skip < 1000:
        u = f'https://app.across.to/api/deposits?depositor={D}&limit=200&skip={skip}' + (f'&endBlock={bound}' if bound else '')
        r = get(u); got += r
        if len(r) < 200:
            break
        skip += 200; time.sleep(1.5)
    new = [x for x in got if x['id'] not in seen]
    if not new:
        break
    rows += new; seen |= {x['id'] for x in new}
    bound = min(x['depositBlockNumber'] for x in new) - 1
json.dump(rows, open(OUT, 'w'))
print(len(rows), 'deposits,', len({r['recipient'].lower() for r in rows}), 'recipients')
