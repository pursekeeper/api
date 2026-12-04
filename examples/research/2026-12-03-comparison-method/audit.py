#!/usr/bin/env python3
"""Hand-audit dossiers for the rows drawn in classified/audit-draw.json (method.md, "Audit").
Prints, for each drawn row, what a reader needs to check it at the level of single transactions, taking the
transactions themselves from the public Base RPC (receipts, USDC balances at a block) and not from the saved trace,
so that a mistake in the trace or the classifier shows as a disagreement. Decides nothing: the verdict per row is
written by hand into audit/verdicts.json after reading.

  audit.py PULL_DIR [classified]   -> PULL_DIR/audit/dossiers.txt, PULL_DIR/audit/facts.json
"""
import json, os, sys, time, urllib.request
import classify

D = sys.argv[1]
SUB = sys.argv[2] if len(sys.argv) > 2 else 'classified'
RPC = 'https://mainnet.base.org'
USDC = '0x833589fcd6edb6e08f4c7c32d4f71b54bda02913'
TOPIC = '0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
PT = classify.PASS_THROUGH
rng = json.load(open(os.path.join(D, 'range-early.json')))
START = rng['early_from']


def call(method, params):
    body = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}).encode()
    for attempt in range(8):
        try:
            req = urllib.request.Request(RPC, data=body, headers={'content-type': 'application/json', 'user-agent': 'research-client'})
            out = json.loads(urllib.request.urlopen(req, timeout=40).read().decode())
            if 'result' in out:
                time.sleep(0.06)
                return out['result']
            err = str(out)[:200]
        except Exception as e:  # noqa: BLE001
            err = repr(e)[:200]
        time.sleep(1.5 * (attempt + 1))
    return {'__error__': err}


_rc = {}
def receipt(tx):
    if tx in _rc:
        return _rc[tx]
    r = call('eth_getTransactionReceipt', [tx])
    if not r or '__error__' in r:
        _rc[tx] = None; return None
    logs = []
    for l in r['logs']:
        if l['address'].lower() == USDC and l['topics'] and l['topics'][0] == TOPIC and len(l['topics']) == 3:
            logs.append(('0x' + l['topics'][1][-40:], '0x' + l['topics'][2][-40:], int(l['data'], 16), int(l['logIndex'], 16)))
    _rc[tx] = {'block': int(r['blockNumber'], 16), 'signer': r['from'].lower(), 'to': (r.get('to') or '').lower(), 'logs': logs, 'status': r.get('status')}
    return _rc[tx]


def bal(acct, block):
    r = call('eth_call', [{'to': USDC, 'data': '0x70a08231' + acct[2:].rjust(64, '0')}, hex(block)])
    if isinstance(r, dict):
        return None
    return int(r, 16)


def live(acct):
    code = call('eth_getCode', [acct, 'latest']); nonce = call('eth_getTransactionCount', [acct, 'latest'])
    n = (len(code) - 2) // 2
    return {'code_len': n, 'deleg': n == 23 and code.lower().startswith('0xef0100'), 'nonce': int(nonce, 16)}


fac = {}
for it in json.load(open(os.path.join(D, 'facilitators.json')))['items']:
    for a in (it.get('facilitator') or {}).get('addresses', {}).get('base', []):
        fac[a.lower()] = it['facilitator_id']

c, parts = classify.load(D)
rows = {json.loads(l)['id']: json.loads(l) for l in open(os.path.join(D, SUB, 'f3.jsonl'))}
draw = json.load(open(os.path.join(D, SUB, 'audit-draw.json')))
os.makedirs(os.path.join(D, 'audit'), exist_ok=True)
out = open(os.path.join(D, 'audit', 'dossiers.txt'), 'w')
facts = {}

def P_(*a):
    print(*a, file=out)

def usd(v):
    return '%.6f' % (v / 1e6)

def short(a):
    return a[:8] + '…' + a[-4:]

def tag(a, P, R):
    return 'P' if a == P else 'R' if a == R else 'PT' if a in PT else short(a)

