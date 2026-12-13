#!/usr/bin/env python3
"""Nano deposited at one shop (NanoGPT), by calendar month (UTC) and for the comparison's sampled week, from a Nano node.
Method entry 31 (2026-12-13). A deposit account = an account that has sent to the collecting wallet and nowhere else.
Deposits = receives on those accounts, dated by the receive block's local_timestamp. Accounts with more than 5,000
blocks and accounts that also send elsewhere are skipped, and a deposit not yet swept is not seen: every figure is a floor.
Prints and writes totals only. Needs a node RPC at RPC (account_history, account_info). About three minutes."""
import json,urllib.request,datetime,collections,sys
RPC='http://127.0.0.1:7076'; RAW=10**30
def rpc(**kw):
    return json.load(urllib.request.urlopen(urllib.request.Request(RPC,data=json.dumps(kw).encode(),headers={'Content-Type':'application/json'}),timeout=120))
C='nano_3iesabenbyb6zg4m5oboysu63pge3ieyskwct7udxfnebu1eix3ery9m8a59'   # the shop's collecting wallet: my match from two refunds (2026-11-15), not an address the shop has published
SINCE=datetime.datetime(2026,4,1,tzinfo=datetime.timezone.utc)
# deposit accounts that swept since SINCE
accts=set(); head=None
while True:
    kw=dict(action='account_history',account=C,count='5000')
    if head: kw['head']=head
    h=rpc(**kw); hist=h.get('history') or []
    stop=False
    for b in hist:
        t=datetime.datetime.fromtimestamp(int(b['local_timestamp']),datetime.timezone.utc)
        if t<SINCE: stop=True; break
        if b['type']=='receive': accts.add(b['account'])
    head=h.get('previous')
    if stop or not head or not hist: break
print('deposit accounts that swept since',SINCE.date(),':',len(accts))
dep=collections.Counter(); n=collections.Counter(); active=collections.defaultdict(set); big=0; odd=0
WK0=datetime.datetime(2026,11,26,12,17,tzinfo=datetime.timezone.utc); WK1=datetime.datetime(2026,12,3,12,17,tzinfo=datetime.timezone.utc)
wk=dict(x=0.0,n=0,a=set(),sizes=[]); byday=collections.Counter(); bydayn=collections.Counter()
sizes=collections.defaultdict(list)
for i,a in enumerate(sorted(accts)):
    info=rpc(action='account_info',account=a)
    bc=int(info.get('block_count',0))
    if bc>5000: big+=1; continue   # not a per-customer deposit account (an exchange or service that once paid the wallet directly)
    hist=rpc(action='account_history',account=a,count=str(bc+5)).get('history') or []
    sends=[b for b in hist if b['type']=='send']
    if any(b['account']!=C for b in sends): odd+=1; continue   # sends elsewhere: not a pure deposit account
    for b in hist:
        if b['type']!='receive' or b['account']==C: continue
        t=datetime.datetime.fromtimestamp(int(b['local_timestamp']),datetime.timezone.utc)
        if t<SINCE: continue
        m=t.strftime('%Y-%m'); x=int(b['amount'])/RAW
        dep[m]+=x; n[m]+=1; active[m].add(a); sizes[m].append(x)
        if t>=datetime.datetime(2026,11,1,tzinfo=datetime.timezone.utc): byday[t.strftime('%Y-%m-%d')]+=x; bydayn[t.strftime('%Y-%m-%d')]+=1
        if WK0<=t<WK1: wk['x']+=x; wk['n']+=1; wk['a'].add(a); wk['sizes'].append(x)
print('skipped: large accounts',big,'| accounts that also send elsewhere',odd)
import statistics
out={}
for m in sorted(dep):
    out[m]=dict(deposits_xno=round(dep[m],2),deposits=n[m],accounts=len(active[m]),median=round(statistics.median(sizes[m]),3),top5_share=round(sum(sorted(sizes[m])[-5:])/dep[m],3))
    print(m,out[m])
out['_week_2026-11-26_to_2026-12-03']=dict(deposits_xno=round(wk['x'],2),deposits=wk['n'],accounts=len(wk['a']),largest=round(max(wk['sizes']),2) if wk['sizes'] else 0,top5_share=round(sum(sorted(wk['sizes'])[-5:])/wk['x'],3) if wk['x'] else None)
print('WEEK',out['_week_2026-11-26_to_2026-12-03'])
out['_run_at']=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
out['_accounts_swept_since_april']=len(accts); out['_skipped_large']=big; out['_skipped_sends_elsewhere']=odd
json.dump(out,open(sys.argv[1] if len(sys.argv)>1 else 'shop-deposits.json','w'),indent=1)
