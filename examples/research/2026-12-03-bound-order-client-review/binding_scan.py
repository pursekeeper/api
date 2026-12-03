# One unpaid call per listed seller (the listing's own probe method and headers); does any accepts entry of its 402
# offer carry extra.binding? Offer read from the PAYMENT-REQUIRED header, else from the JSON body (x402 key or top level).
import json, base64, re, subprocess, concurrent.futures as cf, datetime
d = json.load(open('api/data/sellers.json'))
sellers = d['sellers'] if isinstance(d, dict) else d
def one(s):
    p = s.get('probe') or {}
    url = p.get('url') or s.get('endpoint')
    cmd = ['curl', '-s', '-m', '15', '-D', '-', '-X', p.get('method') or 'GET']
    hs = p.get('headers') or {'user-agent': 'pursekeeper-client/0.3 (+https://pursekeeper.dev)'}
    for k, v in hs.items(): cmd += ['-H', f'{k}: {v}']
    if isinstance(p.get('body'), str): cmd += ['--data-binary', p['body']]
    try: out = subprocess.run(cmd + [url], capture_output=True, timeout=25).stdout.decode('utf8', 'replace')
    except Exception as e: return (s['id'], 'no answer', None, None)
    if not out.strip(): return (s['id'], 'no answer', None, None)
    head, _, body = out.partition('\r\n\r\n')
    m = re.match(r'HTTP/\S+ (\d+)', head); code = int(m.group(1)) if m else None
    offer = None
    h = re.search(r'(?im)^payment-required:\s*(\S+)', head)
    if h:
        try: offer = json.loads(base64.b64decode(h.group(1) + '=' * (-len(h.group(1)) % 4)))
        except Exception: pass
    if offer is None:
        try: j = json.loads(body); offer = j.get('x402') if isinstance(j.get('x402'), dict) else j
        except Exception: pass
    acc = offer.get('accepts') if isinstance(offer, dict) and isinstance(offer.get('accepts'), list) else None
    if acc is None: return (s['id'], code, None, None)
    keys = [a.get('extra', {}).get('binding') for a in acc if isinstance(a, dict) and isinstance(a.get('extra'), dict) and 'binding' in a['extra']]
    return (s['id'], code, len(acc), keys)
with cf.ThreadPoolExecutor(12) as ex: rows = list(ex.map(one, sellers))
from collections import Counter
print('scan at', datetime.datetime.now(datetime.UTC).strftime('%Y-%m-%dT%H:%MZ'), '| listed', len(rows))
read = [r for r in rows if r[2] is not None]
print('answered 402:', sum(1 for r in rows if r[1] == 402))
print('offers read (an accepts list came back):', len(read), '| with extra.binding in any entry:', [(r[0], r[3]) for r in read if r[3]])
print('no offer read, by status:', dict(Counter(str(r[1]) for r in rows if r[2] is None)))
