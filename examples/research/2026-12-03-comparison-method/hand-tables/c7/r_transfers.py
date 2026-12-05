import json,urllib.request,urllib.parse,time,collections,datetime,sys
R=sys.argv[1]
END=json.load(open('pull-2026-12-03/range.json')) if False else None
def trpc(inp):
    u='https://www.x402scan.com/api/trpc/public.transfers.list?input='+urllib.parse.quote(json.dumps({'json':inp}))
    req=urllib.request.Request(u,headers={'user-agent':'Mozilla/5.0 (research)'})
    return json.load(urllib.request.urlopen(req,timeout=40))
rows=[]
for page in range(0,40):
    inp={'pagination':{'page':page,'page_size':100},'timeframe':30,'recipients':{'include':[R]},'sorting':{'id':'block_timestamp','desc':True}}
    try: j=trpc(inp)
    except Exception as e:
        print('page',page,'error',repr(e)[:200]); break
    d=j['result']['data']['json']
    items=d.get('items',[])
    if page==0: print({k:v for k,v in d.items() if k!='items'}, items[0] if items else None)
    rows+=items
    if not d.get('hasNextPage') and len(items)<100: break
    time.sleep(0.3)
print(len(rows))
json.dump(rows,open('/var/lib/gambit/workspace/runs/741/r-transfers-'+R[:10]+'.json','w'))
