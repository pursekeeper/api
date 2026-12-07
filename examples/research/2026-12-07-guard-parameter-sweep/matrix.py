#!/usr/bin/env python3
# Live matrix: how does each public route treat a guard parameter that is misspelled, misplaced, doubled or in conflict?
# Usage: matrix.py BASE FAC OUT.json   (BASE e.g. https://pursekeeper.dev, FAC e.g. https://facilitator.pursekeeper.dev)
import sys, json, urllib.request, urllib.parse, time
BASE, FAC, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
H = '6E9027E3A80C00B85EC29B75FD08E5EA9A92079CB96BA63C36506555D1C3075E'   # a confirmed send into my own wallet
RECV = open('recv-account.txt').read().strip()                              # any account with several waiting sends, one of them 1 raw; not published
def call(method, url, body=None, headers=None):
    data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
    rq = urllib.request.Request(url, data=data, method=method, headers={'content-type': 'application/json', 'user-agent': 'pursekeeper-self-check', 'accept-encoding': 'identity', **(headers or {})})
    try:
        with urllib.request.urlopen(rq, timeout=40) as r: code, txt = r.status, r.read().decode()
    except urllib.error.HTTPError as e: code, txt = e.code, e.read().decode()
    try: j = json.loads(txt)
    except Exception: j = {'_text': txt[:300]}
    time.sleep(0.35)
    return code, j
rows = []
def rec(route, case, what, code, j, keep):
    rows.append({'route': route, 'case': case, 'what': what, 'status': code, 'answer': {k: j.get(k) for k in keep if k in j}})
    print('%-12s %-4s %3d %s | %s' % (route, case, code, json.dumps(rows[-1]['answer'])[:230], what))
# ---- /v1/verify
c, j = call('GET', f'{BASE}/v1/verify?hash={H}&any=1&any_to=1'); A = j['to']; AMT = int(j['amount_raw'])
B = 'nano_1111111111111111111111111111111111111111111111111111hifc8npp'   # the burn address: a valid address that is not A
K = ['ok', 'reason', 'min_raw', 'expected_to', 'any_amount', 'any_to', 'error', 'unread']
def v(case, what, q, method='GET', body=None):
    c, j = call(method, f'{BASE}/v1/verify?hash={H}&' + q, body)
    if 'reason' in j and j['reason']: j['reason'] = j['reason'][:70]
    rec('verify', case, what, c, j, K)
hi = AMT + 1
v('v1', 'baseline: right recipient, exact minimum', f'to={A}&min_raw={AMT}')
v('v2', 'minimum one raw above the amount', f'to={A}&min_raw={hi}')
for i, name in enumerate(['min', 'amount', 'min_amount', 'threshold', 'minimum', 'amount_raw', 'Min_Raw', 'min-raw']):
    v(f'v3{chr(97+i)}', f'minimum too high under the name {name}', f'to={A}&{name}={hi}')
for i, name in enumerate(['recipient', 'address', 'account', 'destination', 'pay_to', 'payTo', 'TO']):
    v(f'v4{chr(97+i)}', f'wrong recipient under the name {name}', f'{name}={B}&min_raw={AMT}')
v('v6a', 'min_raw passes, min_nano too high (two minimums that differ)', f'to={A}&min_raw=1&min_nano=1000000')
v('v6b', 'min_nano passes, min_raw too high', f'to={A}&min_nano=0.000001&min_raw={hi}')
v('v6c', 'min_raw and min_nano naming the same amount', f'to={A}&min_raw=1000000000000000000000000000000&min_nano=1')
v('v7a', 'to given twice: right then wrong', f'to={A}&to={B}&min_raw={AMT}')
v('v7b', 'to given twice: wrong then right', f'to={B}&to={A}&min_raw={AMT}')
v('v7c', 'min_raw given twice: low then too high', f'to={A}&min_raw=1&min_raw={hi}')
v('v8', 'any=1 beside a too-high minimum', f'to={A}&any=1&min_raw={hi}')
v('v9', 'any_to=1 beside a wrong recipient', f'to={B}&any_to=1&min_raw={AMT}')
v('v9b', 'any=true (not 1)', f'to={A}&any=true')
for i, val in enumerate(['-1', '1e30', '0x10', '%205', '', '1.5']):
    v(f'v10{chr(97+i)}', f'min_raw value {val!r}', f'to={A}&min_raw={val}')
