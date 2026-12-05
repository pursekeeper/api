import json,urllib.request,time
URL='https://mainnet.base.org'
USDC='0x833589fcd6edb6e08f4c7c32d4f71b54bda02913'; MC='0xca11bde05977b3631167028862be2a173976ca11'
def rpc(m,p,tries=6):
    body=json.dumps({'jsonrpc':'2.0','id':1,'method':m,'params':p}).encode(); err=None
    for a in range(tries):
        try:
            r=json.loads(urllib.request.urlopen(urllib.request.Request(URL,data=body,headers={'content-type':'application/json','user-agent':'research-client'}),timeout=60).read())
            if 'result' in r: return r['result']
            err=r.get('error')
        except Exception as e: err=repr(e)[:100]
        time.sleep(5)
    raise SystemExit('rpc failed '+str(err))
def w(n): return hex(n)[2:].rjust(64,'0')
def multi_bal(addrs,block):
    N=len(addrs); parts=[w(0x20),w(N)]
    parts+=[w(N*32+i*192) for i in range(N)]
    for a in addrs:
        cd='70a08231'+a[2:].rjust(64,'0')
        parts+=[USDC[2:].rjust(64,'0'),w(0),w(0x60),w(36),cd.ljust(128,'0')]
    res=rpc('eth_call',[{'to':MC,'data':'0x82ad56cb'+''.join(parts)},block])[2:]
    arr=64  # after the first offset word: length at 64..128
    n=int(res[arr:arr+64],16); assert n==N
    base=arr+64; out=[]
    for i in range(N):
        off=int(res[base+i*64:base+(i+1)*64],16)*2
        t=base+off
        ok=int(res[t:t+64],16); ln=int(res[t+128:t+192],16)
        assert ok==1 and ln==32,(i,ok,ln)
        out.append(int(res[t+192:t+256],16))
    return out
dep=json.load(open('runs/743/across-deposits-all.json'))
fleet=sorted({r['recipient'].lower() for r in dep})
amt={r['recipient'].lower():int(r['outputAmount']) for r in dep}
head=int(rpc('eth_blockNumber',[]),16)-20
blk=rpc('eth_getBlockByNumber',[hex(head),False]); when=time.strftime('%Y-%m-%d %H:%M:%SZ',time.gmtime(int(blk['timestamp'],16)))
bal={}
for i in range(0,len(fleet),150):
    chunk=fleet[i:i+150]
    for a,b in zip(chunk,multi_bal(chunk,hex(head))): bal[a]=b
    time.sleep(1.2)
R='0xfe802b35182f49778eec14db3153fcb8b92a47ee'
rb=multi_bal([R],hex(head))[0]
# one check of the batch call against a plain balanceOf
one=int(rpc('eth_call',[{'to':USDC,'data':'0x70a08231'+fleet[0][2:].rjust(64,'0')},hex(head)]),16); assert one==bal[fleet[0]]
given=sum(amt.values()); left=sum(bal.values())
print('block',head,when,'wallets',len(bal))
print('given',given/1e6,'left in the wallets',left/1e6,'gone',(given-left)/1e6,'| recipient holds',rb/1e6,'| gone minus recipient',(given-left-rb)/1e6)
print('wallets above what they were given',sum(1 for a in fleet if bal[a]>amt[a]),'| untouched',sum(1 for a in fleet if bal[a]==amt[a]),'| under one cent',sum(1 for a in fleet if bal[a]<10000),'| spent something and holding a cent or more',sum(1 for a in fleet if 10000<=bal[a]<amt[a]))
sp=[amt[a]-bal[a] for a in fleet]; print('not a multiple of 0.001 spent',sum(1 for s in sp if s%1000),'max spent',max(sp)/1e6)
json.dump({'block':head,'when':when,'recipient_balance':rb,'given':given,'left':left,'balances':bal},open('runs/743/fleet-balances.json','w'))
