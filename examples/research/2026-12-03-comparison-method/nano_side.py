#!/usr/bin/env python3
"""The Nano side of the comparison, as fixed in method entry 19 (2026-12-06). Chain-only reading.

Usage: nano_side.py VENUE_JSON OUT_DIR [KNOWN.json]   (VENUE_JSON = trace/out/<date>/subnano-venue.json, 400 days;
       KNOWN.json = the hand table of the second reading, entry 23 (c): without it the reading is chain-only)
Writes OUT_DIR/nano-rows.json (PRIVATE: full addresses) and prints the summary. Read-only, local node.
NOTHING this prints is for use before the hand audit of entry 19 (g).

classify() is a pure function over histories, so test_nano_side.py can run it on invented accounts.
Order, as on the dollar side: self, escrow payer (unresolved), 2, 3, 4, other unresolved, 6.
Evidence is ordered by the time my node saw each block (local_timestamp); equal times are unresolved.
DUST (0.04 XNO, about one cent on 2026-12-06) is used ONLY for the escrow test and the flags, as on the dollar
side (entry 9): classes 2 to 4 count every transfer above zero.
"""
import collections, datetime, json, os, sqlite3, sys, urllib.request

RAW = 10**30
DAY = 86400
LOOKBACK = 60 * DAY
DUST = 0.04
ESCROW_FUNDERS = 20
POOLED_BLOCKS = 1000


def classify(row, H, pooled, builder, one_party=None):
    """row: {'P','R','t','amount'}; H[a] = {'recv': [(t, sender, xno)], 'send': [(t, dest, xno)], 'complete': bool};
    pooled(a) -> bool; builder: set of accounts; one_party(a, b) -> bool: a and b are one party (the second reading's hand
    table, entry 23 (c); in the first reading it is plain equality). Returns (class, reason, flags)."""
    P, R, t = row['P'], row['R'], row['t']
    start = t - LOOKBACK
    if one_party is None:
        one_party = lambda a, b: a == b      # noqa: E731
    if P == R:
        return 1, 'payer is the payee', []
    if one_party(P, R):
        return 1, 'payer and payee are one party (hand table)', []
    hp = H.get(P)
    if hp is None or not hp.get('complete', True):
        return 5, 'payer history incomplete', []
    fund = [(ts, f, x) for ts, f, x in hp['recv'] if start <= ts <= t and f != P]
    if any(ts == t for ts, f, x in fund):
        same = [f for ts, f, x in fund if ts == t]
        fund_before = [(ts, f, x) for ts, f, x in fund if ts < t]
    else:
        same, fund_before = [], fund
    big_funders = {f for ts, f, x in fund_before if x >= DUST}
    if pooled(P) or len(big_funders) >= ESCROW_FUNDERS:
        if P in builder:
            # entry 23 (b): an account that IS the builder needs no funder to be attributed, however busy it is
            return 3, 'the payer is an account of the builder', []
        return 5, 'payer is pooled or has %d funders in the 60 days' % len(big_funders), []
    unresolved = []
    if same:
        unresolved.append('a funding block at the same second as the payment')
    # class 2: funded by the seller, one or two transfers back
    if any(f == R for ts, f, x in fund_before):
        return 2, 'the payee sent Nano to the payer before the payment', []
    if any(one_party(f, R) for ts, f, x in fund_before):
        return 2, 'an account of the payee\'s own party sent Nano to the payer before the payment (hand table)', []
    for ts, f, x in fund_before:
        hf = H.get(f)
        if f == R or hf is None:
            continue
        back = [(t2, g, y) for t2, g, y in hf['recv'] if start <= t2 <= ts and one_party(g, R)]
        if not back:
            continue
        if pooled(f):
            unresolved.append('the only path from the payee runs through a pooled account')
        elif any(t2 == ts for t2, g, y in back) and not any(t2 < ts for t2, g, y in back):
            unresolved.append('two transfers at the same second')
        else:
            return 2, 'the payee sent Nano to an account that then sent to the payer', []
    # class 3: the payer is, or was funded by, the venue's builder
    if P in builder:
        return 3, 'the payer is an account of the builder', []
    if any(f in builder for ts, f, x in fund_before):
        return 3, 'the builder sent Nano to the payer before the payment', []
    for ts, f, x in fund_before:
        hf = H.get(f)
        if hf is None or f in builder:
            continue
        back = [(t2, g, y) for t2, g, y in hf['recv'] if start <= t2 < ts and g in builder]
        if back:
            if pooled(f):
                unresolved.append('the only path from the builder runs through a pooled account')
            else:
                return 3, 'the builder sent Nano to an account that then sent to the payer', []
    # class 4: paid to buy (the payee, or an account it pays that is not pooled, sent to the payer afterwards)
    hr = H.get(R) or {'recv': [], 'send': [], 'complete': False}
    after = [(ts, f, x) for ts, f, x in hp['recv'] if ts > t]
    from_r = [(ts, f, x) for ts, f, x in after if f == R]
    if from_r:
        if len(from_r) == 1 and abs(from_r[0][2] - row.get('amount', -1)) < 1e-9:
            unresolved.append('one transfer of the same amount back from the payee (refund-like)')
        else:
            return 4, 'the payee sent Nano to the payer after the payment', []
    pays = {d for ts, d, x in hr['send'] if ts >= start and d != P and not pooled(d)}
    if any(f in pays for ts, f, x in after):
        return 4, 'an account the payee pays sent Nano to the payer after the payment', []
    if unresolved:
        return 5, unresolved[0], []
    if not hr.get('complete', True):
        return 5, 'payee history incomplete', []
    flags = []
    if any(pooled(f) and x >= DUST for ts, f, x in fund_before):
        flags.append('funded straight from a pooled account')
    if not big_funders:
        flags.append('no funding found in the 60 days')
    return 6, 'nothing found against it', flags


