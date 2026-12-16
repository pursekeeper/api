#!/usr/bin/env python3
"""Every payment by the settled.tools test wallet in the explorer's last seven days (paged on hasNextPage)."""
import json, os, time, urllib.parse, urllib.request
D = os.path.dirname(os.path.abspath(__file__))
S = '0xa1d1c0cf717402ff3651aa4873ccf96410b01978'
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
out = open(D + '/scout7.jsonl', 'w'); page = 0; n = 0
while True:
    d = trpc('public.transfers.list', {'pagination': {'page_size': 100, 'page': page}, 'timeframe': 7, 'sorting': {'id': 'block_timestamp', 'desc': True}, 'senders': {'include': [S]}})
    if d is None: say('scout page failed', page); break
    items = d.get('items') or []
    for it in items: out.write(json.dumps(it) + '\n'); n += 1
    if not items or not d.get('hasNextPage'): break
    page += 1
    if page > 200: say('stopped at 200 pages'); break
out.close(); say('scout rows', n, 'pages', page + 1)
