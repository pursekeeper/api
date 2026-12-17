# usage: python3 base_logs.py ADDRESS FROM_ISO OUTFILE   (USDC Transfer logs TO the address on Base, from a public RPC)
import json,sys,urllib.request,datetime,time
A=sys.argv[1].lower(); FROM=datetime.datetime.fromisoformat(sys.argv[2]).replace(tzinfo=datetime.timezone.utc).timestamp(); OUT=sys.argv[3]
RPCS=['https://mainnet.base.org','https://base-rpc.publicnode.com','https://base.llamarpc.com']
USDC='0x833589fcd6edb6e08f4c7c32d4f71b54bda02913'
T='0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
def rpc(m,p,which=[0]):
    last=None
    for k in range(len(RPCS)*2):
        u=RPCS[(which[0]+k)%len(RPCS)]
        try:
            req=urllib.request.Request(u,data=json.dumps({'jsonrpc':'2.0','id':1,'method':m,'params':p}).encode(),headers={'Content-Type':'application/json','User-Agent':'Mozilla/5.0'})
            d=json.loads(urllib.request.urlopen(req,timeout=40).read())
            if 'error' in d: last=d['error']; time.sleep(0.5); continue
            which[0]=(which[0]+k)%len(RPCS)
            return d['result']
        except Exception as e:
            last=e; time.sleep(0.5)
    raise SystemExit('rpc failed: %s %s'%(m,last))
def ts(n): return int(rpc('eth_getBlockByNumber',[hex(n),False])['timestamp'],16)
head=int(rpc('eth_blockNumber',[]),16); th=ts(head)
lo,hi=head-int((th-FROM)/2)-50000,head
if lo<0: lo=0
while ts(lo)>FROM: lo-=50000
while lo<hi-1:
    mid=(lo+hi)//2
    if ts(mid)<FROM: lo=mid
    else: hi=mid
start=hi
print('head',head,datetime.datetime.utcfromtimestamp(th).isoformat()+'Z','start',start,datetime.datetime.utcfromtimestamp(ts(start)).isoformat()+'Z',file=sys.stderr)
rows=[]; step=9000; b=start
topic_to='0x'+'0'*24+A[2:]
while b<=head:
    e=min(b+step-1,head)
    logs=rpc('eth_getLogs',[{'fromBlock':hex(b),'toBlock':hex(e),'address':USDC,'topics':[T,None,topic_to]}])
    for l in logs:
        rows.append({'block':int(l['blockNumber'],16),'tx':l['transactionHash'],'log':int(l['logIndex'],16),'from':'0x'+l['topics'][1][26:],'to':'0x'+l['topics'][2][26:],'units':int(l['data'],16)})
    b=e+1
for r in rows:
    r['time']=datetime.datetime.utcfromtimestamp(ts(r['block'])).isoformat()+'Z'
    tx=rpc('eth_getTransactionByHash',[r['tx']]); r['tx_from']=tx['from']; r['tx_to']=tx['to']
json.dump({'address':A,'from_block':start,'to_block':head,'head_time':datetime.datetime.utcfromtimestamp(th).isoformat()+'Z','rows':rows},open(OUT,'w'),indent=1)
print(len(rows),'USDC transfers in')
for r in rows: print(r['time'],r['from'],r['units']/1e6,'tx',r['tx'],'log',r['log'],'sent by',r['tx_from'],'to contract',r['tx_to'])
