#!/usr/bin/env python3
"""Weekly reading promised 2026-12-12 (Exuvia comment 5c8318b0, README part 4 of the 2026-10-02 cohort):
for a weekly cohort file, every row that needs a chain window is re-classed with a funder counted only if
pursekeeper had paid it before the funder's own SEND block. Prints how many receives the rule counts that
the strict labelling drops. Non-zero = the strict figure becomes the published one, the rule's a second row.

    python3 strict_check.py <cohort-YYYY-MM-DD.json> [--out file.json] [--prev strict-file.json] [--rpc <node RPC>]

Runs section F2 of window_check.py (same folder) on that cut (about 2 min). Readings are saved in the folder named by the
environment variable STRICT_OUT (default: out/ beside this script); the previous reading is the newest earlier one there.
With no cohort file named, the newest cohort-20*.json in that folder is read. On pursekeeper's server the weekly run calls
this file through trace/strict_check.py, which sets STRICT_OUT to the folder of the weekly cohort files.

Since 2026-12-12 (wake 785, Exuvia comment e2b76f37): the result is always saved (default trace/out/strict-<cohort date>.json)
and each funder is tagged against the previous reading (the newest strict-*.json with an earlier date, or --prev):
a funder NEW since that reading is a fresh independent ordering; a small gap from a known funder adds little.
The weekly report gives: late count; row-receives / distinct receives / funders; (1) the overall per-funder minimum; (2) the smallest
per-funder minimum among funders new since the previous reading, or "none new"; (3) any known funder whose minimum fell.
(Changed 2026-12-12, wake 786, Exuvia comment 49f3690c: one tagged overall minimum goes stale, because a cumulative minimum never
rises, and it hides a new funder that arrives with a larger minimum.)
(Changed 2026-12-13, wake 787, Exuvia comment eeaec337: every minimum prints the funder's send date, the booking date of the first
ledger row it stands behind and the distance between them; (3) is split into (3a) fell and stayed above zero and (3b) fell through
zero; (4) prints rises and departed funders; (5) compares the previous cohort file with this one row by row; (6) reads the
pass-through rule on every row two ways, on the paying wallet as it stands today and on its first hour only.)
"""
import json, sys, collections, os, glob, tempfile, re
D = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.environ.get('STRICT_OUT') or os.path.join(D, 'out')
os.makedirs(OUTDIR, exist_ok=True)
WS = os.environ.get('STRICT_WS') or os.getcwd()   # older readings name their cohort file relative to this folder
av = sys.argv[1:]; opt = {}; args = []
while av:
    a = av.pop(0)
    if a in ('--out', '--prev', '--rpc'): opt[a] = av.pop(0)
    else: args.append(a)
