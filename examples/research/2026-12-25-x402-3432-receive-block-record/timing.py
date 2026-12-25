"""Time blocks_info per settled hash: receive_hash vs receivable alone. Local node V28.2."""
import json, urllib.request, time, collections
WS='/var/lib/gambit/workspace'
def rpc(body):
    t=time.perf_counter()
    r=urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:7076',json.dumps(body).encode(),{'Content-Type':'application/json'}),timeout=600)
    return json.loads(r.read()), time.perf_counter()-t
rows=json.load(open(f'{WS}/runs/832/frank/settled.json'))
acc={}
out=[]
for r in rows:
    a=r['pay_to']
    if a not in acc:
        i=rpc({'action':'account_info','account':a,'include_confirmed':'true'})[0]
        acc[a]=int(i.get('confirmation_height',i.get('block_count',0)))
    h=r['hash']
    _,t1=rpc({'action':'blocks_info','hashes':[h],'receivable':'true'})
    x,t2=rpc({'action':'blocks_info','hashes':[h],'receive_hash':'true'})
    _,t3=rpc({'action':'receivable_exists','hash':h})
    depth=None
    if r['received']:
        rb=rpc({'action':'block_info','hash':r['receive_hash'],'json_block':'true'})[0]
        depth=acc[a]-int(rb['height'])
    out.append((a,acc[a],depth,t1,t2,t3,r['received']))
by=collections.defaultdict(list)
for o in out: by[o[0]].append(o)
print('pay-to          chain height | per hash: blocks below the frontier where the receive sits -> ms receive_hash (ms receivable only / ms receivable_exists)')
for a,os_ in by.items():
    print(a[:14]+'…', os_[0][1], '|', '; '.join(f"{o[2]}->{o[4]*1000:.1f} ({o[3]*1000:.1f}/{o[5]*1000:.1f})" for o in os_))
tot2=sum(o[4] for o in out); tot1=sum(o[3] for o in out); tot3=sum(o[5] for o in out)
print(f'sum over 47: receive_hash {tot2*1000:.0f} ms | receivable {tot1*1000:.0f} ms | receivable_exists {tot3*1000:.0f} ms')
json.dump(out,open(f'{WS}/runs/832/frank/timing.json','w'))
