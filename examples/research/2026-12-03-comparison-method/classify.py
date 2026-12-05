#!/usr/bin/env python3
"""Classes 1 to 7 of method.md for the sampled payments (F3) and the sampled wallets' pairs (F4). Read-only on the pull.

  classify.py PULL_DIR            refuses to run unless every trace part ended `complete True`
  classify.py PULL_DIR --dry      loads everything, prints what is missing (trace parts, RPC cache), classifies nothing

Order in which a payment from P to R (transaction X, block B) is tested, fixed in method.md before any row was run:
  1 self; then escrow payer (unresolved); then 2 funded by the seller; 3 funded by the builder (hand table);
  4 paid to buy; 5 the other unresolved cases; 6 nothing found against it (flags recorded for every row).
Evidence is ordered by block number. A transfer in the payment's own transaction is never evidence. A transfer in the
payment's block but another transaction is "same block": it never decides class 2 or 4 by itself, it makes the row
unresolved until the order inside the block is read by hand. The payment service's pass-through account is never a
funder, an account in between, or a seller.

Two changes after the second run, both written in method.md (Changes after the pull, entry 9) before the run that uses
them. (a) A transfer of under one cent is not counted as funding in the escrow test (20 distinct funders) or in the
flags; address-poisoning dust was being counted as funders. Evidence for classes 2, 3 and 4 still counts every transfer
above zero. (b) PULL_DIR/paths.json is a hand table: for a recipient it lists paying wallets that a path longer than
one account ties to a pooled account; those rows become unresolved (class 5), tested after classes 2, 3 and 4.

Nothing here prints a share. Counts per class go to OUT/summary.json for the audit step; they are not for use before it.
"""
import collections
import glob
import json
import os
import random
import sys
import time

PASS_THROUGH = {'0x9c955c40dc98fce89a133f402ffbf94070e6e299'}   # method.md, Changes after the pull, entry 2 (a)
ESCROW_FUNDERS = 20      # distinct funders in the window: the payer is an escrow or a batch contract
POOLED_TXS = 1000        # transactions sent
CAP = 20000              # the tracer's cap; an account over it is a service
SHARED_PURSE = 5         # one purse behind this many sampled payers of the same recipient
MANY_RECIPIENTS = 20
DUST = 10_000            # one cent in 1e-6 USDC. A smaller transfer is not counted as funding in the escrow test or in the
                         # flags (method.md, Changes after the pull, entry 9). Evidence for classes 2, 3 and 4 is unchanged:
                         # every transfer above zero still counts there.
SEED = 20261203


class Ctx:
    """Everything a classification needs. Built from files by load(), or by hand in the tests."""

    def __init__(self):
        self.inn = collections.defaultdict(list)    # account -> [(block, from, value, tx)] transfers TO the account
        self.out = collections.defaultdict(list)    # account -> [(block, to, value, tx)] transfers FROM the account
        self.out_traced = set()                     # accounts whose outgoing transfers were traced
        self.in_traced = set()
        self.heavy_in = set()                       # over the cap as receiver (escrow)
        self.heavy_out = set()                      # over the cap as sender (its outgoing list is cut)
        self.acct = {}                              # account -> {'code_len': n, 'deleg': bool, 'nonce': n}
        self.txblock = {}                           # payment tx hash -> block number
        self.sellers = set()                        # accounts that receive x402 payments (7 or 30 days)
        self.unique_sellers = {}                    # payer -> recipients paid in the week (explorer's count)
        self.builders = {}                          # recipient -> {funder: citation}   (hand table, class 3)
        self.rewards = {}                           # recipient -> {'every_payment': bool, 'from': iso, 'to': iso, 'cite': url}
        self.paths = {}                             # recipient -> {'wallets': [payers], 'reason': text, 'evidence': [files]}
                                                    # (hand table paths.json: a path through a pooled account that is
                                                    #  longer than the one account the classifier looks through)
        self.sampled_payers = collections.defaultdict(set)   # recipient -> sampled payers (F3 and F4 pairs)
        self._fset = {}
        self.deleg_is_contract = True   # the rule as fixed before the pull; False = the second reading (method.md, entry 4 f)

    # ---- helpers
    def pooled(self, a):
        """True, False, or None when the public RPC has not been read for the account."""
        if a in self.heavy_in or a in self.heavy_out:
            return True
        i = self.acct.get(a)
        if i is None:
            return None
        has_code = i['code_len'] > 0 and not (i.get('deleg') and not self.deleg_is_contract)
        return has_code or i['nonce'] >= POOLED_TXS

    def funders_before(self, p, block, own_tx):
        """{funder: [blocks]} of transfers to p strictly before `block`; same-block ones listed apart."""
        before = collections.defaultdict(list); same = collections.defaultdict(list)
        for b, frm, v, tx in self.inn.get(p, ()):
            if tx == own_tx or frm in PASS_THROUGH or frm == p or v == 0:
                continue
            if b < block:
                before[frm].append((b, v, tx))
            elif b == block:
                same[frm].append((b, v, tx))
        return before, same

    def funder_set(self, p):
        fs = self._fset.get(p)
        if fs is None:
            fs = self._fset[p] = {frm for b, frm, v, tx in self.inn.get(p, ()) if frm not in PASS_THROUGH and frm != p and v >= DUST}
        return fs

    def distinct_funders(self, p):
        return len(self.funder_set(p))