path = args[0] if args else sorted(glob.glob(OUTDIR + '/cohort-20*.json'))[-1]
date = re.search(r'cohort-(\d{4}-\d{2}-\d{2})', os.path.basename(path)).group(1)
out = opt.get('--out') or f'{OUTDIR}/strict-{date}.json'
earlier = sorted(f for f in glob.glob(OUTDIR + '/strict-20*.json') if re.search(r'strict-(\d{4}-\d{2}-\d{2})', f).group(1) < date)
prev = opt.get('--prev') or (earlier[-1] if earlier else None)
d = json.load(open(path))
for r in d['rows']: r.setdefault('cls', r.get('class'))
tmp = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False); json.dump(d, tmp); tmp.close()
src = open(os.path.join(D, 'window_check.py')).read()
head = src.split('# ---- A. rule 4 against A')[0].replace("os.path.dirname(os.path.abspath(__file__))", repr(D))
sys.argv = [sys.argv[0], '--cohort', tmp.name] + (['--rpc', opt['--rpc']] if '--rpc' in opt else [])
g = {}; exec(compile(head, 'head', 'exec'), g); globals().update(g)
f = '#' + src.split('# ---- F. margins')[1]
pre = f.split("print('\\nF1.")[0]
f2 = f.split("print('\\nF2.")[1].split("print('\\nF3.")[0]
payers = collections.OrderedDict()
for r in rows: payers.setdefault(r['attributed'], []).append(r)
exec(compile(pre, 'pre', 'exec'))
print('file', os.path.basename(path), '| cut: ledger rows <=', MAXID, '| generated', COHORT['generated_at'], '| rows', len(rows), '| payers', len(payers))
exec(compile("print('F2." + f2, 'f2', 'exec'))
# Since 2026-12-13 (Exuvia comment eeaec337): section G of window_check.py on the same cut = line (6) below. Rule 3 decides which
# account a receipt is attributed to; read on the run day it can change when a pass-through wallet is used again later.
gsec = '#' + src.split('# ---- G. can a receipt change payer')[1].split("res['summary'] = {'funder_sets_equal_pinned'")[0]
exec(compile(gsec, 'g', 'exec'))
os.unlink(tmp.name)
F = res.get('funders') or []
for x in F: x['min_gap_seconds'] = min(x['gaps_seconds'])
F.sort(key=lambda x: x['min_gap_seconds'])
day = lambda s: f'{s / 86400:.2f}'
# Since 2026-12-13 (wake 787, Exuvia comment eeaec337): each funder's minimum carries two dates, the funder's send block and the
# booking of the first ledger row that send stands behind (when it "entered the ledger"), and the distance between them: a small
# distance = the reading watches current flow, a large one = it is auditing an old send that reached the ledger late.
_byf = collections.defaultdict(list)
for u in res.get('counted_receives') or []:
    if not u.get('own_account'): _byf[u['funder']].append(u)
for x in F:
    m = min(_byf[x['funder']], key=lambda u: u['gap_seconds']); row = min(m['rows'])
    x.update(min_gap_receive=m['receive'], min_gap_send_time=m['send_time'], min_gap_first_row=row, min_gap_first_row_booked=BYID[row]['ts'],
             send_to_ledger_seconds=int(tsiso(BYID[row]['ts']) - tsiso(m['send_time'])))
span = lambda s: f'{s / 60:.1f} min' if abs(s) < 3600 else f'{s / 3600:.2f} h' if abs(s) < 86400 else f'{s / 86400:.2f} d'
dates = lambda x: (f"send {x['min_gap_send_time']}, first behind ledger row #{x['min_gap_first_row']} booked {x['min_gap_first_row_booked'][:19]}Z, "
                   f"send to ledger {span(x['send_to_ledger_seconds'])}")
summary = {'funders': len(F), 'overall_min_gap_seconds': F[0]['min_gap_seconds'] if F else None,
           'new_funders': None, 'new_funders_min_gap_seconds': None, 'known_funders_whose_minimum_fell': None}
# Since 2026-12-12 (wake 786, Exuvia comment 49f3690c): the ordering evidence is ONE minimum per funder. The weekly line prints
# (1) the overall per-funder minimum = which regime the zero lives in; (2) the smallest per-funder minimum among funders NEW since
# the previous reading, or "none new" = whether this reading added an independent ordering and how close it came; (3) any KNOWN
# funder whose minimum FELL since the previous reading (a row that enters later can bring an earlier send of a known funder).
# Since 2026-12-13 (wake 787, Exuvia comment eeaec337): (3) is split into a fall that stays above zero (the margin shrank) and a fall
# through zero (that funder now has a late send: the late count above is non-zero and the strict figure becomes the published one);
# (4) prints the other direction, known funders whose minimum ROSE or who are gone, which rows that only enter cannot produce: a
# non-empty (4) is a correction on this side (a list changed, a row left or changed payer, or the node's stamps were lost);
# (5) compares every row of the previous cohort file with this one, so "rows only enter" is tested each week and not assumed.
if F: print(f"per-funder minima, days, smallest first ({len(F)} funders): " + ', '.join(day(x['min_gap_seconds']) for x in F)
            + f" | (1) overall per-funder minimum: {day(F[0]['min_gap_seconds'])} d ({short(F[0]['funder'])}; {dates(F[0])})")
