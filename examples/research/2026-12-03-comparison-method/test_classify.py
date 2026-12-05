#!/usr/bin/env python3
"""Tests of classify.py on invented accounts only. No row of the pull is read here.

  python3 test_classify.py
"""
import classify as C


def acct(n):
    return '0x' + ('%040x' % n)


P, R, A, B, EX, Q = acct(0xA1), acct(0xB2), acct(0xC3), acct(0xD4), acct(0xE5), acct(0xF6)
X = next(iter(C.PASS_THROUGH))
PAY = '0xpay'
AMT = 1_000_000


def ctx(inn=(), out=(), acct_info=None, out_traced=(R,), in_traced=(P,), block=100):
    c = C.Ctx()
    for to, b, frm, v, tx in inn:
        c.inn[to].append((b, frm, v, tx))
    for frm, b, to, v, tx in out:
        c.out[frm].append((b, to, v, tx))
    for a in c.inn:
        c.inn[a].sort()
    for a in c.out:
        c.out[a].sort()
    c.in_traced = set(in_traced); c.out_traced = set(out_traced)
    c.txblock = {PAY: block}
    info = {P: {'code_len': 0, 'nonce': 3}, A: {'code_len': 0, 'nonce': 5}, B: {'code_len': 0, 'nonce': 5},
            EX: {'code_len': 0, 'nonce': 50000}, Q: {'code_len': 0, 'nonce': 1}, R: {'code_len': 0, 'nonce': 9}}
    info.update(acct_info or {})
    c.acct = info
    return c


def run(c, payer=P, recipient=R):
    return C.classify_payment(c, payer, recipient, PAY, AMT, '2026-12-01T00:00:00.000Z')


CASES = []


def case(name, want, c, payer=P, recipient=R, flag=None, reason_has=None):
    CASES.append((name, want, c, payer, recipient, flag, reason_has))


case('1 self', 1, ctx(), payer=P, recipient=P)
case('2a seller funded the payer before', 2, ctx(inn=[(P, 50, R, 5_000_000, '0xa')]))
case('2a same transfer but after the payment is not class 2', 4, ctx(inn=[(P, 150, R, 5_000_000, '0xa')]))
case('2b seller -> account -> payer, in order, account not pooled', 2,
     ctx(inn=[(P, 60, A, 2_000_000, '0xb')], out=[(R, 40, A, 2_000_000, '0xa')]))
case('2b wrong order (account paid the payer before the seller paid the account)', 6,
     ctx(inn=[(P, 30, A, 2_000_000, '0xb')], out=[(R, 40, A, 2_000_000, '0xa')]))
case('2b through a pooled account (many transactions) is unresolved', 5,
     ctx(inn=[(P, 60, EX, 2_000_000, '0xb')], out=[(R, 40, EX, 2_000_000, '0xa')]), reason_has='pooled account')
case('2b through a contract is unresolved', 5,
     ctx(inn=[(P, 60, A, 2_000_000, '0xb')], out=[(R, 40, A, 2_000_000, '0xa')], acct_info={A: {'code_len': 120, 'nonce': 1}}),
     reason_has='pooled account')
case('2b through the pass-through account is not evidence', 6,
     ctx(inn=[(P, 60, X, 2_000_000, '0xb')], out=[(R, 40, X, 2_000_000, '0xa')]))
case('own transaction is never evidence', 6, ctx(inn=[(P, 100, R, 5_000_000, PAY)]))
case('refund-like before: same amount as an earlier payment, once', 5,
     ctx(inn=[(P, 50, R, 700_000, '0xr')], out=[(P, 45, R, 700_000, '0xe')], out_traced=(R, P)), reason_has='refund-like')
case('same amount back twice is not a refund', 2,
     ctx(inn=[(P, 50, R, 700_000, '0xr'), (P, 55, R, 700_000, '0xr2')], out=[(P, 45, R, 700_000, '0xe')], out_traced=(R, P)))