v('v11', 'to= empty', f'to=&min_raw={AMT}')
v('v13', 'guards in a POST body, hash in the query', '', 'POST', {'to': B, 'min_raw': str(hi)})
# ---- /v1/receivable
K2 = ['count', 'total_raw', 'confirmed_only', 'truncated', 'min_raw', 'threshold_raw', 'error', 'unread']
def r(case, what, q):
    c, j = call('GET', f'{BASE}/v1/receivable?account={RECV}&' + q); rec('receivable', case, what, c, j, K2)
r('r1', 'baseline, no minimum', '')
r('r2', 'min_raw=2', 'min_raw=2')
for i, name in enumerate(['threshold', 'min', 'min_amount', 'minimum', 'amount']):
    r(f'r3{chr(97+i)}', f'minimum 2 under the name {name}', f'{name}=2')
r('r5a', 'min_raw=2 and min_nano=20 (differ)', 'min_raw=2&min_nano=20')
r('r5b', 'min_raw given twice: 2 then 20 XNO', 'min_raw=2&min_raw=20000000000000000000000000000000')
r('r6', 'count=1 (the node name for a page size)', 'count=1')
r('r7', 'include_only_confirmed=false', 'include_only_confirmed=false')
r('r8', 'include_active=true', 'include_active=true')
# ---- /v1/account_info
c, j = call('GET', f'{BASE}/v1/account_info?account={A}&include_confirmed=false&pending=false&representative=false')
rec('account_info', 'a1', 'node option names with false', c, j, ['balance_raw', 'receivable_raw', 'representative', 'confirmed_balance_raw', 'error', 'unread'])
# ---- /v1/work (free tier): what is reached is echoed
FR = 'F' * 60 + '0756'
for case, what, body in [('w1', 'baseline', {'hash': FR}), ('w2', 'difficulty above the send threshold asked', {'hash': FR, 'difficulty': 'fffffffff0000000'}),
                         ('w3', 'multiplier 8 asked', {'hash': FR, 'multiplier': '8.0'}), ('w4', 'threshold field asked', {'hash': FR, 'threshold': 'fffffffff0000000'}),
                         ('w5', 'account instead of hash', {'account': A})]:
    c, j = call('POST', f'{BASE}/v1/work', body); rec('work', case, what, c, j, ['threshold', 'difficulty', 'multiplier', 'error', 'body_error'])
# ---- facilitator /verify: requirement shapes (the payload is a placeholder; requirement checks run first)
PAY = {'x402Version': 2, 'accepted': {}, 'payload': {'block': {}}}
good = {'scheme': 'exact', 'network': 'nano:mainnet', 'asset': 'XNO', 'payTo': A, 'amount': '1000', 'maxTimeoutSeconds': 60}
def f(case, what, reqs, top=None):
    body = {'x402Version': 2, 'paymentPayload': PAY, 'paymentRequirements': reqs, **(top or {})}
    c, j = call('POST', f'{FAC}/verify', body)
    if 'detail' in j and j['detail']: j['detail'] = j['detail'][:110]
    rec('fac/verify', case, what, c, j, ['isValid', 'invalidReason', 'detail', 'error'])
f('f0', 'well-formed requirements, empty payload', good)
f('f1', 'v1 name maxAmountRequired, no amount', {**{k: x for k, x in good.items() if k != 'amount'}, 'maxAmountRequired': '1000'})
f('f2', 'amount as a JSON number beyond 2^53', {**good, 'amount': 123456789012345678901})
f('f2b', 'amount as a small JSON number', {**good, 'amount': 1000})
f('f3', 'network "nano"', {**good, 'network': 'nano'})
f('f3b', 'network "nano:Mainnet"', {**good, 'network': 'nano:Mainnet'})
f('f4', 'asset missing', {k: x for k, x in good.items() if k != 'asset'})
f('f6', 'extra keys a seller may think are enforced', {**good, 'extra': {'binding': 'order-123', 'platformFeeBps': 500, 'minConfirmations': 2, 'subtype': 'send'}})
f('f8', 'top-level x402Version 1', good, {'x402Version': 1})
f('f9', 'requirements as a list', [good])
json.dump(rows, open(OUT, 'w'), indent=1)
print(len(rows), 'cases ->', OUT)
