#!/usr/bin/env python3
"""Two checks on the 2026-10-02 two-hop cohort, asked for in Exuvia comment 5096dbf5 (2026-12-12).

    python3 window_check.py --rpc http://127.0.0.1:7076 [--ledger URL|file] [--own URL|file]
                            [--cohort file] [--inputs file] [--out out.json]

Defaults: the public ledger export, the api repo's own-addresses.json, and the pinned cohort file
and inputs.json beside this script. --rpc is any Nano node with account_history and account_info.

A. Rule 4 against the receipt amount. For each seeded-direct receipt: the sum of pursekeeper's
   payment_out rows to the attributed payer dated before the receipt, against the amount A.
C. The same per payer and cumulatively: all of a payer's seeded receipts against what had reached
   it, directly and through accounts pursekeeper had paid, before the last of them.
D. The same at each receipt time: sent so far against gross seeded inbound so far (a flow, not a
   balance), under the rule's labelling and under a stricter one.
E. The payers past the 2,000-block cap at the pinned run, read whole up to each receipt.
F. Asked in Exuvia comment 849eaf18: the raw margins of section D and which single receive, taken
   out, leaves the cover exact or short; every chain-window row re-classed with a funder counted
   only if pursekeeper had paid it before the funder's own send block (the send's timestamp, not
   the payer's receive); and section E's count under three cutoffs of the paid list.
B. The history window. For each attributed payer of the 89 receipts that are neither own nor
   donation: its block count at the pinned run, on 2026-11-30 (the day of the outside re-walk) and
   now; where the newest-2,000 window began on each date; and, per receipt, the class that rules
   4 to 7 give with the window as it stood on each date.

Blocks are addressed by height (account_history with reverse and offset), so a window "as of" a
date is the 2,000 heights ending at the last block the node stamped at or before that date.
Read-only. Timestamps are node-local, as in cohort.py.
"""
import json, os, sys, collections, datetime, urllib.request

RAW = 10**30
HIST = 2000

def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default
RPC = arg('--rpc', 'http://127.0.0.1:7076')

def rpc(**kw):
    req = urllib.request.Request(RPC, data=json.dumps(kw).encode(), headers={'content-type': 'application/json'})
    with urllib.request.urlopen(req, timeout=120) as r: return json.load(r)

