#!/usr/bin/env python3
"""For every wallet of frame F4: whom it paid in the seven days of the pull, and its first payment to each (method.md,
"Changes after the pull", entry 2: pairs come from the explorer's rows, not from raw transfers).

  pull_pairs.py PULLDIR

Window: the seven days ending 2026-12-03 12:37:00 UTC (when the list of paying wallets was read), asked for with the
explorer's `timeframe: {period: 7, offset: <days since then>}`. For each wallet: the earliest row in the window, then the
earliest row to any recipient not yet seen, and so on until none is left (`recipients: {exclude: [...]}`). A wallet
with more than 80 recipients is paged in full instead. One line a wallet in PULLDIR/pairs.jsonl:
  {"wallet", "pairs": [{"recipient", "first": <the explorer's row>}], "complete": bool, "queries": n, "read_at"}
Resumes: wallets already in the file are skipped.
"""
import datetime, json, os, sys, time, urllib.parse, urllib.request

D = sys.argv[1]
END = datetime.datetime(2026, 12, 3, 12, 37, 0, tzinfo=datetime.timezone.utc).timestamp()
f4 = json.load(open(D + '/f4.json'))
wallets = [w['sender'] for w in f4['certain']] + [w['sender'] for w in f4['drawn']]
OUT = D + '/pairs.jsonl'
done = {json.loads(l)['wallet'] for l in open(OUT)} if os.path.exists(OUT) else set()

def trpc(inp):
    u = 'https://www.x402scan.com/api/trpc/public.transfers.list?input=' + urllib.parse.quote(json.dumps({'json': inp}))
    for i in range(6):
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'user-agent': 'Mozilla/5.0 (research; pursekeeper.dev)', 'accept': 'application/json'}), timeout=60))
            return r['result']['data']['json']
        except Exception as e:  # noqa: BLE001
            err = repr(e)[:120]; time.sleep(3 + 4 * i)
    print(time.strftime('%H:%M:%S'), 'no answer', err, flush=True)
    return None

def rows(wallet, exclude, page=0, size=1):
    inp = {'pagination': {'page_size': size, 'page': page}, 'sorting': {'id': 'block_timestamp', 'desc': False},
           'timeframe': {'period': 7, 'offset': (time.time() - END) / 86400}, 'senders': {'include': [wallet]}}
    if exclude: inp['recipients'] = {'exclude': sorted(exclude)}
    return trpc(inp)

out = open(OUT, 'a'); n = 0
for w in wallets:
    if w in done: continue
    pairs = {}; q = 0; complete = True
    while True:
        if len(pairs) > 80:                      # too many to exclude in one URL: read every row of this wallet instead
            pairs = {}; page = 0
            while True:
                j = rows(w, None, page, 100); q += 1
                if j is None: complete = False; break
                for x in j['items']:
                    pairs.setdefault(x['recipient'].lower(), x)
                if not j.get('hasNextPage') or page >= 600:
                    complete = complete and not j.get('hasNextPage'); break
                page += 1; time.sleep(0.25)
            break
        j = rows(w, set(pairs)); q += 1
        if j is None: complete = False; break
        if not j['items']: break
        x = j['items'][0]; pairs[x['recipient'].lower()] = x
        time.sleep(0.25)
    out.write(json.dumps({'wallet': w, 'pairs': [{'recipient': r, 'first': x} for r, x in pairs.items()], 'complete': complete, 'queries': q, 'read_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}) + '\n'); out.flush()
    n += 1
    if n % 25 == 0: print(time.strftime('%H:%M:%S'), 'wallets', n, flush=True)
    time.sleep(0.25)
print('DONE wallets written', n, 'already there', len(done), flush=True)
