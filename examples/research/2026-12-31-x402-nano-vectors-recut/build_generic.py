#!/usr/bin/env python3
"""2026-12-31 (wake 844): the Test Vectors section of scheme_exact_nano.md cut again in the layout of the first commit of
kilkelly/x402-nano-exact-scheme-proposal#1 (Common inputs, one heading per vector), with the committed text's code names only:
no legacyReason, no re-run tables, no dates, no facilitator name. Reads the stored captures; makes no network call.
Outputs (beside this script): section.md, vectors.json, assembled.md (his head 9ab55a9c + the section as the last section)."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = '/var/lib/gambit/workspace/research/x402-spec/'
load = lambda f: json.load(open(SRC + f))
A = load('vectors-2026-10-01.json'); V13 = load('vector-v13-2026-10-14.json'); V14 = load('vector-v14-2026-10-27.json')
V15 = load('vector-v15-2026-10-28.json'); V16 = load('vector-v16-2026-11-10.json'); V17 = load('vector-v17-2026-11-28.json')
R = json.load(open('/var/lib/gambit/workspace/runs/841/vectors/recut.json'))
req = A['requirements']; byid = {v['id']: v for v in A['vectors']}; v1 = byid['V1']; resource = v1['payment_payload']['resource']
payer = A['payer']
J = lambda o: '```json\n' + json.dumps(o, indent=2) + '\n```'
def vr(b):   # a Verification Response cut down to the fields the text defines
    return {k: b[k] for k in ('isValid', 'invalidReason', 'payer') if k in b}
def sr(b):   # a Settlement Response in the text's field order
    return {k: b[k] for k in ('success', 'errorReason', 'payer', 'transaction', 'network') if k in b}
def replay(i, route):
    x = [r for r in R['replays'] if r['id'] == i and r['route'] == route]
    assert len(x) == 1, (i, route, len(x)); return x[0]
def code(i, route='verify'): return replay(i, route)['now_code']
fresh = {f['id']: f for f in R['fresh']}
info = lambda d, keys=('frontier', 'confirmed_frontier', 'balance', 'confirmed_balance'): {k: d[k] for k in keys if k in d}
vectors = []   # machine-readable copy
def vec(i, title, check, request, expect, state=None, route='verify', note=None):
    d = {'id': i, 'title': title, 'check': check, 'route': route, 'request': request, 'expect': expect}
    if state: d['ledger_state'] = state
    if note: d['note'] = note
    vectors.append(d)

out = []
w = out.append
w('## Test Vectors')
w('')
w('Blocks and requests on the Nano main network (`nano:mainnet`), numbered V1 to V19. Each vector gives a request and the answer this document requires for it. Check numbers refer to **Verification**; codes are those of **Error Vocabulary**.')
w('')
w('- V1, V13, V15 and V19 involve confirmed send blocks that any Nano node or block explorer shows. Every other block below was presented for Verification only and never broadcast.')
w('- Checks 1 to 9 read no ledger state, so V3, V6, V9, V10, V12, V16 and V17 get the same answer whatever the state of the ledger.')
w('- V2, V7, V13, V14 and the last step of V19 get the same answer from the main network at any later time, and so does V11 for as long as its account has no blocks.')
w('- V1, V4, V5, V8, V15, V18 and the first steps of V19 depend on the ledger state at the time, which is given with each. Replaying them needs a node, or a stand-in for one, in that state.')
w('')
w('### Common inputs')
w('')
w('`PaymentRequirements`, used by every vector unless it says otherwise:')
w('')
w(J(req))
w('')
w('`payTo` decodes to the public key `776E05C7A2D3B5887DCE7EB2831078FCCDB9AED77EC6B27CDC05550B07D744A3`.')
w('')
w('Payer `%s`. Nano RPC [account_info] for the payer (called with `include_confirmed` set to `true`) immediately before V1, fields not used by the scheme omitted:' % payer)
w('')
ib = A['account_info_before']
w(J({'frontier': ib['frontier'], 'confirmed_frontier': ib['confirmed_frontier'], 'balance': ib['balance'], 'confirmed_balance': ib.get('confirmed_balance', ib['balance'])}))
w('')
w('Work is generated against `previous` at the send threshold `%s`.' % A['work_threshold_send'])
w('')

# ---------- V1
assert v1['verify_response']['body'] == {'isValid': True, 'payer': payer}
w('### V1: valid payment, verified, settled, confirmed')
w('')
w('`PaymentPayload`:')
w('')
w(J(v1['payment_payload']))
w('')
w('Block hash `%s`. Verification Response:' % v1['block_hash'])
w('')
w(J(vr(v1['verify_response']['body'])))
w('')
w('Settlement Response:')
w('')
s1 = v1['settle_response']['body']; assert s1['success'] is True and s1['transaction'] == v1['block_hash']
w(J({k: s1[k] for k in ('success', 'payer', 'transaction', 'network')}))
w('')
bi = v1['block_info_after']
w('Nano RPC [block_info] for the hash afterwards: `confirmed` `%s`, `subtype` `%s`, `amount` `%s`.' % (bi['confirmed'], bi['subtype'], bi['amount']))
w('')
vec('V1', 'valid payment, verified, settled, confirmed', None, v1['verify_request'], {'verify': vr(v1['verify_response']['body']), 'settle': {k: s1[k] for k in ('success', 'payer', 'transaction', 'network')}}, state=info(ib))

# ---------- V2
r2v, r2s = replay('V2', 'verify'), replay('V2', 'settle')
assert r2v['now_code'] == r2s['now_code'] == 'error_block_already_confirmed' and r2s['response']['transaction'] == v1['block_hash']
w('### V2: replay of the settled block')
w('')
w('The V1 request presented again after V1 confirmed. Check 10 (Previous Confirmation Check) finds the block. Verification Response:')
w('')
w(J(vr(r2v['response'])))
w('')
w('Settlement Response, which names the block in `transaction` as **Unsuccessful Settlement Response** requires:')
w('')
w(J(sr(r2s['response'])))
w('')
vec('V2', 'replay of the settled block', 10, v1['verify_request'], {'verify': vr(r2v['response']), 'settle': sr(r2s['response'])})

# ---------- V3 to V12
rows = [
 ('V3',  'signature: last hex character changed', '8 (Valid Block Check)', 'error_invalid_block'),
 ('V4',  'balance = confirmed balance − amount + 1 (sends 1 raw less than the amount)', '13 (Balance Check)', 'error_block_amount_mismatch'),
 ('V5',  'balance = confirmed balance − 2 × amount (sends twice the amount)', '13 (Balance Check)', 'error_block_amount_mismatch'),
 ('V6',  '`link` = public key of another account; `link_as_account` agrees with `link`', '9 (payTo Check)', 'error_payto_link_mismatch'),
 ('V7',  '`previous` = the payer\'s frontier before V1 (a fork of V1)', '12 (Frontier Hash Check)', 'error_previous_not_frontier'),
 ('V8',  '`work` = `0000000000000001`', '14 (Work Difficulty Check)', 'error_invalid_work'),
 ('V9',  '`accepted.network` = `nano:testnet` while `PaymentRequirements.network` = `nano:mainnet`', '4 (Network Mismatch Check)', 'error_network_mismatch'),
 ('V10', '`PaymentPayload.x402Version` = 1', '1 (x402 Version Check)', 'error_x402_version_not_supported'),
 ('V11', 'the payer is an account with no blocks; `previous` = 64 zeros', '11 (Account Check)', 'error_account_not_found'),
 ('V12', '`link_as_account` names another account while `link` is the key of `payTo`', '9 (payTo Check)', 'error_payto_link_mismatch'),
]
sb = R['account_info_before']; state_b = info(sb)
after_v1 = A['account_info_after_v1']
w('### V3 to V12: refused at Verification, nothing broadcast')
w('')
w('One change each from a valid payment of the Common inputs. Every block is correctly signed except V3\'s.')
w('')
w('| Vector | Change from a valid payment | Check that fails | `invalidReason` |')
w('|---|---|---|---|')
for i, mut, chk, c in rows:
    got = fresh[i]['verify_response']['body']['invalidReason'] if i in fresh else code(i)
    assert got == c, (i, got, c)
    w('| %s | %s | %s | `%s` |' % (i, mut, chk, c))
w('')
w('V3, V6, V9, V10 and V12 are built on the payer\'s frontier after V1 (`%s`, balance `%s`), V7 on the frontier before V1. V11 uses another account, `%s`, which has no blocks.' % (after_v1['frontier'], after_v1['balance'], A['unopened_payer']))
w('')
w('V4, V5 and V8 fail checks 13 and 14, which come after the Frontier Hash Check, so they need a frontier that is current. They are built on a later confirmed frontier of the same payer. [account_info] for the payer in that state:')
w('')
w(J(state_b))
w('')
w('<details>')
w('<summary>`payload.block` of V3 to V12</summary>')
w('')
for i, mut, chk, c in rows:
    if i in fresh:
        f = fresh[i]; blk = f['verify_request']['paymentPayload']['payload']['block']; reqv = f['verify_request']
        assert blk['previous'] == sb['frontier']
        extra = ' Block hash `%s`.' % f['block_hash']; st = state_b
    else:
        v = byid[i]; blk = v['block']
        reqv = {'x402Version': 2, 'paymentPayload': {'x402Version': v['x402Version'], 'resource': resource, 'accepted': v.get('accepted_override') or req, 'payload': {'block': blk}}, 'paymentRequirements': req}
        extra = ''; st = None
    w('**%s**, `%s`.%s' % (i, c, extra))
    w('')
    w(J(blk))
    w('')
    vec(i, mut.replace('`', ''), int(chk.split(' ')[0]), reqv, {'verify': {'isValid': False, 'invalidReason': c, 'payer': blk['account']}}, state=st)
w('</details>')
w('')

# ---------- V13
v = V13['vector']; r13 = {(x['id'], x['route']): x for x in R['replays'] if x['id'].startswith('V13')}
fv, fs_, av, as_ = r13[('V13 full price', 'verify')], r13[('V13 full price', 'settle')], r13[('V13 again at 1 raw', 'verify')], r13[('V13 again at 1 raw', 'settle')]
assert fv['now_code'] == fs_['now_code'] == 'error_block_amount_mismatch' and av['now_code'] == as_['now_code'] == 'error_block_already_confirmed'
assert as_['response']['transaction'] == v['block_hash'] and fs_['response']['transaction'] == ''
w('### V13: a confirmed send of another amount to `payTo`, presented at the full price (check 10)')
w('')
w('Block `%s` is a confirmed send of 1 raw from the payer to `payTo`. Presented with the `PaymentRequirements` of the Common inputs (`amount` `%s`), check 10 finds the block and [block_info] reports `subtype` `send` and `amount` `1`, which is not `accepted.amount`. Verification Response:' % (v['block_hash'], req['amount']))
w('')
w(J(vr(fv['response'])))
w('')
w('Settlement Response. `transaction` is empty: the block is not a payment of this request.')
w('')
w(J(sr(fs_['response'])))
w('')
w('The same block presented with `amount` `1` in both `accepted` and `PaymentRequirements` is a replay of a settled payment, as in V2: `error_block_already_confirmed` from both routes, with the block hash in the Settlement Response\'s `transaction`.')
w('')
w('<details>')
w('<summary>`payload.block` of V13</summary>')
w('')
w(J(v['block']))
w('')
w('</details>')
w('')
vec('V13', 'a confirmed send of 1 raw to payTo, presented at the full price', 10, v['step_2_presented_at_full_price']['verify_request'], {'verify': vr(fv['response']), 'settle': sr(fs_['response'])})
vec('V13b', 'the same block presented again at amount 1', 10, {'x402Version': 2, 'paymentPayload': v['step_1_settled_at_amount_1']['payment_payload'], 'paymentRequirements': V13['requirements_one_raw']}, {'verify': vr(av['response']), 'settle': sr(as_['response'])})

# ---------- V14
assert V14['hashes_equal'] is True and V14['signature_valid_over_placeholder_block'] is True and V14['placeholder_passes_send_threshold'] is False
assert code('V14') == 'error_block_already_confirmed'
w('### V14: the V1 block with the work placeholder (`extra.workOptional`)')
w('')
w('The V1 `PaymentPayload` with `payload.block.work` set to `0000000000000000`. `work` is not part of the block hash, so the hash is V1\'s (`%s`) and V1\'s signature verifies over it; the placeholder itself does not meet the send threshold. Before V1 was broadcast, a **`Facilitator`** that has signalled work generation would defer check 14 to Settlement. Presented after V1 confirmed, check 10 answers first, as in V2: `error_block_already_confirmed`.' % V14['v1_block_hash'])
w('')
vec('V14', 'the V1 block with the sixteen-zero work placeholder', 10, V14['live_verify_request'], {'verify': {'isValid': False, 'invalidReason': 'error_block_already_confirmed', 'payer': payer}})

# ---------- V15
fr, fa = V15['first_refusal'], V15['first_acceptance']
assert fr['account_info']['frontier'] == V15['block_a']['hash'] and fr['account_info']['confirmed_frontier'] == V15['account_info_before']['frontier']
assert V15['block_b']['block']['previous'] == V15['block_a']['hash'] and fa['verify_response'] == {'isValid': True, 'payer': payer}
w('### V15: a block built on an unconfirmed frontier, refused and then accepted unchanged (check 12)')
w('')
w('Two sends of 1 raw from the payer to `payTo` (`PaymentRequirements.amount` is `1`): block A on the payer\'s confirmed frontier, block B on A\'s hash. A is broadcast directly to the node and B is presented while A is still unconfirmed. [account_info] at that moment:')
w('')
w(J(info(fr['account_info'])))
w('')
w('`previous` of B equals `frontier`, but `frontier` does not equal `confirmed_frontier`, so the second condition of check 12 fails:')
w('')
w(J({'isValid': False, 'invalidReason': 'error_frontier_not_confirmed', 'payer': payer}))
w('')
w('Once A is confirmed (`frontier` = `confirmed_frontier` = `%s`) the same `PaymentPayload`, unchanged, passes Verification and settles as block `%s`.' % (V15['block_a']['hash'], V15['block_b']['hash']))
w('')
w('<details>')
w('<summary>`payload.block` of V15 (block B)</summary>')
w('')
w(J(V15['block_b']['block']))
w('')
w('</details>')
w('')
vec('V15', 'a block built on an unconfirmed frontier', 12, {'x402Version': 2, 'paymentPayload': V15['block_b']['payment_payload'], 'paymentRequirements': V15['requirements']}, {'verify': {'isValid': False, 'invalidReason': 'error_frontier_not_confirmed', 'payer': payer}}, state=info(fr['account_info']), note='the same request is valid once block A is confirmed: ledger state ' + json.dumps(info(fa['account_info'])))

# ---------- V16
r16 = {r['id']: r for r in V16['rows']}
assert code('V16') == code('V16b') == 'error_amount_mismatch'
am = int(req['amount'])
assert r16['V16']['verify_request']['paymentPayload']['accepted']['amount'] == str(am + 1) and r16['V16b']['verify_request']['paymentPayload']['accepted']['amount'] == str(am - 1)
assert byid['V11']['block']['account'] == A['unopened_payer']
for _i in ('V16', 'V16b'):
    _q = r16[_i]['verify_request']; assert _q['paymentPayload']['accepted']['network'] == 'nano:mainnet' and _q['paymentRequirements']['amount'] == req['amount'] and _q['paymentPayload']['payload']['block'] == byid['V9']['block']
w('### V16: `accepted.amount` differs from `PaymentRequirements.amount` (check 6)')
w('')
w('The V9 block, with `accepted.network` put back to `nano:mainnet`. Check 6 fails before any check reads the block.')
w('')
w('| Vector | `accepted.amount` | `PaymentRequirements.amount` | `invalidReason` |')
w('|---|---|---|---|')
w('| V16 | `%s` (1 raw more) | `%s` | `error_amount_mismatch` |' % (am + 1, am))
w('| V16b | `%s` (1 raw less) | `%s` | `error_amount_mismatch` |' % (am - 1, am))
w('')
for i in ('V16', 'V16b'):
    vec(i, r16[i]['mutation'], 6, r16[i]['verify_request'], {'verify': {'isValid': False, 'invalidReason': 'error_amount_mismatch', 'payer': r16[i]['verify_request']['paymentPayload']['payload']['block']['account']}})

# ---------- V17
r17 = {r['id']: r for r in V17['rows']}
assert code('V17') == code('V17c') == 'error_unsupported_network'
q = r17['V17']['verify_request']; qc = r17['V17c']['verify_request']
assert q['paymentPayload']['accepted']['network'] == q['paymentRequirements']['network'] == 'nano:dev'
assert qc['paymentPayload']['accepted']['network'] == 'nano:dev' and qc['paymentRequirements']['network'] == 'nano:mainnet'
assert q['paymentPayload']['payload']['block'] == byid['V9']['block'] == qc['paymentPayload']['payload']['block']
w('### V17: a network name outside Supported Networks (check 3)')
w('')
w('The V9 block again. `nano:dev` is not one of the Supported Networks.')
w('')
w('| Vector | `accepted.network` | `PaymentRequirements.network` | Check that fails | `invalidReason` |')
w('|---|---|---|---|---|')
w('| V17 | `nano:dev` | `nano:dev` | 3 (Network Supported Check) | `error_unsupported_network` |')
w('| V17c | `nano:dev` | `nano:mainnet` | 3 (Network Supported Check), which reads both fields and runs before check 4 | `error_unsupported_network` |')
w('')
for i in ('V17', 'V17c'):
    vec(i, r17[i]['mutation'], 3, r17[i]['verify_request'], {'verify': {'isValid': False, 'invalidReason': 'error_unsupported_network', 'payer': r17[i]['verify_request']['paymentPayload']['payload']['block']['account']}})

# ---------- V18
f = fresh['V18']; b18 = f['verify_request']['paymentPayload']['payload']['block']
assert f['verify_response']['body']['invalidReason'] == 'error_not_enough_balance' and b18['balance'] == '0'
a18 = f['verify_request']['paymentRequirements']['amount']; assert int(a18) == int(sb['confirmed_balance']) + 1 and f['verify_request']['paymentPayload']['accepted']['amount'] == a18
w('### V18: the confirmed balance is below the amount (check 13)')
w('')
w('The payer in the state given under V3 to V12 (confirmed balance `%s`). `accepted.amount` and `PaymentRequirements.amount` are `%s`, 1 raw more than that balance, and the block sends the whole balance (`balance` `0`). Verification Response:' % (sb['confirmed_balance'], a18))
w('')
w(J(vr(f['verify_response']['body'])))
w('')
w('<details>')
w('<summary>`payload.block` of V18</summary>')
w('')
w(J(b18))
w('')
w('</details>')
w('')
vec('V18', 'the confirmed balance is below the amount', 13, f['verify_request'], {'verify': vr(f['verify_response']['body'])}, state=state_b)

# ---------- V19
sa = R['second_attempt']; st = {s['label']: s['response'] for s in sa['steps']}
b19 = sa['request']['paymentPayload']['payload']['block']; h19 = sa['block_hash']
p1, p1b, c_v, c_s, c_s2 = (st[k] for k in ('attempt 1: /settle', 'attempt 1b: /settle at once', 'attempt 2: /verify after confirmation', 'attempt 2: /settle after confirmation', 'attempt 3: /settle again'))
assert p1['errorReason'] == p1b['errorReason'] == 'settlement_pending' and p1['transaction'] == p1b['transaction'] == h19
assert c_v['invalidReason'] == 'error_block_already_confirmed' and c_s['errorReason'] == c_s2['errorReason'] == 'error_block_already_confirmed' and c_s['transaction'] == h19
assert b19['previous'] == sb['frontier'] and sa['block_info_final']['confirmed'] == 'true'
acc19 = sa['request']['paymentPayload']['accepted']
w('### V19: a second Settlement attempt for a block that is awaiting confirmation')
w('')
w('A send of 1 raw from the payer, in the state given under V3 to V12, to `%s` (`amount` `1` and that `payTo` in both `accepted` and `PaymentRequirements`). The first Settlement broadcasts the block, and the **`Facilitator`**\'s wait for confirmation ends before the node confirms it. Settlement Response:' % acc19['payTo'])
w('')
w(J(sr(p1)))
w('')
w('The same request sent to Settlement again while the block is still unconfirmed gets the same response. After the block is confirmed, Verification of the same request answers `error_block_already_confirmed`, and every further Settlement answers:')
w('')
w(J(sr(c_s)))
w('')
w('No attempt after the first answers `success: true`. The block is confirmed on the main network as `%s`.' % h19)
w('')
w('<details>')
w('<summary>`payload.block` of V19</summary>')
w('')
w(J(b19))
w('')
w('</details>')
gen_req = {'x402Version': 2, 'paymentPayload': {'x402Version': 2, 'resource': sa['request']['paymentPayload']['resource'], 'accepted': {**acc19, 'maxTimeoutSeconds': 60}, 'payload': {'block': b19}}, 'paymentRequirements': {**sa['request']['paymentRequirements'], 'maxTimeoutSeconds': 60}}
vec('V19', 'a second Settlement attempt for a block that is awaiting confirmation', None, gen_req, {'settle_first_wait_ended_unconfirmed': sr(p1), 'settle_again_while_unconfirmed': sr(p1b), 'verify_after_confirmation': vr(c_v), 'settle_after_confirmation': sr(c_s)}, state=state_b, route='settle', note='the wait for confirmation is the facilitator\'s own; the capture forced it to end at once')

section = '\n'.join(out) + '\n'
for bad in ('legacyReason', 'pursekeeper.dev/v1', 'facilitator.pursekeeper', '2026-'):
    n = section.count(bad)
    print('occurrences of %r in the section: %d' % (bad, n))
open(os.path.join(HERE, 'section.md'), 'w').write(section)
json.dump({'scheme_text': 'x402-foundation/x402 #3432 at 9ab55a9c', 'network': 'nano:mainnet', 'common': {'paymentRequirements': req, 'payer': payer, 'work_threshold_send': A['work_threshold_send']}, 'vectors': vectors}, open(os.path.join(HERE, 'vectors.json'), 'w'), indent=1)
his = open(os.path.join(HERE, 'his-head.md')).read()
assert '\r' not in his and his.endswith('\n')
L = his.split('\n'); i = next(k for k, l in enumerate(L) if l.startswith('[send block]:'))   # the link definitions stay last
body = L[:i]
while body and body[-1] == '': body.pop()
txt = '\n'.join(body + [''] + section.rstrip('\n').split('\n') + [''] + L[i:])
open(os.path.join(HERE, 'assembled.md'), 'w').write(txt)
print('section lines', section.count('\n'), '| vectors in json', len(vectors), '| assembled lines', txt.count('\n'), '| his head lines', his.count('\n'))
