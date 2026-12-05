import json,collections,sys,datetime
R=sys.argv[1].lower()
out=collections.defaultdict(lambda:[0,0,10**18,0]); inn=collections.defaultdict(lambda:[0,0,10**18,0])
import glob
for fn in glob.glob('trace-from*.jsonl'):
    for l in open(fn):
        if R not in l: continue
        r=json.loads(l)
        if r['from']==R:
            o=out[r['to']]; o[0]+=1; o[1]+=int(r['v']); o[2]=min(o[2],r['t']); o[3]=max(o[3],r['t'])
for fn in glob.glob('trace-to*.jsonl'):
    for l in open(fn):
        if R not in l: continue
        r=json.loads(l)
        if r['to']==R:
            o=inn[r['from']]; o[0]+=1; o[1]+=int(r['v']); o[2]=min(o[2],r['t']); o[3]=max(o[3],r['t'])
d=lambda t: datetime.datetime.fromtimestamp(t,datetime.UTC).strftime('%m-%d %H:%M')
print('OUT of',R,': recipients',len(out),'transfers',sum(o[0] for o in out.values()),'dollars',round(sum(o[1] for o in out.values())/1e6,2))
for k,o in sorted(out.items(), key=lambda kv:-kv[1][1])[:12]: print('  ',k,o[0],round(o[1]/1e6,2),d(o[2]),d(o[3]))
print('IN to',R,'(only if it was in the to-trace): senders',len(inn),'transfers',sum(o[0] for o in inn.values()),'dollars',round(sum(o[1] for o in inn.values())/1e6,2))
for k,o in sorted(inn.items(), key=lambda kv:-kv[1][1])[:8]: print('  ',k,o[0],round(o[1]/1e6,2),d(o[2]),d(o[3]))