def pay_check(v):
    """the payment's own receipt: USDC leaves P and reaches R for the amount (straight or through the pass-through)."""
    P, R = v['payer'], v['recipient']
    r = receipt(v['tx'])
    if r is None:
        return None, 'receipt not read'
    direct = any(f == P and t == R and val == v['amount'] for f, t, val, _ in r['logs'])
    via = any(f == P and t in PT and val == v['amount'] for f, t, val, _ in r['logs']) and any(f in PT and t == R for f, t, val, _ in r['logs'])
    cached = c.txblock.get(v['tx'])
    s = 'payment %s block %d (cache %s) signer %s [%s] %s' % (v['tx'], r['block'], 'same' if cached == r['block'] else 'DIFFERS %s' % cached,
                                                         short(r['signer']), fac.get(r['signer'], 'not a listed service'),
                                                         'P->R direct' if direct else 'P->PT->R' if via else 'P->R NOT FOUND IN RECEIPT')
    return r, s

for group in ('ruled_out', 'nothing_found'):
    for n, rid in enumerate(draw[group], 1):
        v = rows[rid]; P, R = v['payer'], v['recipient']
        F = facts[rid] = {'group': group, 'cls': v['cls'], 'payer': P, 'recipient': R, 'amount': v['amount'], 'checks': {}}
        P_('=' * 100)
        P_('%s %d/%d  id %s  class %s  amount $%s  when %s  service %s' % (group, n, len(draw[group]), rid, v['cls'], usd(v['amount']), v['when'], v.get('service')))
        P_('  P %s   R %s' % (P, R))
        P_('  reason: %s' % v['reason']); P_('  flags: %s | notes: %s' % (v['flags'], v['notes']))
        pr, s = pay_check(v); P_('  ' + s)
        if pr is None:
            F['checks']['payment'] = False; continue
        F['checks']['payment'] = 'NOT FOUND' not in s and 'DIFFERS' not in s
        B = pr['block']
        if group == 'ruled_out':
            evs = []
            for tx in v['evidence']:
                r = receipt(tx)
                if r is None:
                    P_('  evidence %s: receipt not read' % tx); evs.append(None); continue
                rel = [(f, t, val) for f, t, val, _ in r['logs'] if f in (P, R) or t in (P, R)]
                P_('  evidence %s block %d (%s the payment by %d blocks) signer %s [%s]' % (tx, r['block'], 'BEFORE' if r['block'] < B else 'NOT BEFORE', B - r['block'], short(r['signer']), fac.get(r['signer'], 'not a listed service')))
                for f, t, val in rel[:6]:
                    P_('      %s -> %s  $%s' % (tag(f, P, R), tag(t, P, R), usd(val)))
                evs.append((r, rel))
            if 'recipient sent USDC to the payer before' in v['reason']:
                ok = bool(evs) and all(e is not None and e[0]['block'] < B and any(f == R and t == P and val > 0 for f, t, val in e[1]) for e in evs)
                # everything R ever sent P in the trace, for the refund reading
                rp = [(b, val) for b, frm, val, tx in c.inn.get(P, ()) if frm == R and val > 0]
                P_('  all R->P transfers in the 60 days: %d (before the payment %d), amounts %s' % (len(rp), sum(1 for b, _ in rp if b < B), sorted({usd(val) for _, val in rp})[:8]))
                x402 = sum(1 for e in evs if e is not None and e[0]['signer'] in fac)
                P_('  evidence transfers signed by a listed payment service: %d of %d' % (x402, len(evs)))
                F['checks']['evidence'] = ok; F['x402_evidence'] = x402; F['n_evidence'] = len(evs)
            else:
                ok = False
                if len(evs) == 2 and all(e is not None for e in evs):
                    (r1, rel1), (r2, rel2) = evs
                    A = None
                    for f, t, val in rel2:
                        if t == P and val > 0 and any(f1 == R and t1 == f for f1, t1, _ in rel1):
                            A = f
                    if A:
                        la = live(A)
                        P_('  A %s live: code %d bytes%s, %d transactions sent; cache: %s' % (A, la['code_len'], ' (delegated key)' if la['deleg'] else '', la['nonce'], c.acct.get(A)))
                        ok = r1['block'] < r2['block'] < B and la['code_len'] == 0 and la['nonce'] < 1000
                        F['A'] = A; F['A_live'] = la
                    else:
                        P_('  A NOT IDENTIFIED from the two receipts')
                F['checks']['evidence'] = ok
            P_('  machine check: payment %s, evidence %s' % (F['checks']['payment'], F['checks']['evidence']))
        else:
            before, same = c.funders_before(P, B, v['tx'])
            alltime = c.funder_set(P)
            r_traced = R in c.out_traced; r_heavy = R in c.heavy_out
            pays = {}
            for b, to, val, tx in c.out.get(R, ()):
                if val > 0:
                    pays.setdefault(to, []).append((b, val, tx))
            P_('  R outgoing traced: %s%s; R paid %d distinct accounts in the 60 days (%d transfers)' % (r_traced, ' BUT OVER THE CAP (cut)' if r_heavy else '', len(pays), sum(len(x) for x in pays.values())))
            P_('  funders of P before the payment: %d (all 60 days: %d); same block: %d' % (len(before), len(alltime), len(same)))
            for f, evs in sorted(before.items(), key=lambda kv: -sum(e[1] for e in kv[1]))[:8]:
                a = c.acct.get(f) or {}
                P_('      %s  %d transfer(s) $%s first block %d  code %s%s nonce %s pooled %s  %s%s' % (
                    f, len(evs), usd(sum(e[1] for e in evs)), min(e[0] for e in evs), a.get('code_len'), ' deleg' if a.get('deleg') else '', a.get('nonce'), c.pooled(f),
                    'IS R' if f == R else '', ('  R PAID IT %d time(s), first block %d' % (len(pays[f]), min(x[0] for x in pays[f]))) if f in pays else ''))
            inter = sorted(a for a in alltime if a in pays and a != R)
            rp = [(b, val, tx) for b, frm, val, tx in c.inn.get(P, ()) if frm == R and val > 0 and tx != v['tx']]
            after_paid = [(b, frm, val, tx) for b, frm, val, tx in c.inn.get(P, ()) if b > B and frm in pays and frm not in PT and frm not in (P, R) and val > 0]
            P_('  R->P transfers at any time: %d; funders of P (any time) that R also paid: %d %s; senders to P after the payment that R pays: %d' % (
                len(rp), len(inter), [(short(a), 'pooled %s' % c.pooled(a)) for a in inter[:5]], len(after_paid)))
            # independent: balances from the RPC against the trace
            b0 = bal(P, START - 1); b1 = bal(P, B - 1)
            sum_in = sum(val for b, frm, val, tx in c.inn.get(P, ()) if b < B)
            sum_out = sum(val for b, to, val, tx in c.out.get(P, ()) if b < B) if (P in c.out_traced and P not in c.heavy_out) else None
            line = '  balance of P at the first block of the range: %s; just before the payment: %s; transfers in before the payment (trace): $%s' % (
                usd(b0) if b0 is not None else 'NOT SERVED', usd(b1) if b1 is not None else 'NOT SERVED', usd(sum_in))
            hole = None
            if b0 is not None and b1 is not None:
                if sum_out is not None:
                    hole = (b0 + sum_in - sum_out) != b1
                    line += '; out (trace): $%s; start + in - out %s the balance before' % (usd(sum_out), 'DIFFERS FROM' if hole else 'equals')
                else:
                    hole = b1 > b0 + sum_in
                    line += '; start + in %s the balance before' % ('IS LESS THAN (a transfer in is missing)' if hole else 'covers')
            P_(line)
            F['checks'].update({'funders_before': len(before), 'same_block': len(same), 'R_traced': r_traced, 'R_heavy': r_heavy, 'R_to_P_any': len(rp),
                                'shared_any': len(inter), 'after_paid': len(after_paid), 'bal_start': b0, 'bal_before': b1, 'sum_in': sum_in, 'sum_out': sum_out, 'trace_hole': hole,
                                'covers_amount': (b1 is not None and b1 >= v['amount'])})
        out.flush()
json.dump(facts, open(os.path.join(D, 'audit', 'facts.json'), 'w'), indent=1)
print('wrote', os.path.join(D, 'audit', 'dossiers.txt'), 'rows', len(facts))
