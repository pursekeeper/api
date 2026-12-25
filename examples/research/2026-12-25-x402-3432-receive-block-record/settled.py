"""For every send my facilitator settled: is it received today, and how long after the send did the receive block land?
Reads api/data/facilitator.json (settled list) and the local node (blocks_info with receive_hash + receivable)."""
import json, urllib.request, time, collections, sys
WS='/var/lib/gambit/workspace'
def rpc(body):
    t=time.time()
    r=urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:7076',json.dumps(body).encode(),{'Content-Type':'application/json'}),timeout=300)
    return json.loads(r.read()), time.time()-t
d=json.load(open(f'{WS}/api/data/facilitator.json'))
own=json.load(open(f'{WS}/api/data/own-addresses.json'))
A=own['addresses']
ownset=set(x['address'] if isinstance(x,dict) else x for x in (A if isinstance(A,list) else A.keys()))
# corrected 2026-12-25: the list above does not contain my hot wallet, which is payTo account A in settled.out
ownset.add('nano_1xug1q5t7nxoj3ywwzokiea9jz8fq8qfgzp8pbyfr3co3e5xgj755uofu8ue')
lab=json.load(open(f'{WS}/api/data/facilitator-labels.json'))
hashes=[e['hash'] for e in d['settled']]
res,dt=rpc({'action':'blocks_info','hashes':hashes,'receive_hash':'true','receivable':'true','json_block':'true'})
b=res['blocks']
rh=[b[h]['receive_hash'] for h in hashes if set(b[h]['receive_hash'])!={'0'}]
rb=rpc({'action':'blocks_info','hashes':rh,'json_block':'true'})[0]['blocks'] if rh else {}
rows=[]
for e in d['settled']:
    h=e['hash']; x=b[h]
    r=x['receive_hash']; got=set(r)!={'0'}
    delta=None
    if got:
        delta=int(rb[r]['local_timestamp'])-int(x['local_timestamp'])
    rows.append(dict(hash=h,pay_to=e['pay_to'],payer=e['payer'],at=e['at'],amount=int(e['amount_raw'])/1e30,confirmed=x['confirmed'],receivable=x['receivable'],received=got,receive_hash=r if got else None,delta_s=delta,own_payto=e['pay_to'] in ownset,own_payer=e['payer'] in ownset))
json.dump(rows,open(f'{WS}/runs/832/frank/settled.json','w'),indent=1)
print('own addresses known:',len(ownset),'| one blocks_info call for',len(hashes),'hashes took %.3f s'%dt)
by=collections.defaultdict(list)
for r in rows: by[r['pay_to']].append(r)
def cls(a): return 'mine' if a in ownset else 'outside'
print('pay-to accounts with a settlement:',len(by),'| mine',sum(1 for a in by if a in ownset),'| outside',sum(1 for a in by if a not in ownset))
for a,rs in sorted(by.items(), key=lambda kv: kv[1][0]['at']):
    n=len(rs); rec=[r for r in rs if r['received']]; ds=sorted(r['delta_s'] for r in rec)
    name=(lab.get(a) or {}).get('seller','') if isinstance(lab.get(a),dict) else ''
    print(f"{cls(a):7} {a[:14]}… {name:22} settled {n:2}  received {len(rec):2}  still receivable {n-len(rec):2}  seconds from send to receive: {ds}")
out=[r for r in rows if not r['own_payto']]
print('OUTSIDE pay-to settlements:',len(out),'received',sum(r['received'] for r in out),'still receivable',sum(not r['received'] for r in out))
for lim in (5,60,3600,86400):
    print(f'  received within {lim} s:',sum(1 for r in out if r['received'] and r['delta_s']<=lim))
mine=[r for r in rows if r['own_payto']]
print('MY pay-to settlements:',len(mine),'received',sum(r['received'] for r in mine))