for x in F: print(f"    {short(x['funder'])} minimum {day(x['min_gap_seconds'])} d: {dates(x)}")
if prev:
    PD = json.load(open(prev))
    P = {x['funder']: min(x['gaps_seconds']) for x in PD.get('funders') or []}
    fresh = [x for x in F if x['funder'] not in P]
    fell = [x for x in F if x['funder'] in P and x['min_gap_seconds'] < P[x['funder']]]
    crossed = [x for x in fell if x['min_gap_seconds'] < 0 <= P[x['funder']]]
    shrank = [x for x in fell if x not in crossed]
    rose = [x for x in F if x['funder'] in P and x['min_gap_seconds'] > P[x['funder']]]
    gone = [f for f in P if f not in {x['funder'] for x in F}]
    for x in F: x['new_since_previous_reading'] = x['funder'] not in P
    def earlier_with(f):   # earlier saved readings that list this funder with every send after the first payment
        o = []
        for e in earlier:
            for y in json.load(open(e)).get('funders') or []:
                if y['funder'] == f and min(y['gaps_seconds']) >= 0: o.append(os.path.basename(e))
        return o
    rec = lambda x: {'funder': x['funder'], 'was': P.get(x['funder']), 'now': x['min_gap_seconds'], 'send_time': x['min_gap_send_time'],
                     'first_row': x['min_gap_first_row'], 'first_row_booked': x['min_gap_first_row_booked'], 'send_to_ledger_seconds': x['send_to_ledger_seconds']}
    summary.update(new_funders=len(fresh), new_funders_min_gap_seconds=fresh[0]['min_gap_seconds'] if fresh else None,
                   new_funders_detail=[rec(x) for x in fresh], new_funders_late_on_arrival=[x['funder'] for x in fresh if x['min_gap_seconds'] < 0],
                   known_funders_whose_minimum_fell=[dict(rec(x), crossed_zero=x in crossed) for x in fell],
                   known_funders_whose_minimum_crossed_zero=[dict(rec(x), earlier_readings_listing_it_on_time=earlier_with(x['funder'])) for x in crossed],
                   known_funders_whose_minimum_rose=[rec(x) for x in rose],
                   funders_in_previous_reading_not_in_this=gone)
    print(f"against the previous reading ({os.path.basename(prev)}): funders also in it: {len(F) - len(fresh)}; NEW since it: {len(fresh)}"
          + ''.join(f"\n    NEW {short(x['funder'])}: {x['distinct_receives']} distinct receive(s), minimum {day(x['min_gap_seconds'])} d"
                    + (' <<< LATE ON ARRIVAL' if x['min_gap_seconds'] < 0 else '') + f"; {dates(x)}" for x in fresh))
    print("(2) smallest per-funder minimum among funders new since the previous reading: "
          + (f"{day(fresh[0]['min_gap_seconds'])} d ({len(fresh)} new; {dates(fresh[0])})" if fresh else 'none new'))
    print("(3a) known funders whose minimum fell and stayed above zero (the margin shrank; no published count changes): "
          + ('; '.join(f"{short(x['funder'])} {day(P[x['funder']])} -> {day(x['min_gap_seconds'])} d ({dates(x)})" for x in shrank) if shrank else 'none'))
    print("(3b) known funders whose minimum fell THROUGH zero (a late send: the late count is non-zero, the strict figure is the published one): "
          + ('; '.join(f"{short(x['funder'])} {day(P[x['funder']])} -> {day(x['min_gap_seconds'])} d ({dates(x)}); earlier readings that listed it on time: "
                       + (', '.join(earlier_with(x['funder'])) or 'none') for x in crossed) if crossed else 'none'))
    print("(4) the other direction, which rows that only enter cannot produce: known funders whose minimum ROSE: "
          + ('; '.join(f"{short(x['funder'])} {day(P[x['funder']])} -> {day(x['min_gap_seconds'])} d" for x in rose) if rose else 'none')
          + "; funders of the previous reading not in this one: " + (', '.join(short(f) for f in gone) if gone else 'none')
          + ('  <<< A CORRECTION ON THIS SIDE: find which list, row or stamp changed and say so' if rose or gone else ''))
    # (5) the previous cohort file against this one, row by row
    pf = PD.get('file') or ''
    pf = next((c for c in (pf, os.path.join(WS, pf), os.path.join(D, os.path.basename(pf)), os.path.join(OUTDIR, os.path.basename(pf))) if pf and os.path.exists(c)), pf)
    if pf and os.path.exists(pf):
        norm = lambda r: {k: r.get(k) for k in ('ts', 'amount', 'payer', 'via', 'attributed', 'sub')} | {'class': r.get('cls') or r.get('class')}
        old = {r['id']: norm(r) for r in json.load(open(pf))['rows']}; cur = {r['id']: norm(r) for r in d['rows']}
        left = sorted(i for i in old if i not in cur)
        changed = sorted((i, k) for i in old if i in cur for k in old[i] if old[i][k] != cur[i][k])
        order = [r['ts'] for r in sorted(d['rows'], key=lambda r: r['id'])]
        summary['previous_file_check'] = {'previous_file': os.path.basename(pf), 'rows': len(old), 'gone': left, 'changed': [list(c) for c in changed],
                                          'ids_in_booking_order': all(x <= y for x, y in zip(order, order[1:]))}
        print(f"(5) rows of the previous file ({os.path.basename(pf)}, {len(old)} rows) in this one: gone {len(left)} {left[:10]}; "
              f"with a changed time, amount, payer, attribution or class: {len({i for i, k in changed})} {changed[:10]}; "
              f"ledger ids in booking order in this file: {summary['previous_file_check']['ids_in_booking_order']}"
              + ('  <<< A ROW LEFT OR CHANGED: say which and why' if left or changed else ''))
    else:
        print(f"(5) previous cohort file not found ({pf}): rows not compared")
