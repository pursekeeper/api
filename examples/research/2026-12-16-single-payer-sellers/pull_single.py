#!/usr/bin/env python3
"""For every seller that sellers7.jsonl shows with exactly one paying wallet in the explorer's last seven days:
who that wallet is. One query a seller (newest payment), three workers. Resumes. Writes single-payers.jsonl."""
import json, os, time, threading, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
D = os.path.dirname(os.path.abspath(__file__))
OUT = D + '/single-payers.jsonl'
sel = [json.loads(l) for l in open(D + '/sellers7.jsonl')]
ones = [s['recipient'] for s in sel if s['unique_buyers'] == 1]
done = {json.loads(l)['recipient'] for l in open(OUT)} if os.path.exists(OUT) else set()
todo = [r for r in ones if r not in done]
lock = threading.Lock(); out = open(OUT, 'a'); n = [0]
def trpc(inp):
    u = 'https://www.x402scan.com/api/trpc/public.transfers.list?input=' + urllib.parse.quote(json.dumps({'json': inp}))
    err = None
    for i in range(5):
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'user-agent': 'Mozilla/5.0 (research; pursekeeper.dev)', 'accept': 'application/json'}), timeout=60))
            return r['result']['data']['json'], None
        except Exception as e:  # noqa: BLE001
            err = repr(e)[:120]; time.sleep(2 + 3 * i)
    return None, err
def one(rec):
    d, err = trpc({'pagination': {'page_size': 1, 'page': 0}, 'timeframe': 7, 'sorting': {'id': 'block_timestamp', 'desc': True}, 'recipients': {'include': [rec]}})
    row = {'recipient': rec, 'err': err}
    if d and d.get('items'):
        it = d['items'][0]
        row.update(sender=it['sender'], transaction_from=it['transaction_from'], facilitator_id=it['facilitator_id'], chain=it['chain'], amount=it['amount'], block_timestamp=it['block_timestamp'])
    elif d is not None:
        row['empty'] = True
    with lock:
        out.write(json.dumps(row) + '\n'); out.flush(); n[0] += 1
        if n[0] % 250 == 0: print(time.strftime('%H:%M:%S'), n[0], 'of', len(todo), flush=True)
print(time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'single-payer sellers', len(ones), 'to do', len(todo), flush=True)
with ThreadPoolExecutor(3) as ex: list(ex.map(one, todo))
print(time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'done', n[0], flush=True)
