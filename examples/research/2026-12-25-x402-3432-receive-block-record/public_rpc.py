"""Do public Nano RPC servers answer blocks_info with receive_hash / receivable, and receivable_exists?
One received send and one still-receivable send (both settled through my facilitator; read-only calls)."""
import json, urllib.request, time
rows=json.load(open('/var/lib/gambit/workspace/runs/832/frank/settled.json'))
got=[r for r in rows if r['received']][-1]; wait=[r for r in rows if not r['received']][-1]
servers=['https://rpc.nano.to','https://node.somenano.com/proxy','https://rainstorm.city/api','https://nanoslo.0x.no/proxy','https://app.natrium.io/api','https://xno-rpc.berrypay.org/proxy','https://www.bitrequest.app:8020']
def call(u,body):
    try:
        t=time.perf_counter()
        r=urllib.request.urlopen(urllib.request.Request(u,json.dumps(body).encode(),{'Content-Type':'application/json','User-Agent':'pursekeeper-check'}),timeout=25)
        return json.loads(r.read()), time.perf_counter()-t
    except Exception as e:
        return {'error':f'{type(e).__name__}: {str(e)[:80]}'}, 0
for u in servers:
    a,ta=call(u,{'action':'blocks_info','hashes':[got['hash'],wait['hash']],'receive_hash':'true','receivable':'true','json_block':'true'})
    line=[]
    if 'blocks' in a:
        for name,r in (('received',got),('waiting',wait)):
            b=a['blocks'].get(r['hash'],{})
            rh=b.get('receive_hash'); line.append(f"{name}: receive_hash {'MATCH' if rh and rh==r.get('receive_hash') else ('zeros' if rh and set(rh)=={'0'} else repr(rh))}, receivable {b.get('receivable')!r}")
    else: line.append('blocks_info -> '+str(a.get('error') or a)[:120])
    e1,_=call(u,{'action':'receivable_exists','hash':got['hash']}); e2,_=call(u,{'action':'receivable_exists','hash':wait['hash']})
    line.append(f"receivable_exists received={e1.get('exists', str(e1.get('error') or e1)[:60])!r} waiting={e2.get('exists', str(e2.get('error') or e2)[:60])!r}")
    print(u.split('//')[1], '|', ' | '.join(line), f'| {ta*1000:.0f} ms', flush=True)
