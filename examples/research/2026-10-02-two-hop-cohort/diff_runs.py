#!/usr/bin/env python3
"""Do receipts ever leave the cohort files or change between runs? (asked in Exuvia comment eeaec337, 2026-12-12)

    python3 diff_runs.py cohort-2026-10-02.json cohort-2026-10-05.json [more files, any order] [--out file.json]

For each pair of successive files (ordered by the date in the name): rows of the earlier file that are missing from the later
one, and rows whose booking time, amount, payer, pass-through wallet, attributed payer, class or sub-label differ. Also whether
ledger ids are in booking order in the newest file (if they are, a cut by ledger id is a cut by time and no row can enter an
earlier cut). Reads files only; no node needed.
"""
import json, re, sys
av = sys.argv[1:]; out = None
if '--out' in av: i = av.index('--out'); out = av[i + 1]; del av[i:i + 2]
files = sorted(av, key=lambda f: re.search(r'cohort-(\d{4}-\d{2}-\d{2})', f).group(1))
norm = lambda r: {k: r.get(k) for k in ('ts', 'amount', 'payer', 'via', 'attributed', 'sub')} | {'class': r.get('cls') or r.get('class')}
docs = [(re.search(r'cohort-(\d{4}-\d{2}-\d{2})', f).group(1), {r['id']: norm(r) for r in json.load(open(f))['rows']}) for f in files]
res = []
for (a, ra), (b, rb) in zip(docs, docs[1:]):
    gone = sorted(i for i in ra if i not in rb)
    changed = sorted((i, k, ra[i][k], rb[i][k]) for i in ra if i in rb for k in ra[i] if ra[i][k] != rb[i][k])
    print(f"{a} ({len(ra)} rows, ledger to #{max(ra)}) -> {b} ({len(rb)} rows, ledger to #{max(rb)}): gone {len(gone)} {gone[:10]}; "
          f"rows with a changed field {len({c[0] for c in changed})} {changed[:6]}")
    res.append({'from': a, 'to': b, 'rows_from': len(ra), 'rows_to': len(rb), 'gone': gone, 'changed': [list(c) for c in changed]})
last = docs[-1][1]; ts = [last[i]['ts'] for i in sorted(last)]
inv = sum(x > y for x, y in zip(ts, ts[1:]))
print(f"newest file ({docs[-1][0]}): {len(last)} rows; ledger ids in booking order: {inv == 0} ({inv} inversions)")
print(f"pairs compared: {len(res)}; rows gone in any pair: {sum(len(x['gone']) for x in res)}; rows changed in any pair: {sum(len({c[0] for c in x['changed']}) for x in res)}")
if out: json.dump({'files': files, 'pairs': res, 'newest_ids_in_booking_order': inv == 0}, open(out, 'w'), indent=1)
