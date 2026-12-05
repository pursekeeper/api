#!/usr/bin/env python3
"""USDC transfers on Arbitrum to one account, from the SQD public gateway. Read-only, resumable.
  arb_to.py ADDRESS FROM_BLOCK TO_BLOCK OUT.jsonl
One line per transfer: {"b": block, "t": unix time, "from": "0x..", "v": integer in 1e-6 USDC, "tx": "0x.."}.
OUT.jsonl.state holds the next block; OUT.jsonl.done is written when the range is complete."""
import json, os, sys, time, urllib.request
ADDR, FROM, TO, OUT = sys.argv[1].lower(), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
URL = 'https://portal.sqd.dev/datasets/arbitrum-one/finalized-stream'
USDC = '0xaf88d065e77c8cc2239327c5edb3a432268e5831'
T = '0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
nxt = FROM
if os.path.exists(OUT + '.state'):
    nxt = json.load(open(OUT + '.state'))['next']
out = open(OUT, 'a')
while nxt <= TO:
    q = {'type': 'evm', 'fromBlock': nxt, 'toBlock': TO,
         'fields': {'block': {'number': True, 'timestamp': True}, 'log': {'topics': True, 'data': True, 'transactionHash': True}},
         'logs': [{'address': [USDC], 'topic0': [T], 'topic2': ['0x' + '0' * 24 + ADDR[2:]]}]}
    try:
        r = urllib.request.urlopen(urllib.request.Request(URL, data=json.dumps(q).encode(), headers={'content-type': 'application/json', 'user-agent': 'research-client'}), timeout=120)
        status, body = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        status, body = e.code, e.read().decode()[:200]
    except Exception as e:  # noqa: BLE001
        status, body = 0, repr(e)[:200]
    if status == 204:
        break
    if status != 200:
        time.sleep(10)
        continue
    last = None
    for line in body.splitlines():
        if not line.strip():
            continue
        b = json.loads(line)
        last = b['header']['number']
        for lg in b.get('logs', []):
            out.write(json.dumps({'b': last, 't': b['header'].get('timestamp'), 'from': '0x' + lg['topics'][1][-40:],
                                  'v': int(lg['data'], 16) if lg['data'] not in ('0x', '') else 0, 'tx': lg['transactionHash']}) + '\n')
    out.flush()
    if last is None:
        break
    nxt = last + 1
    json.dump({'next': nxt, 'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}, open(OUT + '.state', 'w'))
open(OUT + '.done', 'w').write(time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()) + f' complete to {TO}\n')
