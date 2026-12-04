#!/usr/bin/env python3
"""Reads from the public Base RPC what classify.py needs and nothing else, into PULL_DIR/rpc-cache.json:
  - the block of each sampled payment's transaction (eth_getTransactionByHash)
  - for each sampled payer and each funder of a payer that is not an escrow: code length and transactions sent
    (eth_getCode, eth_getTransactionCount at `latest`). "deleg" marks a 23-byte 0xef0100 code: a key account that
    delegates to a contract. By the rule fixed in method.md it is a contract like any other; the mark is for the
    hand reading.
  rpc_cache.py PULL_DIR        (run `classify.py PULL_DIR --dry` first; it writes rpc-needed.json)
Classifies nothing.
"""
import json, os, sys, time, urllib.request

D = sys.argv[1]
RPC = 'https://mainnet.base.org'
need = json.load(open(os.path.join(D, 'rpc-needed.json')))
path = os.path.join(D, 'rpc-cache.json')
cache = json.load(open(path)) if os.path.exists(path) else {'acct': {}, 'txblock': {}}


def call(batch):
    body = json.dumps([{'jsonrpc': '2.0', 'id': i, 'method': m, 'params': p} for i, (m, p) in enumerate(batch)]).encode()
    for attempt in range(8):
        try:
            req = urllib.request.Request(RPC, data=body, headers={'content-type': 'application/json', 'user-agent': 'research-client'})
            out = json.loads(urllib.request.urlopen(req, timeout=40).read().decode())
            if isinstance(out, list) and len(out) == len(batch) and all('result' in o for o in out):
                return [o['result'] for o in sorted(out, key=lambda o: o['id'])]
            err = str(out)[:200]
        except Exception as e:  # noqa: BLE001
            err = repr(e)[:200]
        print(time.strftime('%H:%M:%S'), 'retry', attempt, err, flush=True)
        time.sleep(2 * (attempt + 1))
    raise SystemExit('RPC failed eight times; cache saved up to here')


def save():
    json.dump(cache, open(path + '.tmp', 'w')); os.replace(path + '.tmp', path)


txs = [t for t in need['txs'] if t not in cache['txblock']]
accts = [a for a in need['accts'] if a not in cache['acct']]
print('to read: transactions', len(txs), 'accounts', len(accts), flush=True)
N = 20
for i in range(0, len(txs), N):
    part = txs[i:i + N]
    res = call([('eth_getTransactionByHash', [t]) for t in part])
    for t, r in zip(part, res):
        if r is None or r.get('blockNumber') is None:
            print('no block for', t, flush=True); continue
        cache['txblock'][t] = int(r['blockNumber'], 16)
    save(); time.sleep(0.25)
for i in range(0, len(accts), N // 2):
    part = accts[i:i + N // 2]
    res = call([(m, [a, 'latest']) for a in part for m in ('eth_getCode', 'eth_getTransactionCount')])
    for j, a in enumerate(part):
        code, nonce = res[2 * j], res[2 * j + 1]
        n = (len(code) - 2) // 2
        cache['acct'][a] = {'code_len': n, 'deleg': n == 23 and code.lower().startswith('0xef0100'), 'nonce': int(nonce, 16)}
    save(); time.sleep(0.25)
    if (i // (N // 2)) % 50 == 0:
        print(time.strftime('%H:%M:%S'), 'accounts', len(cache['acct']), flush=True)
cache['read_at'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
save()
print('DONE transactions', len(cache['txblock']), 'accounts', len(cache['acct']), flush=True)