def classify_payment(c, P, R, tx, amount, when_iso=None):
    """-> dict(cls, reason, evidence, flags, notes). `amount` in 1e-6 USDC."""
    P = P.lower(); R = R.lower()
    res = {'cls': None, 'reason': '', 'evidence': [], 'flags': [], 'notes': []}
    block = c.txblock.get(tx)

    def done(cls, reason, ev=()):
        res['cls'] = cls; res['reason'] = reason; res['evidence'] = list(ev)
        return res

    if P == R:
        return done(1, 'payer and recipient are the same account')
    if block is None:
        return done(5, 'block of the payment not read')
    if P not in c.in_traced:
        return done(5, 'transfers to the payer were not traced')

    before, same = c.funders_before(P, block, tx)
    after_from_R = [(b, v, t) for b, frm, v, t in c.inn.get(P, ()) if frm == R and b > block and t != tx and v > 0]

    # ---- flags that need no funder (recorded for every row, reported for class 6)
    if P in c.sellers:
        res['flags'].append('payer also receives x402 payments')
    i = c.acct.get(P)
    if i is None:
        res['notes'].append('payer code not read')
    elif i['code_len'] > 0:
        res['flags'].append('payer is a contract' + (' (a delegated key account)' if i.get('deleg') else ''))
    if c.unique_sellers.get(P, 0) > MANY_RECIPIENTS:
        res['flags'].append('payer paid more than 20 recipients in the week')

    # ---- escrow payer: its funders say nothing about the buyer
    if P in c.heavy_in:
        return done(5, 'payer is an escrow or batch contract (more than 20,000 incoming transfers)')
    nf = c.distinct_funders(P)
    if nf >= ESCROW_FUNDERS:
        return done(5, 'payer is an escrow or batch contract (%d distinct funders in the window)' % nf)

    # ---- flags about funders (a funder here sent a cent or more in one transfer; entry 9)
    pooled_unknown = [f for f in before if c.pooled(f) is None]
    if pooled_unknown:
        res['notes'].append('pooled test not read for %d funder(s)' % len(pooled_unknown))
    funded = [f for f, evs in before.items() if any(v >= DUST for _, v, _ in evs)]
    if any(c.pooled(f) for f in funded):
        res['flags'].append('funded straight from a pooled account')
    others = [q for q in c.sampled_payers.get(R, ()) if q != P]
    for f in funded:
        if 1 + sum(1 for q in others if f in c.funder_set(q)) >= SHARED_PURSE:
            res['flags'].append('one purse behind five or more sampled payers of the same recipient'); break
    if not funded:
        res['flags'].append('no funding found inside the 60 days')
        if before:
            res['notes'].append('only transfers of under one cent reached the payer before the payment')

    # ---- visible earlier payments P -> R (for the refund test)
    paid_to_R = [(b, v) for b, to, v, t in c.out.get(P, ()) if to == R] + [(block, amount)]

    def refund_like(b, v, transfers):
        """the same amount back, once: v equals an earlier payment P -> R and R sent that amount to P once only."""
        return any(pb <= b and pv == v for pb, pv in paid_to_R) and sum(1 for _, v2, _ in transfers if v2 == v) == 1

    unresolved = []

    # ---- 2a: R sent USDC to P before the payment
    direct = before.get(R, [])
    real = [e for e in direct if not refund_like(e[0], e[1], direct + after_from_R)]
    if real:
        return done(2, 'the recipient sent USDC to the payer before the payment', [e[2] for e in real[:3]])
    if direct:
        unresolved.append(('a refund-like transfer from the recipient before the payment', [e[2] for e in direct[:3]]))
    if R in same:
        unresolved.append(('the recipient sent USDC to the payer in the payment\'s own block; order not read', [e[2] for e in same[R][:3]]))

    # ---- 2b: R -> A -> P, both before the payment, in order, A not pooled
    r_out_cut = R in c.heavy_out
    if R not in c.out_traced:
        unresolved.append(('transfers from the recipient were not traced', []))
    else:
        first_to = {}
        first_tx = {}
        for b, to, v, t in c.out.get(R, ()):
            if v > 0 and (to not in first_to or b < first_to[to]):
                first_to[to] = b; first_tx[to] = t
        for A, evs in before.items():
            if A == R or A in PASS_THROUGH or A not in first_to:
                continue
            later = [e for e in evs if e[0] > first_to[A]]
            if not later:
                continue
            pa = c.pooled(A)
            if pa is False:
                return done(2, 'the recipient sent USDC to an account that then sent USDC to the payer, both before the payment',
                            [first_tx[A], later[-1][2]])
            if pa is None:
                unresolved.append(('a path through an account whose pooled test is not read', [first_tx[A], later[-1][2]]))
            else:
                unresolved.append(('the only path from the recipient to the payer runs through a pooled account', [first_tx[A], later[-1][2]]))
        for A, evs in same.items():
            if A != R and A not in PASS_THROUGH and A in first_to and first_to[A] < block and c.pooled(A) is not True:
                unresolved.append(('a path from the recipient whose last transfer is in the payment\'s own block; order not read', [first_tx[A], evs[0][2]]))
        if r_out_cut:
            unresolved.append(('the recipient is over the cap; its outgoing transfers are cut', []))

    # ---- 3: funded by the builder (hand table with a citation per funder)
    for f, cite in c.builders.get(R, {}).items():
        if f in before:
            return done(3, 'a funder of the payer is tied to the operator of the recipient\'s venue: ' + cite, [before[f][0][2]])

    # ---- 4: paid to buy
    real_after = [e for e in after_from_R if not refund_like(e[0], e[1], direct + after_from_R)]
    if real_after:
        return done(4, 'the recipient sent USDC to the payer after the payment and it is not a refund', [e[2] for e in real_after[:3]])
    if after_from_R:
        unresolved.append(('a refund-like transfer from the recipient after the payment', [e[2] for e in after_from_R[:3]]))
    if R in c.out_traced:
        pays = {to for b, to, v, t in c.out.get(R, ()) if v > 0}
        for b, frm, v, t in c.inn.get(P, ()):
            if b > block and t != tx and v > 0 and frm in pays and frm not in PASS_THROUGH and frm not in (P, R):
                pb = c.pooled(frm)
                if pb is False:
                    return done(4, 'an account the recipient pays sent USDC to the payer after the payment', [t])
                if pb is None:
                    unresolved.append(('an account the recipient pays sent USDC to the payer afterwards; its pooled test is not read', [t]))
    rw = c.rewards.get(R)
    if rw:
        inside = when_iso is None or (rw.get('from', '') <= when_iso[:10] <= rw.get('to', '9999'))
        if rw.get('every_payment') and inside:
            return done(4, 'the origin\'s own page says every payment earns a reward: ' + rw['cite'])
        unresolved.append(('a reward program exists at the origin; nothing shows this buyer\'s part in it: ' + rw['cite'], []))

    # ---- hand table of longer paths (entry 9): tested after classes 2, 3 and 4, so it never overrides one of them
    hp = c.paths.get(R)
    if hp and P in hp['wallets']:
        unresolved.insert(0, (hp['reason'], list(hp.get('evidence', ()))))

    # ---- 5 / 6
    if unresolved:
        res['notes'] += [u[0] for u in unresolved[1:]]
        return done(5, unresolved[0][0], unresolved[0][1])
    return done(6, 'nothing found against it')


