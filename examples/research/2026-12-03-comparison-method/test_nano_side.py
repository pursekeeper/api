#!/usr/bin/env python3
"""Tests for nano_side.classify on invented accounts only (never a real address). Run: python3 test_nano_side.py"""
from nano_side import classify, drop_venue_checkouts, DAY, DUST

T = 1_800_000_000
POOL = {'pool_x'}


def pooled(a):
    return a in POOL


def H(**kw):
    out = {}
    for a, v in kw.items():
        out[a] = {'recv': v.get('recv', []), 'send': v.get('send', []), 'complete': v.get('complete', True)}
    return out


def row(P='buyer', R='seller', t=T, amount=1.0):
    return {'P': P, 'R': R, 't': t, 'amount': amount}


CASES = []


def case(name, want, r, h, builder=frozenset()):
    CASES.append((name, want, r, h, set(builder)))


case('self', 1, row(P='a', R='a'), H(a={}))
case('payer history missing', 5, row(), H(seller={}))
case('payer history incomplete', 5, row(), H(buyer={'complete': False}, seller={}))
case('payer is pooled', 5, row(P='pool_x'), H(pool_x={}, seller={}))
case('escrow: twenty funders', 5, row(),
     H(buyer={'recv': [(T - DAY - i, 'f%d' % i, 1.0) for i in range(20)]}, seller={}))
case('nineteen funders is not an escrow', 6, row(),
     H(buyer={'recv': [(T - DAY - i, 'f%d' % i, 1.0) for i in range(19)]}, seller={}))
case('twenty dust funders is not an escrow', 6, row(),
     H(buyer={'recv': [(T - DAY - i, 'f%d' % i, DUST / 10) for i in range(25)]}, seller={}))
case('seller funded the payer directly', 2, row(),
     H(buyer={'recv': [(T - DAY, 'seller', 0.5)]}, seller={'send': [(T - DAY, 'buyer', 0.5)]}))
case('seller funded the payer with dust: still class 2', 2, row(),
     H(buyer={'recv': [(T - DAY, 'seller', 0.000001)]}, seller={}))
case('seller funded the payer AFTER the payment only: class 4', 4, row(),
     H(buyer={'recv': [(T - DAY, 'other', 2.0), (T + DAY, 'seller', 0.3)]}, seller={}))
case('seller sent the same amount back once: refund-like, unresolved', 5, row(amount=1.0),
     H(buyer={'recv': [(T - DAY, 'other', 2.0), (T + DAY, 'seller', 1.0)]}, seller={}))
case('seller funded the payer 61 days before: outside the window', 6, row(),
     H(buyer={'recv': [(T - 61 * DAY, 'seller', 5.0), (T - DAY, 'other', 2.0)]}, seller={}))
case('two hops through a plain account', 2, row(),
     H(buyer={'recv': [(T - DAY, 'mid', 1.0)]}, mid={'recv': [(T - 2 * DAY, 'seller', 1.0)]}, seller={}))
case('two hops in the wrong order', 6, row(),
     H(buyer={'recv': [(T - 2 * DAY, 'mid', 1.0)]}, mid={'recv': [(T - DAY, 'seller', 1.0)]}, seller={}))
case('two hops through a pooled account: unresolved', 5, row(),
     H(buyer={'recv': [(T - DAY, 'pool_x', 1.0)]}, pool_x={'recv': [(T - 2 * DAY, 'seller', 1.0)]}, seller={}))
case('payer is the builder', 3, row(P='founder'), H(founder={'recv': [(T - DAY, 'other', 1.0)]}, seller={}), {'founder'})
case('builder funded the payer', 3, row(), H(buyer={'recv': [(T - DAY, 'founder', 1.0)]}, seller={}), {'founder'})
case('builder funded the payer two hops back', 3, row(),
     H(buyer={'recv': [(T - DAY, 'mid', 1.0)]}, mid={'recv': [(T - 2 * DAY, 'founder', 1.0)]}, seller={}), {'founder'})
case('builder funded the payer after the payment: nothing found', 6, row(),
     H(buyer={'recv': [(T - DAY, 'other', 1.0), (T + DAY, 'founder', 1.0)]}, seller={}), {'founder'})
case('seller before builder in the order', 2, row(),
     H(buyer={'recv': [(T - DAY, 'seller', 1.0), (T - DAY, 'founder', 1.0)]}, seller={}), {'founder'})
case('an account the seller pays sent to the payer afterwards', 4, row(),
     H(buyer={'recv': [(T - DAY, 'other', 2.0), (T + DAY, 'helper', 0.2)]}, seller={'send': [(T - 3 * DAY, 'helper', 1.0)]}))
case('a pooled account the seller pays sent to the payer afterwards: not class 4', 6, row(),
     H(buyer={'recv': [(T - DAY, 'other', 2.0), (T + DAY, 'pool_x', 0.2)]}, seller={'send': [(T - 3 * DAY, 'pool_x', 1.0)]}))
case('funded at the same second as the payment: unresolved', 5, row(),
     H(buyer={'recv': [(T, 'other', 2.0)]}, seller={}))
case('funded straight from a pooled account: class 6 with the flag', 6, row(),
     H(buyer={'recv': [(T - DAY, 'pool_x', 2.0)]}, pool_x={}, seller={}))
case('no funding in the 60 days: class 6 with the flag', 6, row(), H(buyer={'recv': [(T - 90 * DAY, 'other', 9.0)]}, seller={}))
case('payee history incomplete and nothing else found: unresolved', 5, row(),
     H(buyer={'recv': [(T - DAY, 'other', 2.0)]}, seller={'complete': False}))

