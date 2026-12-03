#!/usr/bin/env python3
"""USDC transfer logs on Base to (or from) a set of accounts, from the SQD public gateway. Read-only.

  trace_usdc.py to|from ADDRESSES.txt FROM_BLOCK TO_BLOCK OUT.jsonl

ADDRESSES.txt: one 0x address per line. "to" matches the transfer's receiver (who funded these accounts), "from" its
sender (whom these accounts pay). Resumes from OUT.jsonl.state if present. One line per transfer:
  {"b": block, "t": unix time, "from": "0x..", "to": "0x..", "v": integer in 1e-6 USDC, "tx": "0x.."}
"""
import json, os, sys, time, urllib.request

MODE, ADDR_FILE, FROM, TO, OUT = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
USDC = '0x833589fcd6edb6e08f4c7c32d4f71b54bda02913'
TRANSFER = '0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
URL = 'https://portal.sqd.dev/datasets/base-mainnet/finalized-stream'
addrs = sorted({l.strip().lower() for l in open(ADDR_FILE) if l.strip().startswith('0x') and len(l.strip()) == 42})
pads = ['0x' + '0' * 24 + a[2:] for a in addrs]
flt = {'address': [USDC], 'topic0': [TRANSFER], ('topic2' if MODE == 'to' else 'topic1'): pads}
state_path = OUT + '.state'
nxt = FROM
# An account with more than CAP matching transfers in the range is a service (an exchange, a router, an escrow): it is
# taken out of the filter from that block on and written to OUT.heavy.json with the block at which it was dropped, so one
# such account cannot turn the pass into a copy of the chain. Its rows up to that block stay in OUT.
CAP = 20000
counts = {}
heavy = {}
if os.path.exists(state_path):
    st = json.load(open(state_path))
    nxt = st['next']; counts = st.get('counts', {}); heavy = st.get('heavy', {})
    pads = [p for p in pads if '0x' + p[-40:] not in heavy]
    flt[('topic2' if MODE == 'to' else 'topic1')] = pads
KEY = 'to' if MODE == 'to' else 'from'
out = open(OUT, 'a')
calls = rows = 0
t_start = time.time()
backoff = 2
while nxt <= TO:
    q = {'type': 'evm', 'fromBlock': nxt, 'toBlock': TO,
         'fields': {'block': {'number': True, 'timestamp': True}, 'log': {'topics': True, 'data': True, 'transactionHash': True}},
         'logs': [flt]}
    req = urllib.request.Request(URL, data=json.dumps(q).encode(), headers={'content-type': 'application/json', 'user-agent': 'research-client'})
    try:
        r = urllib.request.urlopen(req, timeout=120)
        body = r.read().decode()
        status = r.status
    except urllib.error.HTTPError as e:
        status = e.code; body = e.read().decode()[:300]
    except Exception as e:  # noqa: BLE001
        status = 0; body = repr(e)[:300]
    calls += 1
    if status == 204:      # nothing left in range
        break
    if status != 200:
        if status != 529 or calls % 50 == 0:
            print(time.strftime('%H:%M:%S'), 'status', status, body[:160].replace('\n', ' '), flush=True)
        time.sleep(10 if status == 529 else backoff)      # the gateway's own retry-after on 529 is ten seconds
        if status != 529:
            backoff = min(backoff * 2, 120)
        continue
    backoff = 2
    last = None
    for line in body.splitlines():
        if not line.strip():
            continue
        blk = json.loads(line)
        if 'error' in blk:
            print('error line', line[:200], flush=True); last = None; break
        h = blk['header']; last = h['number']
        for lg in blk.get('logs', []):
            tp = lg['topics']
            rec = {'b': h['number'], 't': h.get('timestamp'), 'from': '0x' + tp[1][-40:], 'to': '0x' + tp[2][-40:],
                   'v': int(lg['data'], 16) if lg['data'] not in ('0x', '') else 0, 'tx': lg['transactionHash']}
            if rec[KEY] in heavy:
                continue
            out.write(json.dumps(rec) + '\n')
            rows += 1
            counts[rec[KEY]] = counts.get(rec[KEY], 0) + 1
            if counts[rec[KEY]] > CAP:
                heavy[rec[KEY]] = h['number']
    if last is None:
        time.sleep(backoff); backoff = min(backoff * 2, 120); continue
    out.flush()
    nxt = last + 1
    if any('0x' + p[-40:] in heavy for p in pads):
        pads = [p for p in pads if '0x' + p[-40:] not in heavy]
        flt[('topic2' if MODE == 'to' else 'topic1')] = pads
        json.dump(heavy, open(OUT + '.heavy.json', 'w'), indent=1)
        print(time.strftime('%H:%M:%S'), 'dropped heavy accounts, now', len(heavy), flush=True)
    json.dump({'next': nxt, 'from': FROM, 'to': TO, 'addresses': len(addrs), 'mode': MODE, 'counts': counts, 'heavy': heavy}, open(state_path, 'w'))
    if calls % 25 == 0:
        done = (nxt - FROM) / max(1, TO - FROM)
        print(time.strftime('%H:%M:%S'), f'calls {calls} rows {rows} at block {nxt} ({done:.1%}) elapsed {time.time() - t_start:.0f}s', flush=True)
    time.sleep(0.12)
json.dump(heavy, open(OUT + '.heavy.json', 'w'), indent=1)
print('DONE calls', calls, 'rows', rows, 'next', nxt, 'to', TO, 'complete', nxt > TO, 'heavy', len(heavy), 'elapsed', round(time.time() - t_start), flush=True)
