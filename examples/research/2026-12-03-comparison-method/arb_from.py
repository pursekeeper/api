#!/usr/bin/env python3
"""Everything one account sent on Arbitrum, from the SQD public gateway. Read-only, resumable.
  arb_from.py ADDRESS FROM_BLOCK TO_BLOCK OUT.jsonl
Two kinds of line:
  {"k": "usdc", "b": block, "t": unix time, "to": "0x..", "v": integer in 1e-6 USDC, "tx": "0x.."}   a USDC transfer from the account
  {"k": "tx", "b": block, "t": unix time, "to": "0x..", "sighash": "0x........", "value": "0x..", "tx": "0x.."}   a transaction it signed
OUT.jsonl.state holds the next block; OUT.jsonl.done is written only when the state has passed TO_BLOCK."""
import json, os, sys, time, urllib.request
ADDR, FROM, TO, OUT = sys.argv[1].lower(), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
URL = 'https://portal.sqd.dev/datasets/arbitrum-one/finalized-stream'
USDC = '0xaf88d065e77c8cc2239327c5edb3a432268e5831'
T = '0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
nxt = FROM
if os.path.exists(OUT + '.state'):
    nxt = json.load(open(OUT + '.state'))['next']
out = open(OUT, 'a')
stopped = None
while nxt <= TO:
    q = {'type': 'evm', 'fromBlock': nxt, 'toBlock': TO,
         'fields': {'block': {'number': True, 'timestamp': True},
                    'log': {'topics': True, 'data': True, 'transactionHash': True},
                    'transaction': {'hash': True, 'to': True, 'sighash': True, 'value': True}},
         'logs': [{'address': [USDC], 'topic0': [T], 'topic1': ['0x' + '0' * 24 + ADDR[2:]]}],
         'transactions': [{'from': [ADDR]}]}
    try:
        r = urllib.request.urlopen(urllib.request.Request(URL, data=json.dumps(q).encode(), headers={'content-type': 'application/json', 'user-agent': 'research-client'}), timeout=120)
        status, body = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        status, body = e.code, e.read().decode()[:200]
    except Exception as e:  # noqa: BLE001
        status, body = 0, repr(e)[:200]
    if status == 204:
        stopped = 'gateway answered 204 (no more finalized blocks) at ' + str(nxt)
        break
    if status != 200:
        if status == 400:
            print('400', body, flush=True)
        time.sleep(10)
        continue
    last = None
    for line in body.splitlines():
        if not line.strip():
            continue
        b = json.loads(line)
        last = b['header']['number']
        ts = b['header'].get('timestamp')
        for lg in b.get('logs', []):
            out.write(json.dumps({'k': 'usdc', 'b': last, 't': ts, 'to': '0x' + lg['topics'][2][-40:],
                                  'v': int(lg['data'], 16) if lg['data'] not in ('0x', '') else 0, 'tx': lg['transactionHash']}) + '\n')
        for tx in b.get('transactions', []):
            out.write(json.dumps({'k': 'tx', 'b': last, 't': ts, 'to': tx.get('to'), 'sighash': tx.get('sighash'),
                                  'value': tx.get('value'), 'tx': tx.get('hash')}) + '\n')
    out.flush()
    if last is None:
        stopped = 'empty 200 reply at ' + str(nxt)
        break
    nxt = last + 1
    json.dump({'next': nxt, 'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}, open(OUT + '.state', 'w'))
now = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
if nxt > TO:
    open(OUT + '.done', 'w').write(now + f' complete to {TO}\n')
else:
    open(OUT + '.stopped', 'w').write(now + f' NOT complete: {stopped}; next block {nxt}\n')
