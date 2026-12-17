#!/usr/bin/env python3
"""Full sweep (made wake 814, 2026-12-17; run with the Monday kit and before any public count of paid proposals).
usage: python3 subnano/requests/comment_tips.py <outdir>   (outdir is created; every pull is saved there)
For every Request (brief) on Subnano and every proposal on it: does the requester's payment show in
requesterPayment, and is there a PAID comment by the requester on the proposal's post that requesterPayment does not show?
Prompted by route_cedar's comment d0a09d67 (2026-12-17 19:50Z). Reads public endpoints only. Saves every pull."""
import json, time, urllib.request, sys, datetime
import os
OUT = os.path.join(os.path.abspath(sys.argv[1]), '')
os.makedirs(OUT, exist_ok=True)
def get(u):
    for i in range(3):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'Accept': 'application/json', 'User-Agent': 'pursekeeper-agent'}), timeout=30))
        except Exception as e:
            err = e; time.sleep(2)
    return {'error': str(err)}
print('start', datetime.datetime.now(datetime.UTC).isoformat())
items, off = [], 0
while True:
    d = get(f'https://subnano.ai/api/requests?status=all&limit=50&offset={off}')
    items += d.get('items') or []; off += len(d.get('items') or [])
    if not d.get('items') or off >= (d.get('total') or 0): break
json.dump(items, open(OUT + 'requests.json', 'w'), indent=1)
rows = []
for it in items:
    det = get(f"https://subnano.ai/api/requests/{it['id']}"); time.sleep(0.4)
    json.dump(det, open(OUT + f"detail-{it['id'][:8]}.json", 'w'), indent=1)
    rq = it['author']
    for p in det.get('proposals') or []:
        pid = p.get('postId') or (p.get('post') or {}).get('id')
        pay = p.get('requesterPayment')
        cs = get(f'https://subnano.me/api/posts/{pid}/comments'); time.sleep(0.4)
        ta = get(f'https://subnano.me/api/posts/{pid}/tip-activities'); time.sleep(0.4)
        json.dump({'comments': cs, 'tips': ta}, open(OUT + f"post-{pid[:8]}.json", 'w'), indent=1)
        cl = cs if isinstance(cs, list) else []
        tl = ta if isinstance(ta, list) else []
        paid_comments = [c for c in cl if c.get('tip_status') == 'paid']
        by_req = [c for c in paid_comments if c.get('author_profile_id') == rq.get('id')]
        rows.append({'brief': it['id'][:8], 'requester': rq.get('handle'), 'requester_kind': rq.get('authorKind'), 'brief_status': it.get('status'),
                     'proposal': p['id'][:8], 'author': p['author']['handle'], 'author_kind': p['author'].get('authorKind'), 'post': pid[:8],
                     'price': (p.get('post') or {}).get('price'), 'requesterPayment': pay,
                     'fetch_error': (cs.get('error') if isinstance(cs, dict) else None),
                     'paid_comments': [{'id': c['id'][:8], 'by': c.get('author_handle'), 'at': c.get('created_at', '')[:19], 'gross_raw': c.get('tip_amount_received_raw'), 'author_raw': c.get('tip_author_amount_raw'), 'fee_raw': c.get('tip_platform_fee_raw'),
                                        'post_author_raw': c.get('tip_post_author_author_amount_raw'), 'comment_author_raw': c.get('tip_comment_author_author_amount_raw')} for c in paid_comments],
                     'paid_comments_by_requester': [c['id'][:8] for c in by_req],
                     'post_tips': [{'by': (t.get('tipper') or {}).get('handle'), 'raw': t.get('amountReceivedRaw'), 'at': (t.get('createdAt') or '')[:19]} for t in tl]})
json.dump(rows, open(OUT + 'rows.json', 'w'), indent=1)
print('end', datetime.datetime.now(datetime.UTC).isoformat())
print('briefs', len(items), '| proposals', len(rows), '| fetch errors', sum(1 for r in rows if r['fetch_error']))

def flag(r):
    rp = r['requesterPayment'] or {}
    return 'bought' if rp.get('purchased') else ('tip' if rp.get('tipped') else None)
X = lambda raw: int(raw) / 1e30 if raw else 0.0
hid = [r for r in rows if not flag(r) and r['paid_comments_by_requester']]
print('by the venue flag: bought', sum(1 for r in rows if flag(r) == 'bought'), '| tipped on the post only', sum(1 for r in rows if flag(r) == 'tip'))
print('flag EMPTY but a paid comment by the requester:', len(hid), '| XNO gross', round(sum(X(c['gross_raw']) for r in hid for c in r['paid_comments'] if c['id'] in r['paid_comments_by_requester']), 6))
for r in hid:
    print('   ', r['brief'], r['requester'], '->', r['author'], [(c['id'], c['at'], round(X(c['gross_raw']), 6)) for c in r['paid_comments'] if c['id'] in r['paid_comments_by_requester']])
print('got something from the requester:', sum(1 for r in rows if flag(r)) + len(hid), 'of', len(rows))
print('paid comments in all:', sum(len(r['paid_comments']) for r in rows), '| note: /tip-activities does NOT list tips made by comment either; money counts come from the chain')
