import json,urllib.request,time,random,collections
URL='https://mainnet.base.org'
def rpc(m,p,tries=6):
    body=json.dumps({'jsonrpc':'2.0','id':1,'method':m,'params':p}).encode(); err=None
    for a in range(tries):
        try:
            r=json.loads(urllib.request.urlopen(urllib.request.Request(URL,data=body,headers={'content-type':'application/json','user-agent':'research-client'}),timeout=30).read())
            if 'result' in r: return r['result']
            err=r.get('error')
        except Exception as e: err=repr(e)[:100]
        time.sleep(4)
    return {'err':err}
USDC='0x833589fcd6edb6e08f4c7c32d4f71b54bda02913'
def bal(P,b='latest'):
    r=rpc('eth_call',[{'to':USDC,'data':'0x70a08231'+P[2:].rjust(64,'0')},b if b=='latest' else hex(b)])
    return None if isinstance(r,dict) else (0 if r=='0x' else int(r,16))
dep=json.load(open('runs/743/across-deposits-all.json'))
amt={r['recipient'].lower():int(r['outputAmount']) for r in dep}
when={r['recipient'].lower():r['depositBlockTimestamp'][:10] for r in dep}
b30={json.loads(l)['sender'].lower() for l in open('research/comparison-2026-12-14/pull-2026-12-03/buyers30.jsonl')}
b7={json.loads(l)['sender'].lower() for l in open('research/comparison-2026-12-14/pull-2026-12-03/buyers.jsonl')}
idle=sorted(a for a in amt if a not in b30); active=sorted(a for a in amt if a in b7)
rnd=random.Random(20261205)
out={'idle':[],'active':[]}
for name,pool in (('idle',idle),('active',active)):
    for a in rnd.sample(pool,15):
        b=bal(a); time.sleep(0.4)
        n=rpc('eth_getTransactionCount',[a,'latest']); time.sleep(0.4)
        c=rpc('eth_getCode',[a,'latest']); time.sleep(0.4)
        out[name].append({'wallet':a,'funded':amt[a]/1e6,'funded_on':when[a],'usdc_now':None if b is None else b/1e6,'nonce':int(n,16) if isinstance(n,str) else n,'code_bytes':(len(c)-2)//2 if isinstance(c,str) else c})
        print(name,out[name][-1],flush=True)
print('fleet',len(amt),'idle (not a payer in 30 days)',len(idle),'active in the week',len(active))
json.dump(out,open('runs/743/fleet-state-sample.json','w'),indent=1)