bad = 0
for name, want, r, h, b in CASES:
    c, why, flags = classify(r, h, pooled, b)
    ok = c == want
    bad += not ok
    print('%s  %-70s class %d (%s) %s' % ('ok  ' if ok else 'FAIL', name, c, why, flags or ''))
c, why, flags = classify(row(), H(buyer={'recv': [(T - DAY, 'pool_x', 2.0)]}, pool_x={}, seller={}), pooled, set())
bad += flags != ['funded straight from a pooled account']
c, why, flags = classify(row(), H(buyer={'recv': [(T - 90 * DAY, 'other', 9.0)]}, seller={}), pooled, set())
bad += flags != ['no funding found in the 60 days']
# entry 22: a door payment that came from a venue checkout address is the venue row already
door = [{'P': 'checkout_1', 'R': 'door_a', 'gross': 1.0}, {'P': 'stranger', 'R': 'door_a', 'gross': 0.5}, {'P': 'checkout_2', 'R': 'door_b', 'gross': 0.2}]
kept, dropped = drop_venue_checkouts(door, {'checkout_1', 'checkout_2', 'checkout_unused'})
ok = [r['P'] for r in kept] == ['stranger'] and [r['P'] for r in dropped] == ['checkout_1', 'checkout_2']
bad += not ok
print('%s  %-70s' % ('ok  ' if ok else 'FAIL', 'door rows from a venue checkout are dropped, a stranger is kept'))
kept, dropped = drop_venue_checkouts(door, set())
ok = len(kept) == 3 and not dropped
bad += not ok
print('%s  %-70s' % ('ok  ' if ok else 'FAIL', 'no checkout list: every door row is kept'))
# entry 23 (2026-12-08), written before run 3
from nano_side import date_by_send, read_known, apply_moves
EXTRA = 0
def check(name, ok):
    global bad, EXTRA
    EXTRA += 1; bad += not ok
    print('%s  %-70s' % ('ok  ' if ok else 'FAIL', name))
# (a) a door payment is dated by its send block
recs = [{'hash': 'r1', 'P': 'p1', 'amount': 15.0, 't_recv': T + 50 * DAY}, {'hash': 'r2', 'P': 'p2', 'amount': 0.1, 't_recv': T + 51 * DAY},
        {'hash': 'r3', 'P': 'p3', 'amount': 0.2, 't_recv': T + 52 * DAY}]
rows_, undated = date_by_send(recs, {'r1': 's1', 'r2': 's2'}, {'s1': T, 's2': T + 51 * DAY - 5}, T + 45 * DAY, T + 60 * DAY)
check('a transfer sent before the window and pocketed inside it is not a row of the window', [r['P'] for r in rows_] == ['p2'])
check('the row carries the send time, and the pocketing time beside it', rows_[0]['t'] == T + 51 * DAY - 5 and rows_[0]['t_recv'] == T + 51 * DAY)
check('a receipt whose send cannot be dated is left out and counted', undated == 1)
# (b) an account that is the builder is class 3 even when it is pooled or has twenty funders
h20 = H(buyer={'recv': [(T - DAY - i, 'f%d' % i, 1.0) for i in range(25)]}, seller={})
check('builder account with twenty-five funders: class 3, not unresolved', classify(row(), h20, pooled, {'buyer'})[0] == 3)
check('the same account when it is not the builder stays unresolved', classify(row(), h20, pooled, set())[0] == 5)
check('a pooled account that is the builder: class 3', classify(row(P='pool_x'), H(pool_x={}, seller={}), pooled, {'pool_x'})[0] == 3)
check('a builder account funded by the payee and not busy is still class 2 (order unchanged)',
      classify(row(), H(buyer={'recv': [(T - DAY, 'seller', 1.0)]}, seller={}), pooled, {'buyer'})[0] == 2)
# (c) the hand table: one party under two accounts, a busy wallet that is not a pool, a row moved by hand
same, not_pooled, moves = read_known({'same_party': [{'accounts': ['seller', 'seller_faucet']}], 'not_pooled': [{'account': 'pool_x'}],
                                      'move': [{'match': {'P': 'hired', 'R': 'seller'}, 'to': 4, 'why': 'a task paid for this purchase'}]})
hf = H(buyer={'recv': [(T - DAY, 'seller_faucet', 0.0005)]}, seller={}, seller_faucet={})
check('first reading: funded by the seller\'s faucet account, nothing found', classify(row(), hf, pooled, set())[0] == 6)
check('second reading: the faucet is the seller\'s own party, class 2', classify(row(), hf, pooled, set(), same)[0] == 2)
check('second reading: payer and payee are one party, class 1', classify(row(P='seller_faucet'), H(seller_faucet={}, seller={}), pooled, set(), same)[0] == 1)
hh = H(buyer={'recv': [(T - 2 * DAY, 'mid', 1.0)]}, mid={'recv': [(T - 3 * DAY, 'seller_faucet', 1.0)]}, seller={})
check('second reading: the seller\'s party two transfers back, class 2', classify(row(), hh, pooled, set(), same)[0] == 2)
check('an account named in not_pooled is listed', not_pooled == {'pool_x'})
rr = [{'P': 'hired', 'R': 'seller', 'class': 6, 'why': 'nothing found against it', 'flags': ['x']}, {'P': 'other', 'R': 'seller', 'class': 6, 'why': 'nothing found against it', 'flags': []}]
n_moved = apply_moves(rr, moves)
check('a move changes the matching row only and keeps its first class', n_moved == 1 and rr[0]['class'] == 4 and rr[0]['class_first'] == 6 and rr[1]['class'] == 6 and 'class_first' not in rr[1])
print('%d cases, %d failed' % (len(CASES) + 4 + EXTRA, bad))
raise SystemExit(1 if bad else 0)
