#!/usr/bin/env python3
"""Find, by block timestamp, the first Base block at or after (end of the traced range minus 60 days).

  find_early_range.py PULLDIR

Written 2026-12-03 after I found that build_frames.py had set the range's first block as "last block minus 60 x 43,200",
which is 60 days only at one block every 2 s. Base has made a block every 0.2 s since 2026-11-05 (between blocks
53,553,849 and 53,555,722 by timestamps read from the public RPC), so that range covered six days. Writes
PULLDIR/range-early.json: the blocks still to trace, from the true 60-day start to the block before the old start.
"""
import datetime, json, sys, time, urllib.request

D = sys.argv[1]
old = json.load(open(D + '/range.json'))

def stamp(b):
    for _ in range(4):
        try:
            req = urllib.request.Request('https://mainnet.base.org', data=json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'eth_getBlockByNumber', 'params': [hex(b), False]}).encode(), headers={'content-type': 'application/json', 'user-agent': 'research-client'})
            return int(json.load(urllib.request.urlopen(req, timeout=30))['result']['timestamp'], 16)
        except Exception:  # noqa: BLE001
            time.sleep(2)
    raise SystemExit('the RPC did not answer')

ts = lambda t: datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S')
t_end = stamp(old['to']); target = t_end - 60 * 86400
lo, hi = 30000000, old['from']
while lo < hi:
    mid = (lo + hi) // 2
    if stamp(mid) < target: lo = mid + 1
    else: hi = mid
out = {'early_from': lo, 'early_to': old['from'] - 1, 'found_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'target_time': ts(target), 'end_block': old['to'], 'end_time': ts(t_end), 'old_from_time': ts(stamp(old['from']))}
json.dump(out, open(D + '/range-early.json', 'w'), indent=1)
print(out)
