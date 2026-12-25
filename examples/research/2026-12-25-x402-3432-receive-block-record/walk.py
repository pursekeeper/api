"""How long does blocks_info receive_hash take for the FIRST payment ever received by a long account chain?
(the node walks from the confirmed frontier down to the matching receive block). Local node V28.2, read-only."""
import json, urllib.request, time, sys
TO=240
def rpc(body):
    t=time.perf_counter()
    r=urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:7076',json.dumps(body).encode(),{'Content-Type':'application/json'}),timeout=TO)
    return json.loads(r.read()), time.perf_counter()-t
known=json.load(open('/var/lib/gambit/workspace/trace/nanolooker-knownAccounts.json'))
items=known if isinstance(known,list) else [dict(account=k,alias=v) for k,v in known.items()]
cands=[]
for it in items:
    a=it.get('account'); 
    if not a: continue
    i=rpc({'action':'account_info','account':a})[0]
    if 'block_count' in i: cands.append((int(i['block_count']),a,str(it.get('alias'))[:30]))
cands.sort()
print('known accounts read:',len(cands),'| largest:',[(c[0],c[2]) for c in cands[-6:]])
want=[1_000,10_000,100_000,300_000,1_000_000]
picked=[]
for w in want:
    c=min(cands,key=lambda c:abs(c[0]-w)); 
    if c not in picked: picked.append(c)
for n,a,alias in picked:
    h=rpc({'action':'account_history','account':a,'count':'5','reverse':'true','raw':'true'})[0]['history']
    src=None
    for b in h:
        if b.get('subtype') in ('receive','open') or b.get('type') in ('open','receive'):
            src=b.get('link') if b.get('type')=='state' else b.get('source'); break
    if not src or set(src)=={'0'}: print(n,alias,'no first receive found'); continue
    _,t1=rpc({'action':'blocks_info','hashes':[src],'receivable':'true'})
    _,t4=rpc({'action':'receivable_exists','hash':src})
    try:
        x,t2=rpc({'action':'blocks_info','hashes':[src],'receive_hash':'true'})
    except Exception as e:
        print(f"chain of {n:>9,} blocks [{alias}]: receive_hash NO ANSWER in {TO} s ({type(e).__name__}) | receivable only {t1*1000:.1f} ms | receivable_exists {t4*1000:.1f} ms", flush=True); break
    x2,t3=rpc({'action':'blocks_info','hashes':[src],'receive_hash':'true'})
    ok=set(x['blocks'][src]['receive_hash'])!={'0'}
    print(f"chain of {n:>9,} blocks [{alias}]: receive_hash found={ok} first call {t2:8.3f} s, second call {t3:8.3f} s | receivable only {t1*1000:.1f} ms | receivable_exists {t4*1000:.1f} ms", flush=True)
