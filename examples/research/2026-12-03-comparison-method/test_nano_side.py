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
print('%d cases, %d failed' % (len(CASES) + 4, bad))
raise SystemExit(1 if bad else 0)