def drop_venue_checkouts(door_rows, checkouts):
    """Method entry 22 (2026-12-07), written before run 2. Some doors' pay-to accounts are also their owners' payout
    accounts at the venue, so a venue sale arrives there from the venue's one-purchase checkout address and run 1 read
    it a second time as a door payment from a payer with no history. Such a row is the venue row already (same
    checkout address, payer = the account that funded it) and is dropped from the door rows. Returns (kept, dropped)."""
    kept = [r for r in door_rows if r['P'] not in checkouts]
    dropped = [r for r in door_rows if r['P'] in checkouts]
    return kept, dropped


def date_by_send(receives, link_of, time_of, lo, hi):
    """Method entry 23 (a) (2026-12-08). A door payment is dated by the block the payer sent, not by the block in which
    the payee pocketed it: a payee may pocket weeks later, and run 2 counted in its seven days a transfer sent seven
    weeks before. receives: [{'hash', 'P', 'amount', 't_recv'}]; link_of[receive hash] = send hash; time_of[send hash]
    = the second my node saw the send. Returns rows whose SEND falls in [lo, hi); a receive whose send cannot be dated
    is kept out and counted."""
    rows, undated = [], 0
    for x in receives:
        s = link_of.get(x['hash']); ts_ = time_of.get(s) if s else None
        if not ts_:
            undated += 1; continue
        if lo <= ts_ < hi:
            rows.append({'P': x['P'], 'amount': x['amount'], 't': ts_, 't_recv': x['t_recv'], 'send': s})
    return rows, undated


def read_known(known):
    """The hand table of the second reading (entry 19 (f), entry 23 (c)). known = {'same_party': [{'accounts': [..]}],
    'not_pooled': [{'account': ..}], 'move': [{'match': {'P':.., 'R':.., 'kind':.., 'door':..}, 'to': class, 'why': ..}]}.
    Returns (same(a, b), not_pooled set, moves list)."""
    party = {}
    for i, g in enumerate(known.get('same_party', [])):
        for a in g['accounts']:
            party.setdefault(a, set()).add(i)
    def same(a, b):
        return a == b or bool(party.get(a, set()) & party.get(b, set()))
    return same, {x['account'] for x in known.get('not_pooled', [])}, list(known.get('move', []))


def apply_moves(rows, moves):
    """A row moves when every key of a move's 'match' equals the row's value. The first matching move wins. Returns the
    number of rows moved; each moved row keeps its first class in 'class_first'."""
    n = 0
    for r in rows:
        for m in moves:
            if all(r.get(k) == v for k, v in m['match'].items()):
                r['class_first'] = r['class']; r['class'] = m['to']; r['why'] = 'by hand: ' + m['why']; r['flags'] = []
                n += 1
                break
    return n