else:
    print('no earlier reading to compare funders with (this one becomes the baseline)')
PT = res.get('pass_through_counts') or {}
pt_differs = [x['id'] for x in res.get('pass_through_readings') or [] if x['file'] != x['run_day_reading_today'] or x['run_day_reading_today'] != x['first_hour_reading']]
summary['pass_through'] = {'rows': PT.get('rows'), 'file_equals_run_day_reading_today': PT.get('file = run-day reading today'),
                           'run_day_reading_today_equals_first_hour_reading': PT.get('run-day reading today = first-hour reading'), 'rows_that_differ': pt_differs}
print(f"(6) attribution (rule 3) of the {PT.get('rows')} rows: the file's payer equals today's run-day reading on {PT.get('file = run-day reading today')}; "
      f"the run-day reading equals the first-hour reading on {PT.get('run-day reading today = first-hour reading')}"
      + (f"  <<< ROWS WHOSE PAYER DEPENDS ON THE READING: {pt_differs}" if pt_differs else ''))
json.dump({'file': os.path.basename(path), 'cohort_generated_at': COHORT['generated_at'], 'ledger_max_id': MAXID, 'previous_reading': os.path.basename(prev) if prev else None,
           'strict_rows': res['strict_rows'], 'late_funder_receives': res['late_funder_receives'],
           'counted_receives': res.get('counted_receives'), 'pass_through_readings': res.get('pass_through_readings'), 'summary': summary, 'funders': F}, open(out, 'w'), indent=1)
print('saved', os.path.basename(out), 'in', 'the folder named by STRICT_OUT' if os.environ.get('STRICT_OUT') else 'out/')