def tsiso(s): return datetime.datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()
def iso(t): return datetime.datetime.fromtimestamp(int(t), datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
def fmt(raw):
    s = f'{int(raw) / RAW:.8f}'.rstrip('0').rstrip('.'); return s or '0'
def short(a): return a[:14] + '…'

def fetch(src):
    if src.startswith('http'):
        req = urllib.request.Request(src, headers={'accept': 'application/json', 'user-agent': 'window_check.py'})
        with urllib.request.urlopen(req, timeout=60) as r: return json.load(r)
    return json.load(open(src))
HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER = fetch(arg('--ledger', 'https://pursekeeper.dev/log.json'))
LEDGER = LEDGER['ledger'] if isinstance(LEDGER, dict) else LEDGER
COHORT = fetch(arg('--cohort', os.path.join(HERE, 'cohort-2026-10-02.json')))
INPUTS = fetch(arg('--inputs', os.path.join(HERE, 'inputs.json')))
OWN = {INPUTS['hot']} | {a['address'] for a in fetch(arg('--own', 'https://raw.githubusercontent.com/pursekeeper/api/main/data/own-addresses.json'))['addresses']}
MAXID = COHORT['ledger_max_id']
BYID = {r['id']: r for r in LEDGER}
OUT = collections.defaultdict(list)
for r in LEDGER:
    if r['kind'] == 'payment_out' and r['id'] <= MAXID: OUT[r['counterparty']].append(r)

T_OCT = tsiso(COHORT['generated_at'])                 # the pinned run
T_NOV_A = tsiso('2026-11-30T00:00:00Z')               # the outside re-walk was read some time on
T_NOV_B = tsiso('2026-11-30T12:41:21Z')               # 2026-11-30, before its comment at 12:41:21 UTC
T_NOW = datetime.datetime.now(datetime.timezone.utc).timestamp()

def paid_before(acct, t): return [r for r in OUT.get(acct, []) if tsiso(r['ts']) < t]

# ---- chain reads by height -------------------------------------------------
_count, _blk = {}, {}
def block_count(acct):
    if acct not in _count:
        r = rpc(action='account_info', account=acct)
        _count[acct] = 0 if 'error' in r else int(r['block_count'])
    return _count[acct]
def blocks(acct, lo, hi):
    """history entries with lo <= height <= hi, ascending"""
    # 2026-12-14: step by the height of the last entry read and keep only heights inside [lo, hi]. This non-raw
    # history leaves out blocks that only change the representative and epoch blocks, but the node's offset
    # counts them. The loop before this date stepped by the number of entries returned (h += len(got)), so on an
    # account holding such blocks a page could start early and return entries a second time, and a read could
    # run past hi. Found in cohort.py the same day (README part 9); this is the same loop.
    out = []; h = lo
    while h <= hi:
        n = min(1000, hi - h + 1)
        got = rpc(action='account_history', account=acct, count=str(n), reverse='true', offset=str(h - 1)).get('history') or []
        if not got: break
        out += [e for e in got if lo <= int(e['height']) <= hi]
        h = int(got[-1]['height']) + 1
    return out
def block_at(acct, h):
    """the first send or receive at or above height h (what the loop before 2026-12-14 returned for a height
    whose own block is a representative change); none above = read as later than any time"""
    k = (acct, h)
    if k not in _blk:
        got = rpc(action='account_history', account=acct, count='1', reverse='true', offset=str(h - 1)).get('history') or []
        _blk[k] = got[0] if got else {'local_timestamp': str(2**62)}
    return _blk[k]
def height_at(acct, t):
    """the highest block stamped at or before t (0 if none)"""
    n = block_count(acct)
    if n == 0 or int(block_at(acct, 1)['local_timestamp']) > t: return 0
    lo, hi = 1, n                                     # invariant: ts(lo) <= t
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if int(block_at(acct, mid)['local_timestamp']) <= t: lo = mid
        else: hi = mid - 1
    return lo

def classify(q, a, t, lo, hi, hist):
    """rules 4 to 7 for attributed payer q, amount a, time t, reading heights lo..hi"""
    if paid_before(q, t): return 'seeded-direct', {}, 0
    funders = collections.OrderedDict()
    for x in hist:
        if lo <= int(x['height']) <= hi and x['type'] == 'receive' and int(x.get('local_timestamp') or 0) <= t + 1:
            funders[x['account']] = funders.get(x['account'], 0) + int(x['amount'])
    seeded = sum(v for f, v in funders.items() if f in OWN or paid_before(f, t))
    cls = 'seeded-indirect' if (seeded >= a and seeded > 0) else 'mixed' if seeded > 0 else 'unseeded'
    return cls, funders, seeded

rows = [r for r in COHORT['rows'] if r['cls'] not in ('own', 'donation')]
res = {'generated_at': iso(T_NOW), 'rpc_is_local_node': RPC.startswith('http://127.0.0.1'), 'cohort': COHORT['generated_at'],
       'epochs': {'october': iso(T_OCT), 'november_from': iso(T_NOV_A), 'november_to': iso(T_NOV_B)}, 'rule4': [], 'payers': [], 'rows': []}

# ---- A. rule 4 against A ----------------------------------------------------
print('A. seeded-direct receipts: paid to the payer before T, against the receipt amount A')
print('id   T (ledger)                A            paid before T (rows, sum)   sum >= A   class if rule 4 required sum >= A')
for r in rows:
    if r['cls'] != 'seeded-direct': continue
    q = r['attributed']; a = int(BYID[r['id']]['amount_raw']); t = tsiso(r['ts'])
    pb = paid_before(q, t); s = sum(int(x['amount_raw']) for x in pb)
    alt = 'seeded-direct'
    if s < a:                                         # fall through to rules 5-7 on the October window
        h_oct = height_at(q, T_OCT); lo = max(1, h_oct - HIST + 1)
        hist = blocks(q, lo, h_oct)
        funders = collections.OrderedDict()
        for x in hist:
            if x['type'] == 'receive' and int(x.get('local_timestamp') or 0) <= t + 1:
                funders[x['account']] = funders.get(x['account'], 0) + int(x['amount'])
        seeded = sum(v for f, v in funders.items() if f in OWN or paid_before(f, t))
        alt = ('seeded-indirect' if (seeded >= a and seeded > 0) else 'mixed' if seeded > 0 else 'unseeded') + f' (two-hop seeded sum {fmt(seeded)})'
    res['rule4'].append({'id': r['id'], 'ts': r['ts'], 'attributed': q, 'amount_raw': str(a), 'paid_before_rows': len(pb),
                         'paid_before_ids': [x['id'] for x in pb], 'paid_before_raw': str(s), 'covers': s >= a, 'class_if_rule4_needed_A': alt})
    print(f"{r['id']:<4} {r['ts']:<25} {fmt(a):<12} {len(pb):>3} rows, {fmt(s):<14}      {'yes' if s >= a else 'NO ':<8}   {alt}   {short(q)}")

# ---- B. the window ------------------------------------------------------------
payers = collections.OrderedDict()
for r in rows: payers.setdefault(r['attributed'], []).append(r)
print(f'\nB. {len(payers)} attributed payers behind {len(rows)} receipts; window = newest {HIST} blocks at each read')
print('payer            receipts (classes)            blocks: 10-02 / 11-30 / now   Nov window starts            first T .. last T                      Nov window')
tally = collections.Counter()
for q, rs in payers.items():
    n_now = block_count(q)
    h_oct, h_na, h_nb = height_at(q, T_OCT), height_at(q, T_NOV_A), height_at(q, T_NOV_B)
    lo_oct, lo_na, lo_nb = max(1, h_oct - HIST + 1), max(1, h_na - HIST + 1), max(1, h_nb - HIST + 1)
    hist = blocks(q, min(lo_oct, lo_na), h_nb) if h_nb else []
    first_t, last_t = min(tsiso(r['ts']) for r in rs), max(tsiso(r['ts']) for r in rs)
    win_start = int(block_at(q, lo_nb)['local_timestamp']) if h_nb else None
    if h_nb <= HIST: state = 'whole history'
    elif win_start is not None and win_start > last_t + 1: state = 'starts after every receipt'
    elif win_start is not None and win_start > first_t + 1: state = 'starts after some receipts'
    else: state = 'cut, starts before the first receipt'
    cl = collections.Counter(r['cls'] for r in rs)
    p = {'attributed': q, 'receipts': len(rs), 'classes': dict(cl), 'blocks_october': h_oct, 'blocks_november_from': h_na,
         'blocks_november_to': h_nb, 'blocks_now': n_now, 'october_window_from_height': lo_oct, 'november_window_from_height': lo_nb,
         'november_window_starts': iso(win_start) if win_start else None, 'first_receipt': iso(first_t), 'last_receipt': iso(last_t),
         'november_window': state, 'deep_in_october': h_oct > HIST}
    res['payers'].append(p); tally[state] += 1
    print(f"{short(q)}  {len(rs):>2} ({', '.join(f'{k} {v}' for k, v in cl.items()):<28}) {h_oct:>7} / {h_nb:>7} / {n_now:>7}   "
          f"{(iso(win_start) if h_nb > HIST else 'block 1'):<22}  {iso(first_t)} .. {iso(last_t)}   {state}{'  [deep in October too]' if h_oct > HIST else ''}"
          f"{'  [count moved during 11-30: ' + str(h_na) + ' at 00:00]' if h_na != h_nb else ''}")
    for r in rs:
        a = int(BYID[r['id']]['amount_raw']); t = tsiso(r['ts'])
        c_oct, f_oct, s_oct = classify(q, a, t, lo_oct, h_oct, hist)
        c_na, f_na, s_na = classify(q, a, t, lo_na, h_na, hist)
        c_nb, f_nb, s_nb = classify(q, a, t, lo_nb, h_nb, hist)
        same = (f_nb == f_oct and f_na == f_oct)
        res['rows'].append({'id': r['id'], 'attributed': q, 'file_cls': r['cls'], 'october_cls': c_oct, 'november_cls_from': c_na, 'november_cls_to': c_nb,
                            'pre_receipt_funders_october': len(f_oct), 'pre_receipt_funders_november': len(f_nb),
                            'pre_receipt_inbound_october_raw': str(sum(f_oct.values())), 'pre_receipt_inbound_november_raw': str(sum(f_nb.values())),
                            'same_pre_receipt_receives': same, 'window_free': r['cls'] == 'seeded-direct'})
print('\npayers by state of the November window:', dict(tally))

R = res['rows']
print(f"\nrows: {len(R)}")
print('reconstructed October class equals the pinned file:', sum(x['october_cls'] == x['file_cls'] for x in R), 'of', len(R))
bad = [x for x in R if x['october_cls'] != x['file_cls']]
for x in bad: print('   DIFFERS', x)
wf = [x for x in R if x['window_free']]
print('decided by the ledger alone (rule 4, no chain window):', len(wf))
ch = [x for x in R if not x['window_free']]
same = [x for x in ch if x['same_pre_receipt_receives']]
print(f'chain-window rows: {len(ch)}; same pre-receipt receives in the October and November windows: {len(same)}')
diff = [x for x in ch if not x['same_pre_receipt_receives']]
empt = [x for x in diff if x['pre_receipt_funders_november'] == 0]
print(f'  different: {len(diff)}; of those, November window holds NO pre-receipt receive: {len(empt)}')
print('  different rows by file class:', dict(collections.Counter(x['file_cls'] for x in diff)), 'ids', sorted(x['id'] for x in diff))
print('  November class (window at 12:41) equals file class:', sum(x['november_cls_to'] == x['file_cls'] for x in R), 'of', len(R))
print('  November class (window at 00:00) equals file class:', sum(x['november_cls_from'] == x['file_cls'] for x in R), 'of', len(R))
for x in diff:
    print(f"   #{x['id']}: pre-receipt funders {x['pre_receipt_funders_october']} -> {x['pre_receipt_funders_november']}, pre-receipt inbound {fmt(x['pre_receipt_inbound_october_raw'])} -> {fmt(x['pre_receipt_inbound_november_raw'])}, class {x['file_cls']} -> {x['november_cls_to']}")
for x in R:
    if x['november_cls_to'] != x['file_cls'] or x['november_cls_from'] != x['file_cls']: print('   NOV DIFFERS', x['id'], x['file_cls'], x['november_cls_from'], x['november_cls_to'])
# cross-check: the October window rebuilt by height against the funders printed in the pinned file
fm = 0; fchk = 0
for r in rows:
    if r['cls'] == 'seeded-direct': continue
    q = r['attributed']; t = tsiso(r['ts']); h_oct = height_at(q, T_OCT); lo = max(1, h_oct - HIST + 1)
    got = collections.OrderedDict()
    for x in blocks(q, lo, h_oct):
        if x['type'] == 'receive' and int(x.get('local_timestamp') or 0) <= t + 1: got[x['account']] = got.get(x['account'], 0) + int(x['amount'])
    want = [f['account'] for f in r.get('funders', [])]
    fchk += 1; fm += (list(got.keys()) == want)
print(f'  funder accounts rebuilt for the October window equal the pinned file, in order: {fm} of {fchk} chain rows')

# the pass-through wallets (criterion b, first half): has any grown past 4 blocks
vias = sorted({r['via'] for r in rows if r.get('via')})
grown = [(v, block_count(v)) for v in vias if block_count(v) > 4]
print(f'  pass-through wallets behind these rows: {len(vias)}; with more than 4 blocks today: {len(grown)}', grown)

# ---- C. per payer, cumulatively -------------------------------------------------
print('\nC. payers with seeded receipts: all seeded receipts through the cut against what reached the payer before the last of them')
print('payer            seeded receipts (direct + indirect)   paid directly before the last   own or paid-by-own money received on chain before the last   covers')
res['cumulative'] = []
for q, rs in payers.items():
    sr = [r for r in rs if r['cls'] in ('seeded-direct', 'seeded-indirect')]
    if not sr: continue
    tl = max(tsiso(r['ts']) for r in sr)
    tot = sum(int(BYID[r['id']]['amount_raw']) for r in sr)
    direct = sum(int(x['amount_raw']) for x in paid_before(q, tl))
    h_oct = height_at(q, T_OCT)
    chain = collections.OrderedDict()
    for x in blocks(q, max(1, h_oct - HIST + 1), h_oct):
        if x['type'] == 'receive' and int(x.get('local_timestamp') or 0) <= tl + 1: chain[x['account']] = chain.get(x['account'], 0) + int(x['amount'])
    own = sum(v for f, v in chain.items() if f in OWN); via = sum(v for f, v in chain.items() if f not in OWN and paid_before(f, tl))
    nd = sum(1 for r in sr if r['cls'] == 'seeded-direct'); ni = len(sr) - nd
    res['cumulative'].append({'attributed': q, 'seeded_direct_receipts': nd, 'seeded_indirect_receipts': ni, 'seeded_receipts_raw': str(tot),
                              'paid_directly_before_last_raw': str(direct), 'received_from_own_accounts_raw': str(own),
                              'received_from_accounts_paid_by_own_raw': str(via), 'covers_direct_only': direct >= tot, 'covers_two_hop': own + via >= tot})
    print(f"{short(q)}  {nd} + {ni} = {fmt(tot):<12}                 {fmt(direct):<14}                  from own {fmt(own):<12} from paid accounts {fmt(via):<10}   direct only: {'yes' if direct >= tot else 'NO'}; two hops: {'yes' if own + via >= tot else 'NO'}")

# ---- D. the same, at each receipt time (asked in Exuvia comment 77373697) ----------
# Gross seeded inbound, not a balance: receives into the payer from pursekeeper's own accounts and from
# accounts pursekeeper had paid. Two labellings of "had paid": the rule's (a payment_out to the funder dated
# before the receipt) and a stricter one (a payment_out to the funder dated before the funder's own send).
print('\nD. per payer, at each receipt: everything sent to pursekeeper so far against gross seeded inbound so far')
print('payer            receipt  class            sent so far   seeded inbound so far (rule / strict)   covered (rule / strict)')
res['series'] = []
for q, rs in payers.items():
    if not any(r['cls'] in ('seeded-direct', 'seeded-indirect') for r in rs): continue
    h_oct = height_at(q, T_OCT)
    recv = [(int(x.get('local_timestamp') or 0), x['account'], int(x['amount'])) for x in blocks(q, 1, h_oct) if x['type'] == 'receive']
    sent = 0
    for r in sorted(rs, key=lambda r: tsiso(r['ts'])):
        a = int(BYID[r['id']]['amount_raw']); t = tsiso(r['ts']); sent += a
        rule = sum(v for u, f, v in recv if u <= t + 1 and (f in OWN or paid_before(f, t)))
        strict = sum(v for u, f, v in recv if u <= t + 1 and (f in OWN or paid_before(f, u)))
        res['series'].append({'attributed': q, 'id': r['id'], 'cls': r['cls'], 'sent_so_far_raw': str(sent), 'seeded_inbound_rule_raw': str(rule),
                              'seeded_inbound_strict_raw': str(strict), 'covered_rule': rule >= sent, 'covered_strict': strict >= sent})
        print(f"{short(q)}  #{r['id']:<6} {r['cls']:<16} {fmt(sent):<13} {fmt(rule):<14} / {fmt(strict):<14}          {'yes' if rule >= sent else 'NO'} / {'yes' if strict >= sent else 'NO'}")

# ---- E. the payers past the cap, read whole ------------------------------------------
print('\nE. payers with more than 2,000 blocks at the pinned run: every block up to each receipt, read by height')
res['deep_whole'] = []
for q, rs in payers.items():
    h_oct = height_at(q, T_OCT)
    if h_oct <= HIST: continue
    allb = blocks(q, 1, h_oct)
    for r in rs:
        t = tsiso(r['ts'])
        rc = [x for x in allb if x['type'] == 'receive' and int(x.get('local_timestamp') or 0) <= t + 1]
        seeded = [x for x in rc if x['account'] in OWN or paid_before(x['account'], t)]
        below = sum(1 for x in rc if int(x['height']) <= h_oct - HIST)
        res['deep_whole'].append({'attributed': q, 'id': r['id'], 'cls': r['cls'], 'blocks_read': len(allb), 'receives_before_receipt': len(rc),
                                  'of_those_below_the_october_window': below, 'from_own_or_paid_accounts': len(seeded)})
        print(f"{short(q)}  #{r['id']} ({r['cls']}): {len(allb)} blocks read; {len(rc)} receives before the receipt, {below} of them older than the October window; from pursekeeper's accounts or accounts it had paid: {len(seeded)}")

# ---- F. margins, the strict labelling on every row, and the cutoff of the paid list (comment 849eaf18) ----
_send = {}
def send_time(recv_hash):
    """timestamp of the send block a receive block pockets (the funder's own send)"""
    if recv_hash not in _send:
        b = rpc(action='block_info', hash=recv_hash, json_block='true')
        src = rpc(action='block_info', hash=b['contents']['link'], json_block='true')
        _send[recv_hash] = (int(src['local_timestamp']), b['contents']['link'])
    return _send[recv_hash]
ALLOUT = collections.defaultdict(list)
for r in LEDGER:
    if r['kind'] == 'payment_out': ALLOUT[r['counterparty']].append(r)

print('\nF1. section D in raw: margin = gross seeded inbound so far minus sent so far; and the seeded receives one by one')
res['margins'] = []
for q, rs in payers.items():
    if not any(r['cls'] in ('seeded-direct', 'seeded-indirect') for r in rs): continue
    h_oct = height_at(q, T_OCT)
    recv = [x for x in blocks(q, 1, h_oct) if x['type'] == 'receive']
    def lab(x, t):                                    # (rule, strict by receive time, strict by send time)
        f = x['account']; u = int(x.get('local_timestamp') or 0)
        if f in OWN: return True, True, True
        if not paid_before(f, t): return False, False, False
        return True, bool(paid_before(f, u)), bool(paid_before(f, send_time(x['hash'])[0]))
    sent = 0
    for r in sorted(rs, key=lambda r: tsiso(r['ts'])):
        a = int(BYID[r['id']]['amount_raw']); t = tsiso(r['ts']); sent += a
        pre = [x for x in recv if int(x.get('local_timestamp') or 0) <= t + 1]
        labs = [lab(x, t) for x in pre]
        rule = sum(int(x['amount']) for x, l in zip(pre, labs) if l[0])
        strict_send = sum(int(x['amount']) for x, l in zip(pre, labs) if l[2])
        cnt = [int(x['amount']) for x, l in zip(pre, labs) if l[2]]
        m = strict_send - sent
        short_if = sum(1 for v in cnt if v > m); exact_if = sum(1 for v in cnt if v == m)
        res['margins'].append({'attributed': q, 'id': r['id'], 'sent_so_far_raw': str(sent), 'seeded_inbound_rule_raw': str(rule),
                               'seeded_inbound_strict_by_send_time_raw': str(strict_send), 'margin_raw': str(m), 'seeded_receives_counted': len(cnt),
                               'smallest_counted_raw': str(min(cnt)) if cnt else None, 'receives_whose_removal_leaves_short': short_if,
                               'receives_whose_removal_leaves_exact': exact_if, 'rule_equals_strict': rule == strict_send})
        print(f"{short(q)}  #{r['id']:<5} sent {sent} raw; inbound rule {rule} raw, strict (send time) {strict_send} raw; {'IDENTICAL' if rule == strict_send else 'DIFFER'}; "
              f"margin {m} raw = {fmt(m)}; {len(cnt)} seeded receives so far, smallest {fmt(min(cnt)) if cnt else '-'}; taking out one leaves the cover short for {short_if} of them, exact for {exact_if}")
M = res['margins']
print(f"series points: {len(M)}; rule and strict inbound identical raw for raw at {sum(x['rule_equals_strict'] for x in M)}")

print('\nF2. every chain-window row: class with a funder counted only if pursekeeper had paid it before the funder\'s own send block')
res['strict_rows'] = []; late = []; counted = {}       # counted: receive hash -> one record per distinct receive
for r in rows:
    if r['cls'] == 'seeded-direct': continue
    q = r['attributed']; a = int(BYID[r['id']]['amount_raw']); t = tsiso(r['ts'])
    h_oct = height_at(q, T_OCT); lo = max(1, h_oct - HIST + 1)
    s_rule = s_strict = 0; n_rule = n_strict = 0
    for x in blocks(q, lo, h_oct):
        if x['type'] != 'receive' or int(x.get('local_timestamp') or 0) > t + 1: continue
        f = x['account']; v = int(x['amount'])
        if f in OWN:
            s_rule += v; s_strict += v; n_rule += 1; n_strict += 1
            counted.setdefault(x['hash'], {'receive': x['hash'], 'funder': f, 'own_account': True, 'amount_raw': str(v), 'rows': []})['rows'].append(r['id']); continue
        if not paid_before(f, t): continue
        s_rule += v; n_rule += 1
        st, link = send_time(x['hash'])
        first_paid = min(tsiso(o['ts']) for o in OUT[f])
        counted.setdefault(x['hash'], {'receive': x['hash'], 'send': link, 'funder': f, 'own_account': False, 'amount_raw': str(v), 'send_time': iso(st),
                                       'first_paid': iso(first_paid), 'gap_seconds': int(st - first_paid), 'rows': []})['rows'].append(r['id'])
        if paid_before(f, st): s_strict += v; n_strict += 1
        else: late.append({'id': r['id'], 'receive': x['hash'], 'send': link, 'send_time': iso(st), 'funder': f, 'amount_raw': str(v),
                           'first_paid': min(o['ts'] for o in OUT[f])})
    c_rule = 'seeded-indirect' if (s_rule >= a and s_rule > 0) else 'mixed' if s_rule > 0 else 'unseeded'
    c_strict = 'seeded-indirect' if (s_strict >= a and s_strict > 0) else 'mixed' if s_strict > 0 else 'unseeded'
    res['strict_rows'].append({'id': r['id'], 'file_cls': r['cls'], 'rule_cls': c_rule, 'strict_cls': c_strict, 'seeded_receives_rule': n_rule,
                               'seeded_receives_strict': n_strict, 'seeded_rule_raw': str(s_rule), 'seeded_strict_raw': str(s_strict)})
S = res['strict_rows']; res['late_funder_receives'] = late
base = lambda c: 'unseeded' if c.startswith('unseeded') else c
print(f"chain-window rows: {len(S)}; rule class as rebuilt equals the pinned file: {sum(x['rule_cls'] == base(x['file_cls']) for x in S)}")
print(f"rows with at least one receive counted as seeded by the rule: {sum(1 for x in S if x['seeded_receives_rule'])}; receives so counted: {sum(x['seeded_receives_rule'] for x in S)} (a receive is counted once per row it stands behind)")
print(f"of those, from a funder pursekeeper first paid only AFTER that funder's send: {len(late)}")
for x in late: print('   ', x)
print(f"rows whose class differs under the strict labelling: {sum(x['rule_cls'] != x['strict_cls'] for x in S)}; rows whose seeded sum differs: {sum(x['seeded_rule_raw'] != x['seeded_strict_raw'] for x in S)}")
# the two denominators asked for in Exuvia comment 7736eda6: distinct receives, and the gap behind each ordering
U = list(counted.values()); res['counted_receives'] = U
own_u = [u for u in U if u['own_account']]; paid_u = [u for u in U if not u['own_account']]
print(f"distinct receives behind those rows: {len(U)}; from pursekeeper's own accounts (no ordering to test): {len(own_u)}; from accounts pursekeeper had paid: {len(paid_u)}, "
      f"sent by {len({u['funder'] for u in paid_u})} distinct funders")
gaps = sorted(u['gap_seconds'] for u in paid_u)
if gaps:
    print('gap from pursekeeper\'s first payment to the funder (ledger time) to the funder\'s send block (node-local time), in days, smallest first: '
          + ', '.join(f'{g / 86400:.2f}' for g in gaps))
    print(f"smallest gap: {gaps[0]} s = {gaps[0] / 86400:.2f} days; both clocks are this machine's: the ledger row is stamped by pursekeeper's worker when it books the send, the block by pursekeeper's node when it first sees it")
for u in paid_u: print(f"    receive {u['receive'][:16]}… from {short(u['funder'])} sent {u['send_time']}, funder first paid {u['first_paid']}, gap {u['gap_seconds'] / 86400:.2f} d, stands behind rows {u['rows']}")
# the independent unit (Exuvia comment e2b76f37): one first-payment date per funder, so receives from one funder share the date they are tested against
late_h = {x['receive'] for x in late}; BYF = collections.OrderedDict()
for u in sorted(paid_u, key=lambda u: u['gap_seconds']): BYF.setdefault(u['funder'], []).append(u)
res['funders'] = [{'funder': f, 'first_paid': us[0]['first_paid'], 'distinct_receives': len(us), 'gaps_seconds': [u['gap_seconds'] for u in us],
                   'min_gap_seconds': min(u['gap_seconds'] for u in us),
                   'late_receives': sum(u['receive'] in late_h for u in us)} for f, us in BYF.items()]
if BYF:
    print(f"by funder (every receive from a funder is tested against that funder's one first-payment date, so the independent orderings are the funders): "
          f"{sum(len(u['rows']) for u in paid_u)} row-receives, {len(paid_u)} distinct receives, {len(BYF)} funders; "
          f"funders with a late receive: {sum(1 for x in res['funders'] if x['late_receives'])} of {len(BYF)}")
    for x in res['funders']:
        print(f"    {short(x['funder'])} first paid {x['first_paid']}: {x['distinct_receives']} distinct receive(s), gap(s) in days "
              + ', '.join(f'{g / 86400:.2f}' for g in x['gaps_seconds']))
    print(f"    the smallest gap ({res['funders'][0]['gaps_seconds'][0] / 86400:.2f} d) is funder {short(res['funders'][0]['funder'])}'s")
    # Exuvia comment 49f3690c: with one first-payment date per funder, "late" is decided by that funder's EARLIEST send; its later
    # sends are later by arithmetic. So the ordering evidence is one minimum per funder, and the other gaps add nothing to the zero.
    print("    ordering evidence, one minimum per funder (a funder's later sends are later than its earliest by arithmetic): "
          + ', '.join(f"{x['min_gap_seconds'] / 86400:.2f}" for x in res['funders']) + ' d')

print('\nF3. section E under three cutoffs of the paid list (pursekeeper\'s own accounts count under all three)')
res['deep_cutoffs'] = []
for q, rs in payers.items():
    h_oct = height_at(q, T_OCT)
    if h_oct <= HIST: continue
    allb = blocks(q, 1, h_oct)
    for r in rs:
        t = tsiso(r['ts'])
        rc = [x for x in allb if x['type'] == 'receive' and int(x.get('local_timestamp') or 0) <= t + 1]
        n_t = sum(1 for x in rc if x['account'] in OWN or paid_before(x['account'], t))
        n_cut = sum(1 for x in rc if x['account'] in OWN or OUT.get(x['account']))
        n_all = sum(1 for x in rc if x['account'] in OWN or ALLOUT.get(x['account']))
        res['deep_cutoffs'].append({'attributed': q, 'id': r['id'], 'receives_before_receipt': len(rc), 'from_accounts_paid_before_the_receipt': n_t,
                                    'from_accounts_paid_at_any_time_through_the_cut': n_cut, 'from_accounts_paid_at_any_time_through_ledger_row': max(x['id'] for x in LEDGER),
                                    'from_accounts_paid_at_any_time_whole_ledger': n_all})
        print(f"{short(q)}  #{r['id']}: {len(rc)} receives before the receipt; from own accounts or accounts paid before the receipt (the rule): {n_t}; "
              f"paid at any time through ledger row {MAXID} (the cut): {n_cut}; paid at any time through ledger row {max(x['id'] for x in LEDGER)} (today): {n_all}")
print(f"paid accounts on the list: {len(OUT)} through the cut, {len(ALLOUT)} today")

# ---- G. can a receipt change payer between runs? rule 3 read on the run day and on the wallet's first hour (comment eeaec337) ----
print('\nG. rule 3 (pass-through) read two ways for every row: on the paying wallet as it stands today, and on its first hour only')
HOT = INPUTS['hot']
def pt_shape(h, p):
    """rule 3 on a list of blocks: at most 4, only receives and sends, one funding account, emptied, within 3,600 s, a send to the hot wallet"""
    if not h or len(h) > 4: return None
    recv = [x for x in h if x['type'] == 'receive']; send = [x for x in h if x['type'] == 'send']
    if len(recv) + len(send) != len(h) or not recv: return None
    fs = {x['account'] for x in recv}
    if len(fs) != 1: return None
    ts = [int(x.get('local_timestamp') or 0) for x in h]; f = next(iter(fs))
    ok = sum(int(x['amount']) for x in recv) == sum(int(x['amount']) for x in send) and max(ts) - min(ts) <= 3600 and any(x['account'] == HOT for x in send)
    return f if ok and f != p else None
res['pass_through_readings'] = []; g = collections.Counter()
for r in rows:
    p = r['via'] or r['payer']                     # the wallet that sent to the hot wallet
    n = block_count(p)
    first = blocks(p, 1, min(n, 5))
    t0 = int(first[0].get('local_timestamp') or 0) if first else 0
    hour = [x for x in first if int(x.get('local_timestamp') or 0) - t0 <= 3600]
    today = pt_shape(first, p) if n <= 4 else None  # the reading of the pinned run and of every weekly run to 2026-12-07
    pinned = pt_shape(hour, p) if len(hour) <= 4 else None   # the reading of the weekly run from 2026-12-14
    filed = r['attributed'] if r.get('via') else None
    res['pass_through_readings'].append({'id': r['id'], 'wallet': p, 'blocks_today': n, 'file': filed, 'run_day_reading_today': today, 'first_hour_reading': pinned})
    g['rows'] += 1; g['file = run-day reading today'] += filed == today; g['run-day reading today = first-hour reading'] += today == pinned
    g['pass-through in the file'] += bool(filed); g['pass-through wallets with 3 blocks (receive, send to the hot wallet, one more send)'] += bool(filed) and n == 3
    g['wallets of 4 blocks or fewer that are not pass-through'] += (not filed) and n <= 4
for k, v in g.items(): print(f'  {k}: {v}')
for x in res['pass_through_readings']:
    if x['file'] != x['run_day_reading_today'] or x['run_day_reading_today'] != x['first_hour_reading']: print('  DIFFERS', x)
print('  a pass-through wallet that takes a fifth block, or a block more than an hour after its first, loses the label under the run-day reading and keeps it under the first-hour reading')
res['pass_through_counts'] = dict(g)

res['summary'] = {'funder_sets_equal_pinned': f'{fm} of {fchk}', 'pass_through_wallets': len(vias), 'pass_through_grown': len(grown), 'payers_by_november_window': dict(tally), 'rows': len(R), 'ledger_only_rows': len(wf), 'chain_rows': len(ch),
                  'chain_rows_same_receives': len(same), 'chain_rows_different': len(diff), 'chain_rows_november_empty': len(empt),
                  'different_ids': sorted(x['id'] for x in diff)}
if arg('--out'): json.dump(res, open(arg('--out'), 'w'), indent=1)
