import json,collections,urllib.request,datetime
R='0xc7c64f7a5d6bdd0e777fd7c8b07befc0d57fc4ff'
rows={}
for l in open('classified/f4.jsonl'):
    r=json.loads(l); rows[r['wallet']]=r
W=[w for w,r in rows.items() if any(p['recipient']==R for p in r['pairs'])]
Wset=set(W)
print('sampled wallets paying R:',len(W))
fund=collections.defaultdict(list)
for fn in ['trace-to.jsonl','trace-to-early.jsonl','trace-to-early2.jsonl']:
    for l in open(fn):
        r=json.loads(l)
        if r['to'] in Wset: fund[r['to']].append((r['t'],r['from'],int(r['v'])))
allf=collections.defaultdict(lambda:[set(),0,0])
for w,fs in fund.items():
    for t,f,v in fs:
        a=allf[f]; a[0].add(w); a[1]+=1; a[2]+=v
print('distinct funders of the',len(W),'wallets:',len(allf))
tot=sum(a[2] for a in allf.values())
print('total funded $',round(tot/1e6,2))
for f,a in sorted(allf.items(), key=lambda kv:-kv[1][2])[:14]:
    print('  ',f,'wallets',len(a[0]),'transfers',a[1],'$',round(a[2]/1e6,2),'| is itself a sampled payer of R' if f in Wset else '')
# dust funders (<$0.01)
dust=[f for f,a in allf.items() if a[2]<10000]
print('funders that sent under one cent in all:',len(dust))
# amounts pattern
amts=collections.Counter()
for w,fs in fund.items():
    for t,f,v in fs:
        if v>=1e6: amts[round(v/1e6,1)]+=1
print('funding amounts (>= $1):',amts.most_common(8))
# how many wallets funded only by purse family
fam={f for f,a in allf.items() if len(a[0])>=5}
print('funders of five or more:',len(fam))
only=[w for w in W if all((f in fam or v<10000 or f in Wset) for t,f,v in fund[w])]
print('wallets whose every funding of a cent or more came from those funders or from another sampled payer of R:',len(only))
nofund=[w for w in W if not fund[w]]
print('no funding in the 60 days:',len(nofund))
json.dump({'wallets':W,'funders':{f:[sorted(a[0]),a[1],a[2]] for f,a in allf.items()}},open('/var/lib/gambit/workspace/runs/741/c7-cluster.json','w'))
def rpc(m,p):
    req=urllib.request.Request('https://mainnet.base.org',data=json.dumps({'jsonrpc':'2.0','id':1,'method':m,'params':p}).encode(),headers={'content-type':'application/json','user-agent':'pursekeeper-research'})
    return json.load(urllib.request.urlopen(req,timeout=20)).get('result')
for a in [R,'0xc6e6103426a0076bf84de10f87b1c9237d9fe11b']+[f for f,_ in sorted(allf.items(), key=lambda kv:-kv[1][2])[:8]]:
    code=rpc('eth_getCode',[a,'latest']); n=int(rpc('eth_getTransactionCount',[a,'latest']),16)
    bal=int(rpc('eth_call',[{'to':'0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913','data':'0x70a08231'+'0'*24+a[2:]},'latest']),16)/1e6
    print(a,'code bytes',(len(code)-2)//2,code[:12] if len(code)>2 else '','nonce',n,'USDC now',round(bal,2))