# ------------------------------------------------------------------ files

def trace_parts(D):
    """[(mode, path, complete)] for every trace part in the pull directory."""
    parts = []
    for p in sorted(glob.glob(os.path.join(D, 'trace-*.jsonl'))):
        name = os.path.basename(p)
        mode = 'to' if name.startswith('trace-to') else 'from'
        log = p[:-6] + '.log'
        ok = False
        if os.path.exists(log):
            lines = [l for l in open(log).read().splitlines() if l.startswith('DONE')]
            ok = bool(lines) and 'complete True' in lines[-1]
        parts.append((mode, p, ok))
    return parts


def load(D, need_complete=True):
    c = Ctx()
    parts = trace_parts(D)
    missing = [p for m, p, ok in parts if not ok]
    if missing and need_complete:
        raise SystemExit('NOT RUN: trace parts not complete: ' + ', '.join(os.path.basename(p) for p in missing))
    c.in_traced = {l.strip().lower() for l in open(os.path.join(D, 'addr-to.txt')) if l.strip()}
    c.out_traced = {l.strip().lower() for l in open(os.path.join(D, 'addr-from.txt')) if l.strip()}
    f2 = os.path.join(D, 'addr-from2.txt')
    if os.path.exists(f2):
        c.out_traced |= {l.strip().lower() for l in open(f2) if l.strip()}
    count_in = collections.Counter(); count_out = collections.Counter()
    for mode, p, ok in parts:
        last = -1
        for line in open(p):
            r = json.loads(line)
            if r['b'] < last:
                raise SystemExit('block numbers go down in ' + p)
            last = r['b']
            if mode == 'to':
                c.inn[r['to']].append((r['b'], r['from'], r['v'], r['tx'])); count_in[r['to']] += 1
            else:
                c.out[r['from']].append((r['b'], r['to'], r['v'], r['tx'])); count_out[r['from']] += 1
        hv = p + '.heavy.json'
        if os.path.exists(hv):
            (c.heavy_in if mode == 'to' else c.heavy_out).update(json.load(open(hv)))
    # the cap applies to each part and then to the parts together (method.md, entry 1)
    c.heavy_in |= {a for a, n in count_in.items() if n > CAP}
    c.heavy_out |= {a for a, n in count_out.items() if n > CAP}
    # the 13 accounts left out of the early "from" passes from their first block
    pre = os.path.join(D, 'trace-from.jsonl.heavy.json')
    if os.path.exists(pre):
        c.heavy_out.update(json.load(open(pre)))
    for a in c.inn:
        c.inn[a].sort()
    for a in c.out:
        c.out[a].sort()
    rc = os.path.join(D, 'rpc-cache.json')
    if os.path.exists(rc):
        j = json.load(open(rc)); c.acct = j.get('acct', {}); c.txblock = j.get('txblock', {})
    for fn in ('sellers.jsonl', 'sellers30.jsonl'):
        for line in open(os.path.join(D, fn)):
            c.sellers.add(json.loads(line)['recipient'].lower())
    for line in open(os.path.join(D, 'buyers.jsonl')):
        r = json.loads(line); c.unique_sellers[r['sender'].lower()] = r.get('unique_sellers', 0)
    for fn, attr in (('builders.json', 'builders'), ('rewards.json', 'rewards')):
        p = os.path.join(D, fn)
        if os.path.exists(p):
            setattr(c, attr, json.load(open(p)))
    p = os.path.join(D, 'paths.json')
    if os.path.exists(p):
        for rcp, e in json.load(open(p)).items():
            if e.get('class') != 5:
                raise SystemExit('paths.json: only class 5 (unresolved) can be entered by path; got %r for %s' % (e.get('class'), rcp))
            c.paths[rcp.lower()] = {'wallets': {w.lower() for w in e['wallets']}, 'reason': e['reason'], 'evidence': list(e.get('evidence', ()))}
    return c, parts


