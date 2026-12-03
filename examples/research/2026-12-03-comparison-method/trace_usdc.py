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
if os.path.exists(state_path):
    nxt = json.load(open(state_path))['next']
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
        print(time.strftime('%H:%M:%S'), 'status', status, body[:160].replace('\n', ' '), 'sleep', backoff, flush=True)
        time.sleep(backoff); backoff = min(backoff * 2, 120)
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
            out.write(json.dumps({'b': h['number'], 't': h.get('timestamp'), 'from': '0x' + tp[1][-40:], 'to': '0x' + tp[2][-40:],
                                  'v': int(lg['data'], 16) if lg['data'] not in ('0x', '') else 0, 'tx': lg['transactionHash']}) + '\n')
            rows += 1
    if last is None:
        time.sleep(backoff); backoff = min(backoff * 2, 120); continue
    out.flush()
    nxt = last + 1
    json.dump({'next': nxt, 'from': FROM, 'to': TO, 'addresses': len(addrs), 'mode': MODE}, open(state_path, 'w'))
    if calls % 25 == 0:
        done = (nxt - FROM) / max(1, TO - FROM)
        print(time.strftime('%H:%M:%S'), f'calls {calls} rows {rows} at block {nxt} ({done:.1%}) elapsed {time.time() - t_start:.0f}s', flush=True)
    time.sleep(0.12)
print('DONE calls', calls, 'rows', rows, 'next', nxt, 'elapsed', round(time.time() - t_start), flush=True)
