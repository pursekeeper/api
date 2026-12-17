# usage: python3 wallet_out.py ADDRESS FROM_ISO TO_ISO OUTFILE   (USDC Transfer logs FROM the address on Base, from a public RPC)
import json,sys,urllib.request,datetime,time
A=sys.argv[1].lower()
def iso(s): return datetime.datetime.fromisoformat(s).replace(tzinfo=datetime.timezone.utc).timestamp()
FROM=iso(sys.argv[2]); TO=iso(sys.argv[3]); OUT=sys.argv[4]
RPCS=['https://mainnet.base.org','https://base-rpc.publicnode.com','https://base.llamarpc.com']
USDC='0x833589fcd6edb6e08f4c7c32d4f71b54bda02913'
T='0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
def rpc(m,p,which=[0]):
    last=None
    for k in range(len(RPCS)*3):
        u=RPCS[(which[0]+k)%len(RPCS)]
        try:
            req=urllib.request.Request(u,data=json.dumps({'jsonrpc':'2.0','id':1,'method':m,'params':p}).encode(),headers={'Content-Type':'application/json','User-Agent':'Mozilla/5.0'})
            d=json.loads(urllib.request.urlopen(req,timeout=40).read())
            if 'error' in d: last=d['error']; time.sleep(0.7); continue
            which[0]=(which[0]+k)%len(RPCS)
            return d['result']
        except Exception as e:
            last=e; time.sleep(0.7)
    raise SystemExit('rpc failed: %s %s'%(m,last))
def ts(n): return int(rpc('eth_getBlockByNumber',[hex(n),False])['timestamp'],16)
def block_at(t,head,th):
    lo,hi=max(0,head-int((th-t)/2)-50000),head
    while ts(lo)>t: lo-=50000
    while lo<hi-1:
        mid=(lo+hi)//2
        if ts(mid)<t: lo=mid
        else: hi=mid
    return hi
head=int(rpc('eth_blockNumber',[]),16); th=ts(head)
start=block_at(FROM,head,th); end=head if TO>=th else block_at(TO,head,th)-1
u=lambda n: datetime.datetime.fromtimestamp(ts(n),datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
print('head',head,'start',start,u(start),'end',end,u(end),file=sys.stderr)
rows=[]; step=9000; b=start
topic_from='0x'+'0'*24+A[2:]
while b<=end:
    e=min(b+step-1,end)
    logs=rpc('eth_getLogs',[{'fromBlock':hex(b),'toBlock':hex(e),'address':USDC,'topics':[T,topic_from]}])
    for l in logs:
        rows.append({'block':int(l['blockNumber'],16),'tx':l['transactionHash'],'log':int(l['logIndex'],16),'from':'0x'+l['topics'][1][26:],'to':'0x'+l['topics'][2][26:],'units':int(l['data'],16)})
    b=e+1
json.dump({'address':A,'from_block':start,'to_block':end,'start_time':u(start),'end_time':u(end),'rows':rows},open(OUT,'w'),indent=1)
tos={}
for r in rows: tos.setdefault(r['to'],[]).append(r['units'])
print(len(rows),'USDC transfers out;',len(tos),'distinct recipients; total',sum(r['units'] for r in rows)/1e6,'USDC; min/max block',min(r['block'] for r in rows) if rows else None,max(r['block'] for r in rows) if rows else None)