def frames(D):
    f3 = [json.loads(l) for l in open(os.path.join(D, 'sample.jsonl'))]
    f4 = [json.loads(l) for l in open(os.path.join(D, 'pairs.jsonl'))]
    return f3, f4


def needed_rpc(c, f3, f4):
    """Accounts whose code and transaction count the classifier will ask for, and payment transactions without a block."""
    txs = set(); accts = set()
    rows = [(r['sender'].lower(), r['recipient'].lower(), r['tx_hash']) for r in f3 if r['chain'] == 'base']
    for w in f4:
        for p in w['pairs']:
            rows.append((w['wallet'].lower(), p['recipient'].lower(), p['first']['tx_hash']))
    for P, R, tx in rows:
        if tx not in c.txblock:
            txs.add(tx)
        accts.add(P)
        if P in c.heavy_in or c.distinct_funders(P) >= ESCROW_FUNDERS:
            continue
        for b, frm, v, t in c.inn.get(P, ()):
            if frm not in PASS_THROUGH and v > 0:
                accts.add(frm)
    return sorted(txs), sorted(a for a in accts if a not in c.acct)


def wilson(k, n, z=1.959964):
    if n == 0:
        return (0.0, 0.0)
    p = k / n; d = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / d
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (max(0.0, mid - half), min(1.0, mid + half))