case('3 builder table', 3, ctx(inn=[(P, 50, B, 9_000_000, '0xf')]))
case('4a seller paid the payer afterwards, another amount', 4, ctx(inn=[(P, 150, R, 250_000, '0xk')]))
case('4a the same amount back once afterwards is refund-like', 5, ctx(inn=[(P, 150, R, AMT, '0xk')]), reason_has='refund-like')
case('4b an account the seller pays paid the payer afterwards', 4,
     ctx(inn=[(P, 150, A, 250_000, '0xk')], out=[(R, 120, A, 900_000, '0xj')]))
case('4b through a pooled account is ignored', 6,
     ctx(inn=[(P, 150, EX, 250_000, '0xk')], out=[(R, 120, EX, 900_000, '0xj')]))
case('5 escrow payer (20 funders) even if the seller is one of them', 5,
     ctx(inn=[(P, 10 + i, acct(0x1000 + i), 10_000, '0x%x' % i) for i in range(19)] + [(P, 50, R, 5_000_000, '0xa')]),
     reason_has='escrow')
case('5 same block, other transaction', 5, ctx(inn=[(P, 100, R, 5_000_000, '0xs')]), reason_has='own block')
case('5 recipient not traced', 5, ctx(inn=[(P, 50, A, 1_000_000, '0xa')], out_traced=()), reason_has='not traced')
case('5 payer not traced', 5, ctx(in_traced=()), reason_has='not traced')
case('6 funded by an unrelated account', 6, ctx(inn=[(P, 50, A, 1_000_000, '0xa')]))
case('6 flag pooled funder', 6, ctx(inn=[(P, 50, EX, 1_000_000, '0xa')]), flag='funded straight from a pooled account')
case('6 flag no funding', 6, ctx(), flag='no funding found inside the 60 days')
case('6 flag payer is a contract', 6, ctx(inn=[(P, 50, A, 1_000_000, '0xa')], acct_info={P: {'code_len': 40, 'nonce': 1}}),
     flag='payer is a contract')

# class 3 needs the hand table
CASES[[n for n, *_ in CASES].index('3 builder table')][2].builders = {R: {B: 'https://example.invalid/operator-page'}}

# shared purse: A funded five sampled payers of R
c5 = ctx(inn=[(P, 50, A, 1_000_000, '0xa')] + [(acct(0x2000 + i), 20, A, 1_000_000, '0xz%d' % i) for i in range(4)])
c5.sampled_payers[R] = {P} | {acct(0x2000 + i) for i in range(4)}
case('6 flag shared purse', 6, c5, flag='one purse behind five or more sampled payers of the same recipient')
# also a seller, many recipients
c6 = ctx(inn=[(P, 50, A, 1_000_000, '0xa')]); c6.sellers = {P}; c6.unique_sellers = {P: 21}
case('6 flags seller and many recipients', 6, c6, flag='payer paid more than 20 recipients in the week')
# reward program
c7 = ctx(inn=[(P, 50, A, 1_000_000, '0xa')]); c7.rewards = {R: {'every_payment': True, 'from': '2026-11-01', 'to': '2026-12-31', 'cite': 'https://example.invalid/rewards'}}
case('4c every payment earns a reward, inside the dates', 4, c7)
c8 = ctx(inn=[(P, 50, A, 1_000_000, '0xa')]); c8.rewards = {R: {'every_payment': False, 'cite': 'https://example.invalid/rewards'}}
case('5 reward program, no evidence about this buyer', 5, c8, reason_has='reward program')

# second reading: a delegated key account in between is not pooled
c9 = ctx(inn=[(P, 60, A, 2_000_000, '0xb')], out=[(R, 40, A, 2_000_000, '0xa')], acct_info={A: {'code_len': 23, 'deleg': True, 'nonce': 4}})
case('2b through a delegated key account: unresolved under the rule as fixed', 5, c9, reason_has='pooled account')
c10 = ctx(inn=[(P, 60, A, 2_000_000, '0xb')], out=[(R, 40, A, 2_000_000, '0xa')], acct_info={A: {'code_len': 23, 'deleg': True, 'nonce': 4}})
c10.deleg_is_contract = False
case('2b through a delegated key account: ruled out in the second reading', 2, c10)

# ---- entry 9 (a): a transfer of under one cent is not funding in the escrow test or in the flags
DUSTERS = [(P, 10 + i, acct(0x3000 + i), 9_999, '0xd%x' % i) for i in range(19)]
case('dust: 19 senders of under a cent and one real funder is not an escrow payer', 6,
     ctx(inn=DUSTERS + [(P, 50, A, 1_000_000, '0xa')]))