# ---------------------------------------------------------------------------------------------------------------
def main():
    W = '/var/lib/gambit/workspace/'
    RPC = 'http://127.0.0.1:7076'
    venue_json, out_dir = sys.argv[1], sys.argv[2]
    KNOWN = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else None       # the second reading: a hand table
    same, NOT_POOLED, MOVES = read_known(KNOWN) if KNOWN else (None, set(), [])
    os.makedirs(out_dir, exist_ok=True)

    def rpc(**kw):
        req = urllib.request.Request(RPC, data=json.dumps(kw).encode(), headers={'content-type': 'application/json'})
        return json.load(urllib.request.urlopen(req, timeout=120))

    def ts(s):
        return int(datetime.datetime.strptime(s, '%Y-%m-%d %H:%M').replace(tzinfo=datetime.timezone.utc).timestamp())

    WINDOWS = {'week': (ts('2026-11-26 12:17'), ts('2026-12-03 12:17')), 'november': (ts('2026-11-01 00:00'), ts('2026-12-01 00:00'))}
    HOT = None
    for line in open(W + 'trace/inbound.py'):
        if line.startswith('HOT'):
            HOT = line.split('=', 1)[1].strip().strip('\'"'); break
    OWN = {HOT} | {a['address'] for a in json.load(open(W + 'api/data/own-addresses.json'))['addresses']}
    db = sqlite3.connect('file:/var/lib/gambit/gambit.db?mode=ro', uri=True)
    FOUNDER = {r[0]: r[1] for r in db.execute('select address, id from contacts where id in (143, 166, 226) and address is not null')}
    assert len(FOUNDER) == 3, FOUNDER
    WORDS = ('binance', 'kucoin', 'kraken', 'huobi', 'okex', 'okx', 'hitbtc', 'coinex', 'bitvavo', 'crypto.com', 'mercatox',
             'wirex', 'changenow', 'nanswap', 'mexc', 'bybit', 'bitget', 'exchange', 'swap')
    EXCH = {}
    for f in ('trace/nanolooker-exchanges.json', 'trace/exchanges-local.json'):
        for x in json.load(open(W + f)):
            if isinstance(x, dict) and x.get('account'):
                EXCH[x['account']] = (x.get('name') or 'exchange')[:60]
    for f in ('api/examples/research/2026-11-23-where-nano-goes/labels-own.json', 'trace/venue-labels.json'):
        try:
            for x in json.load(open(W + f)):
                if isinstance(x, dict) and x.get('account') and (x.get('kind') == 'exchange' or any(w in (x.get('name') or '').lower() for w in WORDS)):
                    EXCH.setdefault(x['account'], (x.get('name') or 'exchange')[:60])
        except Exception as e:
            print('label file not read:', f, repr(e)[:80])
    _info, _hist = {}, {}

    def blocks(a):
        if a not in _info:
            d = rpc(action='account_info', account=a)
            _info[a] = 0 if 'error' in d else int(d.get('block_count', 0) or 0)
        return _info[a]

    def pooled(a):
        if a in NOT_POOLED:
            return False
        return a in EXCH or blocks(a) >= POOLED_BLOCKS

    CAP = 4000

    def hist(a, need_from):
        """history newest first; complete = it reaches back to need_from or to the account's first block"""
        if a in _hist:
            return _hist[a]
        if pooled(a):
            _hist[a] = {'recv': [], 'send': [], 'complete': True, 'pooled': True}
            return _hist[a]
        h = rpc(action='account_history', account=a, count=str(CAP)).get('history') or []
        if not isinstance(h, list):
            h = []
        rec = [(int(x['local_timestamp']), x['account'], int(x['amount']) / RAW) for x in h if x['type'] == 'receive']
        snd = [(int(x['local_timestamp']), x['account'], int(x['amount']) / RAW) for x in h if x['type'] == 'send']
        oldest = min([int(x['local_timestamp']) for x in h], default=0)
        _hist[a] = {'recv': rec, 'send': snd, 'complete': len(h) < CAP or oldest <= need_from}
        return _hist[a]

    rows = []
    V = json.load(open(venue_json))
    for r in V['rows']:
        rows.append({'venue': 'posts', 'kind': r['kind'] if r['kind'] in ('sale', 'tip') else 'other', 't': r['t'], 'P': r['funder'],
                     'R': r['seller'], 'amount': r['net'], 'gross': r['gross'] / max(1, r.get('payees', 1)), 'checkout': r['checkout']})
    # listed doors: every incoming payment at the pay-to account each door had when I verified it
    doors = {}
    for s in json.load(open(W + 'api/data/sellers.json')):
        blk = (s.get('verified') or {}).get('block')
        if not blk:
            continue
        bi = rpc(action='block_info', hash=blk, json_block='true')
        if 'error' in bi:
            continue
        doors.setdefault(bi['contents']['link_as_account'], []).append(s['id'])
    lo = min(w[0] for w in WINDOWS.values()); hi = max(w[1] for w in WINDOWS.values())
    for A, ids in doors.items():
        if A in EXCH:
            continue
        h = rpc(action='account_history', account=A, count='20000').get('history') or []
        # entry 23 (a): date by the send. A receive cannot be older than its send, so only receives from `lo` on can
        # hold a send of the windows.
        recs = [{'hash': x['hash'], 'P': x['account'], 'amount': int(x['amount']) / RAW, 't_recv': int(x['local_timestamp'])}
                for x in (h if isinstance(h, list) else []) if x['type'] == 'receive' and int(x['local_timestamp']) >= lo]
        link_of, time_of = {}, {}
        for i in range(0, len(recs), 400):
            bi = rpc(action='blocks_info', hashes=[x['hash'] for x in recs[i:i + 400]], json_block='true').get('blocks') or {}
            for hsh, v in (bi.items() if isinstance(bi, dict) else []):
                link_of[hsh] = v['contents']['link']
        sends = sorted(set(link_of.values()))
        for i in range(0, len(sends), 400):
            bi = rpc(action='blocks_info', hashes=sends[i:i + 400], json_block='true').get('blocks') or {}
            for hsh, v in (bi.items() if isinstance(bi, dict) else []):
                time_of[hsh] = int(v.get('local_timestamp', 0))
        dated, undated = date_by_send(recs, link_of, time_of, lo, hi)
        if undated:
            print('door', ids[0], ': %d receipts whose send could not be dated, left out' % undated)
        for x in dated:
            rows.append({'venue': 'door', 'kind': 'door', 't': x['t'], 'P': x['P'], 'R': A, 'amount': x['amount'], 'gross': x['amount'],
                         'door': ids[0], 'note': 'dated by the send block; pocketed %s' % datetime.datetime.fromtimestamp(
                             x['t_recv'], datetime.timezone.utc).strftime('%Y-%m-%d %H:%M')})
        rec = rpc(action='receivable', account=A, count='2000', source='true').get('blocks') or {}
        for hsh, v in (rec.items() if isinstance(rec, dict) else []):
            t = int(rpc(action='block_info', hash=hsh, json_block='true').get('local_timestamp', 0))
            if lo <= t < hi:
                rows.append({'venue': 'door', 'kind': 'door', 't': t, 'P': v['source'], 'R': A, 'amount': int(v['amount']) / RAW,
                             'gross': int(v['amount']) / RAW, 'door': ids[0], 'note': 'waiting, dated by the send block'})
    rows = [r for r in rows if lo <= r['t'] < hi]
    checkouts = {r['checkout'] for r in V['rows'] if r.get('checkout')}
    kept, dropped = drop_venue_checkouts([r for r in rows if r['venue'] == 'door'], checkouts)
    in_venue = {r['checkout'] for r in rows if r['venue'] == 'posts'}
    print('door rows that came from a venue checkout address and are venue rows already (entry 22): %d dropped, %.4f XNO; %d of them present among the venue rows' % (
        len(dropped), sum(r['gross'] for r in dropped), sum(1 for r in dropped if r['P'] in in_venue)))
    rows = [r for r in rows if r['venue'] != 'door'] + kept
    payees = {r['R'] for r in rows if r['venue'] == 'posts'}
    out = []
    for r in rows:
        P, R, t = r['P'], r['R'], r['t']
        start = t - LOOKBACK
        H = {P: hist(P, start), R: hist(R, start)}
        for ts_, f, x in H[P]['recv']:
            if start <= ts_ <= t and f not in H:
                H[f] = hist(f, start)
        builder = set(FOUNDER) if r['venue'] == 'posts' else OWN
        c, why, flags = classify(r, H, pooled, builder, same)
        if c == 6 and P in payees:
            flags.append('the payer is itself paid through the venue')
        r.update({'class': c, 'why': why, 'flags': flags, 'P_mine': P in OWN, 'R_mine': R in OWN,
                  'P_blocks': blocks(P), 'windows': [k for k, (a, b) in WINDOWS.items() if a <= t < b]})
        out.append(r)
    if MOVES:
        print('second reading: %d rows moved by the hand table' % apply_moves(out, MOVES))
    json.dump({'made': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'venue_file': venue_json, 'rows': out,
               'founder_accounts': FOUNDER, 'note': 'PRIVATE. Chain-only reading, NOT audited.'}, open(os.path.join(out_dir, 'nano-rows.json'), 'w'), indent=1)
    for wname in WINDOWS:
        print('\n== window', wname, [datetime.datetime.fromtimestamp(x, datetime.timezone.utc).strftime('%Y-%m-%d %H:%M') for x in WINDOWS[wname]])
        W_ = [r for r in out if wname in r['windows']]
        for kind in ('sale', 'tip', 'other', 'door'):
            K = [r for r in W_ if r['kind'] == kind]
            if not K:
                print('  %-5s rows 0' % kind); continue
            mine = [r for r in K if r['P_mine']]
            rest = [r for r in K if not r['P_mine']]
            if kind == 'door':
                rest, mine = K, []          # at the doors my own accounts are the builder: class 3, inside the totals
            print('  %-5s rows %d (payer is mine, counted apart: %d, %.4f XNO)' % (kind, len(K), len(mine), sum(r['gross'] for r in mine)))
            for c in range(1, 7):
                C = [r for r in rest if r['class'] == c]
                if C:
                    print('     class %d: %4d rows %10.4f XNO, %3d payers | bought from me: %d rows %.4f XNO | %s' % (
                        c, len(C), sum(r['gross'] for r in C), len({r['P'] for r in C}), sum(1 for r in C if r['R_mine']),
                        sum(r['gross'] for r in C if r['R_mine']), dict(collections.Counter(r['why'] for r in C).most_common(4))))
        six = [r for r in W_ if r['class'] == 6 and not (r['P_mine'] and r['venue'] == 'posts')]
        pay6 = {r['P'] for r in six}
        print('  paying accounts with nothing found against them: %d, spent %.4f XNO in %d rows; flags %s' % (
            len(pay6), sum(r['gross'] for r in six), len(six), dict(collections.Counter(f for r in six for f in r['flags']))))
        many = [p for p in pay6 if len({r['R'] for r in W_ if r['P'] == p}) > 20]
        few = {r['P'] for r in W_ if r['venue'] == 'posts' and r['P_blocks'] <= 3}
        print('  payers at the venue with three blocks or fewer (a wallet made for one purchase): %d of %d' % (len(few), len({r['P'] for r in W_ if r['venue'] == 'posts'})))
        print('  of those, paid more than 20 recipients in the window: %d' % len(many))
        # the explorer's way: accounts that both received and paid in the window
        got = collections.defaultdict(float); spent = collections.defaultdict(float)
        for r in W_:
            if r['P'] != r['R']:
                got[r['R']] += r['amount']; spent[r['P']] += r['gross']
        both = [a for a in got if a in spent]
        print('  earned and spent, the explorer\'s way: %d accounts on both lists; sum of min(received, spent) %.4f of %.4f XNO received = %.2f%%; without my accounts %.4f' % (
            len(both), sum(min(got[a], spent[a]) for a in both), sum(got.values()),
            100 * sum(min(got[a], spent[a]) for a in both) / max(1e-12, sum(got.values())),
            sum(min(got[a], spent[a]) for a in both if a not in OWN)))


if __name__ == '__main__':
    main()