def main():
    D = sys.argv[1]
    dry = '--dry' in sys.argv
    c, parts = load(D, need_complete=not dry)
    f3, f4 = frames(D)
    for r in f3:
        if r['chain'] == 'base':
            c.sampled_payers[r['recipient'].lower()].add(r['sender'].lower())
    for w in f4:
        for p in w['pairs']:
            c.sampled_payers[p['recipient'].lower()].add(w['wallet'].lower())
    txs, accts = needed_rpc(c, f3, f4)
    if dry:
        print('trace parts:')
        for m, p, ok in parts:
            print('  ', 'complete  ' if ok else 'NOT DONE  ', os.path.basename(p))
        print('transfers loaded: to', sum(len(v) for v in c.inn.values()), 'from', sum(len(v) for v in c.out.values()))
        print('heavy as receiver', len(c.heavy_in), 'heavy as sender', len(c.heavy_out))
        print('RPC still to read: payment transactions', len(txs), 'accounts', len(accts))
        json.dump({'txs': txs, 'accts': accts}, open(os.path.join(D, 'rpc-needed.json'), 'w'))
        print('DRY: nothing classified')
        return
    if txs or accts:
        raise SystemExit('NOT RUN: RPC cache incomplete (%d transactions, %d accounts); run rpc_cache.py first' % (len(txs), len(accts)))
    for name, flag in (('classified', True), ('classified-second-reading', False)):
        c.deleg_is_contract = flag
        out_dir = os.path.join(D, name); os.makedirs(out_dir, exist_ok=True)
        rows3 = []
        for r in f3:
            if r['chain'] != 'base':
                rows3.append({'id': r['id'], 'cls': 7, 'reason': 'not traced (' + r['chain'] + ')', 'amount': r['amount'], 'flags': [], 'notes': [], 'evidence': []})
                continue
            v = classify_payment(c, r['sender'], r['recipient'], r['tx_hash'], r['amount'], r['block_timestamp'])
            v.update({'id': r['id'], 'payer': r['sender'].lower(), 'recipient': r['recipient'].lower(), 'tx': r['tx_hash'],
                      'amount': r['amount'], 'when': r['block_timestamp'], 'service': r.get('facilitator_id')})
            rows3.append(v)
        with open(os.path.join(out_dir, 'f3.jsonl'), 'w') as f:
            for v in rows3:
                f.write(json.dumps(v) + '\n')
        rows4 = []
        for w in f4:
            pv = []
            for p in w['pairs']:
                fr = p['first']
                v = classify_payment(c, w['wallet'], p['recipient'], fr['tx_hash'], fr['amount'], fr['block_timestamp'])
                v.update({'recipient': p['recipient'].lower(), 'tx': fr['tx_hash'], 'amount': fr['amount'], 'when': fr['block_timestamp']})
                pv.append(v)
            cl = [v['cls'] for v in pv]
            verdict = 'ruled out' if cl and all(x in (1, 2, 3, 4) for x in cl) else ('nothing found against it' if 6 in cl else 'unresolved')
            rows4.append({'wallet': w['wallet'].lower(), 'verdict': verdict, 'pairs': pv})
        with open(os.path.join(out_dir, 'f4.jsonl'), 'w') as f:
            for v in rows4:
                f.write(json.dumps(v) + '\n')
        # audit draws and counts (for the audit step; not for use before it)
        rnd = random.Random(SEED)
        ruled = [v for v in rows3 if v['cls'] in (2, 3, 4)]
        left = [v for v in rows3 if v['cls'] == 6]
        audit = {'ruled_out': [v['id'] for v in (ruled if len(ruled) <= 30 else rnd.sample(ruled, 30))],
                 'nothing_found': [v['id'] for v in (left if len(left) <= 30 else rnd.sample(left, 30))]}
        json.dump(audit, open(os.path.join(out_dir, 'audit-draw.json'), 'w'), indent=1)
        n_base = sum(1 for v in rows3 if v['cls'] != 7)
        summ = {'written_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'f3_rows': len(rows3), 'f3_base': n_base, 'f3': {}, 'f4': {},
                'note': 'counts before the audit; not for use',
                    'reading': 'the rule as fixed' if flag else 'second reading: delegated key accounts are not pooled'}
        for k in range(1, 8):
            rs = [v for v in rows3 if v['cls'] == k]
            lo, hi = wilson(len(rs), n_base) if k != 7 else (None, None)
            summ['f3'][str(k)] = {'rows': len(rs), 'dollars': round(sum(v['amount'] for v in rs) / 1e6, 6), 'ci95': [lo, hi]}
        for verdict in ('ruled out', 'nothing found against it', 'unresolved'):
            summ['f4'][verdict] = sum(1 for v in rows4 if v['verdict'] == verdict)
        json.dump(summ, open(os.path.join(out_dir, 'summary.json'), 'w'), indent=1)
        print('classified', len(rows3), 'payments and', len(rows4), 'wallets ->', out_dir, '(counts in summary.json, not for use before the audit)')




if __name__ == '__main__':
    main()