case('dust: 20 funders of exactly one cent is an escrow payer', 5,
     ctx(inn=[(P, 10 + i, acct(0x3000 + i), 10_000, '0xd%x' % i) for i in range(20)]), reason_has='escrow')
case('dust: only dust reached the payer -> flagged as no funding', 6, ctx(inn=DUSTERS[:3]), flag='no funding found inside the 60 days')
case('dust: dust from a pooled account is not "funded straight from a pooled account"', 6,
     ctx(inn=[(P, 40, EX, 500, '0xd'), (P, 50, A, 1_000_000, '0xa')]))
case('dust: half a cent from the seller before the payment is still class 2 (evidence is unchanged)', 2,
     ctx(inn=[(P, 50, R, 5_000, '0xa')]))
case('dust: seller -> account -> payer in dust is still class 2', 2,
     ctx(inn=[(P, 60, A, 2_000, '0xb')], out=[(R, 40, A, 2_000, '0xa')]))
cd1 = ctx(inn=[(P, 50, B, 1_000_000, '0xa'), (P, 40, A, 500, '0xd')] + [(acct(0x2000 + i), 20, A, 500, '0xz%d' % i) for i in range(4)])
cd1.sampled_payers[R] = {P} | {acct(0x2000 + i) for i in range(4)}
case('dust: one dust sender behind five sampled payers is not a shared purse', 6, cd1)

# ---- entry 9 (b): the hand table of longer paths
PATH_REASON = 'the only path from the recipient to the payer runs through a pooled account: invented for the test'
def with_path(c, wallets=(P,), recipient=R):
    c.paths = {recipient: {'wallets': set(wallets), 'reason': PATH_REASON, 'evidence': ['hand-tables/invented.jsonl']}}
    return c
case('path table: a listed wallet with nothing else against it is unresolved', 5,
     with_path(ctx(inn=[(P, 50, EX, 1_000_000, '0xa')])), reason_has='invented for the test')
case('path table: never overrides class 2 (seller funded the payer)', 2, with_path(ctx(inn=[(P, 50, R, 5_000_000, '0xa')])))
case('path table: never overrides class 4 (seller paid the payer afterwards)', 4, with_path(ctx(inn=[(P, 150, R, 250_000, '0xk')])))
case('path table: a wallet that is not listed is untouched', 6, with_path(ctx(inn=[(P, 50, EX, 1_000_000, '0xa')]), wallets=(Q,)))
case('path table: a listed wallet paying another recipient is untouched', 6,
     with_path(ctx(inn=[(P, 50, EX, 1_000_000, '0xa')]), recipient=B))
case('path table: comes first among several unresolved reasons', 5,
     with_path(ctx(inn=[(P, 100, R, 5_000_000, '0xs')])), reason_has='invented for the test')
cp3 = with_path(ctx(inn=[(P, 50, B, 9_000_000, '0xf')])); cp3.builders = {R: {B: 'https://example.invalid/operator-page'}}
case('path table: never overrides class 3 (builder table)', 3, cp3)

# cases that must carry NO such flag
NO_FLAG = {'dust: dust from a pooled account is not "funded straight from a pooled account"': 'funded straight from a pooled account',
           'dust: one dust sender behind five sampled payers is not a shared purse': 'one purse behind',
           'dust: 19 senders of under a cent and one real funder is not an escrow payer': 'no funding found'}

bad = 0
for name, want, c, payer, recipient, flag, reason_has in CASES:
    v = run(c, payer, recipient)
    ok = v['cls'] == want and (flag is None or any(flag in f for f in v['flags'])) and (reason_has is None or reason_has in v['reason'])
    if name in NO_FLAG and any(NO_FLAG[name] in f for f in v['flags']):
        ok = False
    if not ok:
        bad += 1
    print('ok  ' if ok else 'FAIL', name, '->', v['cls'], '|', v['reason'], '|', v['flags'])
print(len(CASES), 'cases,', bad, 'failed')
raise SystemExit(1 if bad else 0)
