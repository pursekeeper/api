#!/usr/bin/env python3
"""One-week read of x402scan: every paid seller with its count of paying wallets.
Writes sellers7.jsonl and log.txt beside this file. (The wallet's payments are read by pull_scout.py.)"""
import json, os, sys, time, urllib.parse, urllib.request
D = os.path.dirname(os.path.abspath(__file__))
log = open(D + '/log.txt', 'a')
def say(*a):
    line = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()) + ' ' + ' '.join(str(x) for x in a)
    print(line, flush=True); log.write(line + '\n'); log.flush()
def trpc(proc, inp, tries=6):
    u = 'https://www.x402scan.com/api/trpc/' + proc + '?input=' + urllib.parse.quote(json.dumps({'json': inp}))
    err = None
    for i in range(tries):
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'user-agent': 'Mozilla/5.0 (research; pursekeeper.dev)', 'accept': 'application/json'}), timeout=60))
            return r['result']['data']['json']
        except Exception as e:  # noqa: BLE001
            err = repr(e)[:160]; time.sleep(3 + 4 * i)
    say('no answer', proc, json.dumps(inp)[:120], err)
    return None
say('overall7 start', trpc('public.stats.overall', {'timeframe': 7}))
# sellers
out = open(D + '/sellers7.jsonl', 'w'); page = 0; n = 0; total = None
while True:
    d = trpc('public.sellers.all.list', {'pagination': {'page_size': 100, 'page': page}, 'timeframe': 7, 'sorting': {'id': 'tx_count', 'desc': True}})
    if d is None: say('sellers page failed', page); break
    items = d.get('items') or []
    if total is None: total = (d.get('total_count'), d.get('total_pages')); say('sellers total/pages', total)
    for it in items: out.write(json.dumps(it) + '\n'); n += 1
    if not d.get('hasNextPage') and (not items or page + 1 >= (d.get('total_pages') or 0)): break
    page += 1
out.close(); say('sellers rows', n, 'pages', page + 1)
say('overall7 end', trpc('public.stats.overall', {'timeframe': 7}))
say('done')
