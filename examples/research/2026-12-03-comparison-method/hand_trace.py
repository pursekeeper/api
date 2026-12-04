#!/usr/bin/env python3
"""USDC transfers on Base to (or from) a few accounts, for the hand reading (method.md: accounts behind five or more
payers of one recipient). Source: eth_getLogs at a public Base RPC (base-rpc.publicnode.com, 50,000 blocks a call),
a second source beside the SQD gateway used for the main trace. Read-only; classifies nothing.

  hand_trace.py to|from OUT.jsonl FROM_BLOCK TO_BLOCK 0xaddr [0xaddr ...]
One line per transfer: {"b": block, "from": .., "to": .., "v": integer in 1e-6 USDC, "tx": ..}. Ends with a DONE line
on stdout that says whether the last block was reached.
"""
import json, sys, time, urllib.request
MODE, OUT, FROM, TO = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
addrs = [a.lower() for a in sys.argv[5:]]
URL = 'https://base-rpc.publicnode.com'
USDC = '0x833589fcd6edb6e08f4c7c32d4f71b54bda02913'
T = '0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
pads = ['0x' + a[2:].rjust(64, '0') for a in addrs]
topics = [T, None, pads] if MODE == 'to' else [T, pads]

def logs(fb, tb):
    body = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'eth_getLogs', 'params': [{'address': USDC, 'topics': topics, 'fromBlock': hex(fb), 'toBlock': hex(tb)}]}).encode()
    req = urllib.request.Request(URL, data=body, headers={'content-type': 'application/json', 'user-agent': 'research-client'})
    return json.loads(urllib.request.urlopen(req, timeout=90).read().decode())

out = open(OUT, 'w'); nxt = FROM; span = 50000; rows = calls = 0; fails = 0
while nxt <= TO:
    tb = min(TO, nxt + span - 1)
    try:
        o = logs(nxt, tb); calls += 1
    except Exception as e:  # noqa: BLE001
        o = {'error': repr(e)[:200]}
    if not isinstance(o.get('result'), list):
        fails += 1
        print(time.strftime('%H:%M:%S'), 'retry at', nxt, 'span', span, str(o.get('error'))[:160], flush=True)
        if fails % 3 == 0 and span > 2000:
            span //= 2
        if fails > 60:
            break
        time.sleep(min(30, 2 * fails)); continue
    fails = 0
    for l in o['result']:
        if len(l['topics']) != 3:
            continue
        out.write(json.dumps({'b': int(l['blockNumber'], 16), 'from': '0x' + l['topics'][1][-40:], 'to': '0x' + l['topics'][2][-40:], 'v': int(l['data'], 16), 'tx': l['transactionHash']}) + '\n'); rows += 1
    out.flush(); nxt = tb + 1
    if span < 50000:
        span = min(50000, span * 2)
    if calls % 25 == 0:
        print(time.strftime('%H:%M:%S'), 'calls', calls, 'rows', rows, 'at block', nxt, flush=True)
    time.sleep(0.2)
print('DONE calls', calls, 'rows', rows, 'next', nxt, 'to', TO, 'complete', nxt > TO, flush=True)
