#!/usr/bin/env python3
"""Frames F1, F2 and F3 of method.md from x402scan's public query routes. Read-only.

  pull_census.py OUTDIR

Writes OUTDIR/overall.json, buyers.jsonl, sellers.jsonl, bazaar.jsonl, facilitators.json, sample.jsonl and pull-log.txt.
The sample: page numbers drawn without replacement by random.Random(20261203) from the pages that exist at pull time,
one row per page at an index drawn by the same generator (method.md, F3).
"""
import json, os, random, sys, time, urllib.parse, urllib.request

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) research-client', 'Accept': 'application/json'}
LOG = open(os.path.join(OUT, 'pull-log.txt'), 'a')


def log(*a):
    line = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()) + ' ' + ' '.join(str(x) for x in a)
    LOG.write(line + '\n'); LOG.flush(); print(line, flush=True)


def trpc(proc, inp, tries=3):
    u = 'https://www.x402scan.com/api/trpc/' + proc + '?input=' + urllib.parse.quote(json.dumps({'json': inp}))
    for i in range(tries):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60)
            return json.loads(r.read())['result']['data']['json']
        except Exception as e:  # noqa: BLE001
            log('retry', proc, inp.get('pagination'), repr(e)[:120]); time.sleep(2 + 3 * i)
    return None


def all_pages(proc, name, sort_id, tf=7):
    path = os.path.join(OUT, name + '.jsonl')
    n = 0; page = 0; total = None
    with open(path, 'w') as f:
        while True:
            d = trpc(proc, {'pagination': {'page_size': 100, 'page': page}, 'timeframe': tf, 'sorting': {'id': sort_id, 'desc': True}})
            if d is None:
                log('FAILED page', proc, tf, page); break
            if total is None:
                total = (d.get('total_count'), d.get('total_pages')); log(proc, tf, 'total_count/pages', total)
            for it in d['items']:
                f.write(json.dumps(it) + '\n'); n += 1
            if not d.get('hasNextPage'):
                break
            page += 1; time.sleep(0.15)
    log(proc, tf, 'rows written', n, 'pages', page + 1)
    return n


t0 = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
overall = {tf: trpc('public.stats.overall', {'timeframe': tf}) for tf in (1, 7, 30)}
json.dump({'read_at': t0, 'overall': overall}, open(os.path.join(OUT, 'overall.json'), 'w'), indent=1)
log('overall7', overall[7])
json.dump(trpc('public.facilitators.list', {'pagination': {'page_size': 100, 'page': 0}, 'timeframe': 7, 'sorting': {'id': 'tx_count', 'desc': True}}),
          open(os.path.join(OUT, 'facilitators.json'), 'w'), indent=1)

# F3 first: the window rolls, so the sample is taken closest to the totals it is scaled by.
total_tx = overall[7]['total_transactions']
pages = total_tx // 100            # full pages only; the last partial page is left out (under 100 rows of two million)
rng = random.Random(20261203)
order = rng.sample(range(pages), 900)   # 600 wanted, 300 spare for failed pages
got = 0
with open(os.path.join(OUT, 'sample.jsonl'), 'w') as f:
    for pg in order:
        if got >= 600:
            break
        idx = rng.randrange(100)
        d = trpc('public.transfers.list', {'pagination': {'page_size': 100, 'page': pg}, 'timeframe': 7, 'sorting': {'id': 'block_timestamp', 'desc': True}})
        if d is None or len(d.get('items', [])) <= idx:
            log('sample page failed or short', pg, None if d is None else len(d.get('items', []))); continue
        row = d['items'][idx]; row['_page'] = pg; row['_idx'] = idx; row['_requested_at'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        f.write(json.dumps(row) + '\n'); f.flush(); got += 1
        time.sleep(0.1)
log('sample rows', got, 'of pages', pages, 'total_tx at start', total_tx)

all_pages('public.buyers.all.list', 'buyers', 'tx_count')
all_pages('public.sellers.all.list', 'sellers', 'tx_count')
all_pages('public.sellers.bazaar.list', 'bazaar', 'tx_count')
all_pages('public.sellers.all.list', 'sellers30', 'tx_count', 30)
all_pages('public.buyers.all.list', 'buyers30', 'tx_count', 30)
overall_end = trpc('public.stats.overall', {'timeframe': 7})
log('overall7 at end', overall_end)
json.dump({'read_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'overall7': overall_end}, open(os.path.join(OUT, 'overall-end.json'), 'w'), indent=1)
log('done')
