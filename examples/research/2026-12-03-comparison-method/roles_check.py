#!/usr/bin/env python3
"""Step 2 of the method: for 20 sampled Base rows, does the chain show the row's `sender` as the account the USDC left
and its `recipient` as the account it reached?

  roles_check.py PULLDIR

Draw: random.Random(20261203).sample of the Base rows of the payment sample sorted by id, 20 rows. For each, the
transaction receipt from the public Base RPC; the transaction must hold a USDC Transfer log with from = sender,
to = recipient, value = amount. (First run, 2026-12-03 21:3x UTC: I also required the log's block-level logIndex to equal
the row's log_index, and 0 of 20 matched: the explorer's log_index is not the receipt's logIndex. The role test is
about accounts and amount, so the index is now recorded beside the verdict and not required.) Writes PULLDIR/roles-check.json and prints one line a row.
"""
import json, random, sys, time, urllib.request

D = sys.argv[1]
USDC = '0x833589fcd6edb6e08f4c7c32d4f71b54bda02913'
TRANSFER = '0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
rows = [json.loads(l) for l in open(D + '/sample.jsonl') if l.strip()]
seen = set(); base = []
for r in rows:
    if r['id'] in seen or r.get('chain') != 'base': continue
    seen.add(r['id']); base.append(r)
base.sort(key=lambda r: r['id'])
draw = random.Random(20261203).sample(base, 20)

def receipt(tx):
    for i in range(5):
        try:
            req = urllib.request.Request('https://mainnet.base.org', data=json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'eth_getTransactionReceipt', 'params': [tx]}).encode(), headers={'content-type': 'application/json', 'user-agent': 'research-client'})
            r = json.load(urllib.request.urlopen(req, timeout=30))
            if r.get('result'): return r['result']
        except Exception:  # noqa: BLE001
            pass
        time.sleep(2 + 2 * i)
    return None

out = []; ok = 0
for r in draw:
    rc = receipt(r['tx_hash'])
    res = {'id': r['id'], 'tx': r['tx_hash'], 'log_index': r['log_index'], 'sender': r['sender'].lower(), 'recipient': r['recipient'].lower(), 'amount': int(r['amount'])}
    if rc is None:
        res['verdict'] = 'no receipt'
    else:
        usdc = [l for l in rc['logs'] if l['address'].lower() == USDC and l['topics'] and l['topics'][0] == TRANSFER]
        at = [l for l in usdc if '0x' + l['topics'][1][-40:] == res['sender'] and '0x' + l['topics'][2][-40:] == res['recipient'] and int(l['data'], 16) == res['amount']]
        res['receipt_log_indexes'] = [int(l['logIndex'], 16) for l in usdc]; res['receipt_logs_total'] = len(rc['logs'])
        res['positions_in_tx'] = [i for i, l in enumerate(rc['logs']) if l in usdc]
        res['tx_from'] = rc['from'].lower(); res['tx_to'] = (rc.get('to') or '').lower(); res['usdc_transfers_in_tx'] = len(usdc); res['status'] = rc.get('status')
        res['tx_from_is_row_transaction_from'] = res['tx_from'] == r['transaction_from'].lower()
        if not at:
            res['usdc_logs'] = [('0x' + l['topics'][1][-40:], '0x' + l['topics'][2][-40:], int(l['data'], 16)) for l in usdc]
            # A payment service may pass the USDC through its own contract inside the one transaction: sender -> X -> recipient.
            hop = [(a, b) for a in res['usdc_logs'] for b in res['usdc_logs'] if a[0] == res['sender'] and b[1] == res['recipient'] and a[1] == b[0] and a[2] == b[2] == res['amount']]
            if hop: res['verdict'] = 'match through one account inside the transaction'; res['through'] = hop[0][0][1]
            else: res['verdict'] = 'NO SUCH TRANSFER in the transaction'
        else:
            l = at[0]; f = '0x' + l['topics'][1][-40:]; t = '0x' + l['topics'][2][-40:]; v = int(l['data'], 16)
            res.update({'log_from': f, 'log_to': t, 'log_value': v})
            res['verdict'] = 'match'; res['matching_transfers'] = len(at)
    ok += res['verdict'].startswith('match')
    res['facilitator_id'] = r.get('facilitator_id')
    out.append(res)
    print(res['verdict'], r['id'][:8], 'row log_index', r['log_index'], 'receipt logIndex', res.get('receipt_log_indexes'), 'position in tx', res.get('positions_in_tx'), 'usdc transfers in tx', res.get('usdc_transfers_in_tx'), 'signer is row.transaction_from', res.get('tx_from_is_row_transaction_from'), 'sender==signer', res.get('tx_from') == res['sender'])
    time.sleep(0.25)
json.dump({'checked_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'rows': out, 'match': ok, 'direct': sum(x['verdict'] == 'match' for x in out), 'through_one_account': sum('through' in x for x in out), 'of': len(out)}, open(D + '/roles-check.json', 'w'), indent=1)
print('match', ok, 'of', len(out))
