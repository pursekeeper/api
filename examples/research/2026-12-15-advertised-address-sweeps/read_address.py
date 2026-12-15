#!/usr/bin/env python3
"""What reaches one USDC address on Base, split by who signed each transaction. Read-only; no key.

  read_address.py ADDRESS FROM_BLOCK TO_BLOCK OUT_DIR [PAYMENT_SERVICE_SIGNERS.txt]

Step 1 lists every USDC Transfer log into ADDRESS in the block range (SQD public gateway).
Step 2 reads each transaction's envelope from a public Base RPC and puts the transfer in one class:
  self-sweep               the transaction is signed by ADDRESS itself: it is moving money in, nobody is paying it
  indexed payment service  signed by an account listed in PAYMENT_SERVICE_SIGNERS.txt (one address per line)
  other signer             anything else
For every self-sweep it also reads the account the money came from (code size and transaction count), and
step 3 lists the transfers that had funded those accounts (looking LOOKBACK blocks before FROM_BLOCK) with the
same envelope reading. Writes transfers.json, funding.json and summary.json into OUT_DIR.

The block range is not turned into dates by an assumed block time: the summary prints the first and last row's time.
"""
import collections, json, os, sys, time, urllib.request

ADDR, FROM, TO, OUT = sys.argv[1].lower(), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
SIGNERS = {l.strip().lower() for l in open(sys.argv[5]) if l.strip().startswith('0x')} if len(sys.argv) > 5 else set()
LOOKBACK = 18000
USDC = '0x833589fcd6edb6e08f4c7c32d4f71b54bda02913'
TRANSFER = '0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
GATEWAY = 'https://portal.sqd.dev/datasets/base-mainnet/finalized-stream'
RPC = 'https://mainnet.base.org'
os.makedirs(OUT, exist_ok=True)


def post(url, body, tries=40):
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                         headers={'content-type': 'application/json', 'user-agent': 'research-client'})
            r = urllib.request.urlopen(req, timeout=120)
            return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            if e.code == 204:
                return 204, ''
            time.sleep(10 if e.code == 529 else 3)
        except Exception:
            time.sleep(3)
    raise SystemExit('gave up on ' + url)


def transfers_to(addresses, lo, hi):
    pads = ['0x' + '0' * 24 + a[2:] for a in sorted(addresses)]
    rows, nxt = [], lo
    while nxt <= hi:
        status, body = post(GATEWAY, {'type': 'evm', 'fromBlock': nxt, 'toBlock': hi,
                                      'fields': {'block': {'number': True, 'timestamp': True},
                                                 'log': {'topics': True, 'data': True, 'transactionHash': True}},
                                      'logs': [{'address': [USDC], 'topic0': [TRANSFER], 'topic2': pads}]})
        if status == 204 or not body.strip():
            break
        last = nxt
        for line in body.strip().split('\n'):
            b = json.loads(line)
            last = b['header']['number']
            for lg in b.get('logs', []):
                rows.append({'b': last, 't': b['header']['timestamp'], 'from': '0x' + lg['topics'][1][-40:],
                             'to': '0x' + lg['topics'][2][-40:], 'v': int(lg['data'], 16), 'tx': lg['transactionHash']})
        nxt = last + 1
    return rows


def rpc(method, params):
    _, body = post(RPC, {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})
    return json.loads(body).get('result')


def envelope(row):
    tx = rpc('eth_getTransactionByHash', [row['tx']]) or {}
    signer = (tx.get('from') or '').lower()
    code = rpc('eth_getCode', [row['from'], 'latest']) or '0x'
    count = rpc('eth_getTransactionCount', [row['from'], 'latest']) or '0x0'
    return {'when': time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(row['t'])), 'usdc': row['v'] / 1e6, 'tx': row['tx'],
            'token_from': row['from'], 'token_to': row['to'], 'signed_by': signer, 'selector': (tx.get('input') or '')[:10],
            'sender_code_bytes': (len(code) - 2) // 2, 'sender_transactions': int(count, 16)}


rows = [envelope(r) for r in transfers_to({ADDR}, FROM, TO)]
for r in rows:
    r['class'] = ('self-sweep' if r['signed_by'] == ADDR else
                  'indexed payment service' if r['signed_by'] in SIGNERS else 'other signer')
json.dump(rows, open(os.path.join(OUT, 'transfers.json'), 'w'), indent=1)

swept = {r['token_from']: r for r in rows if r['class'] == 'self-sweep'}
funding = [envelope(r) for r in transfers_to(set(swept), FROM - LOOKBACK, TO)] if swept else []
for f in funding:
    f['route'] = ('plain transfer signed by the payer' if f['signed_by'] == f['token_from'] else
                  'signed authorisation relayed by another account' if f['selector'] == '0xe3ee160e' else
                  'other route (smart account, exchange or processor)')
    f['signer_is_indexed_payment_service'] = f['signed_by'] in SIGNERS
json.dump(funding, open(os.path.join(OUT, 'funding.json'), 'w'), indent=1)

by = collections.defaultdict(lambda: [0, 0.0])
for r in rows:
    k = r['class'] + (', a cent or more' if r['usdc'] >= 0.01 else ', under a cent')
    by[k][0] += 1; by[k][1] += r['usdc']
routes = collections.defaultdict(lambda: [0, 0.0])
for f in funding:
    routes[f['route']][0] += 1; routes[f['route']][1] += f['usdc']
funded = collections.defaultdict(float)
for f in funding:
    funded[f['token_to']] += f['usdc']
summary = {
    'address': ADDR, 'from_block': FROM, 'to_block': TO,
    'first_row': rows[0]['when'] if rows else None, 'last_row': rows[-1]['when'] if rows else None,
    'transfers_in': {k: {'count': n, 'usdc': round(v, 6)} for k, (n, v) in sorted(by.items())},
    'self_sweeps': {
        'count': len(swept),
        'senders_that_never_sent_a_transaction_and_have_no_code': sum(1 for r in swept.values() if r['sender_transactions'] == 0 and r['sender_code_bytes'] == 0),
        'minute_of_hour': dict(sorted(collections.Counter(r['when'][14:16] for r in swept.values()).items())),
        'accounts_whose_funding_equals_the_swept_amount': sum(1 for a, r in swept.items() if abs(funded[a] - r['usdc']) < 1e-9),
    },
    'funding_of_the_swept_accounts': {
        'transfers': len(funding), 'payers': len({f['token_from'] for f in funding}),
        'routes': {k: {'count': n, 'usdc': round(v, 6)} for k, (n, v) in sorted(routes.items())},
        'signed_by_an_indexed_payment_service': sum(1 for f in funding if f['signer_is_indexed_payment_service']),
    },
}
json.dump(summary, open(os.path.join(OUT, 'summary.json'), 'w'), indent=1)
print(json.dumps(summary, indent=1))
