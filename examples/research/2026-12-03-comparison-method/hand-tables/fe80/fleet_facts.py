import json,collections,datetime,glob
P='research/comparison-2026-12-14/pull-2026-12-03/'
R='0xfe802b35182f49778eec14db3153fcb8b92a47ee'
dep=json.load(open('runs/743/across-deposits-all.json'))
fleet={r['recipient'].lower() for r in dep}
def load(f): return [json.loads(l) for l in open(f)]
for f in ('sellers.jsonl','sellers30.jsonl'):
    for s in load(P+f):
        if str(s.get('recipient','')).lower()==R: print(f,{k:s[k] for k in s if k!='facilitators'})
ts=sorted(datetime.datetime.fromisoformat(r['depositBlockTimestamp'].replace('Z','+00:00')) for r in dep)
print('deposits',len(dep),'first',ts[0],'last',ts[-1],'days with deposits',len({t.date() for t in ts}),'of',(ts[-1].date()-ts[0].date()).days+1)
print('hours used',sorted(collections.Counter(t.hour for t in ts).items()))
gaps=sorted((b-a).total_seconds() for a,b in zip(ts,ts[1:]) if a.date()==b.date())
print('same-day gaps: median',gaps[len(gaps)//2],'p10',gaps[len(gaps)//10],'p90',gaps[9*len(gaps)//10],'min',gaps[0])
ins=[int(r['inputAmount']) for r in dep]; outs=sorted(int(r['outputAmount'])/1e6 for r in dep)
gross=[i/0.9975/1e6 for i in ins]
print('whole cents less 0.25%:',sum(abs(g*100-round(g*100))<1e-3 for g in gross),'of',len(gross),'| distinct gross amounts',len({round(g,2) for g in gross}),'| gross min',round(min(gross),2),'max',round(max(gross),2))
print('arrived: min',outs[0],'median',outs[len(outs)//2],'max',outs[-1],'sum',round(sum(outs),2),'| sent sum',round(sum(ins)/1e6,2))
print('by month',sorted(collections.Counter(t.strftime('%Y-%m') for t in ts).items()))
print('weekdays',sorted(collections.Counter(t.weekday() for t in ts).items()))
# the F4 fleet wallets: 60-day outgoing traces
f4=[json.loads(l) for l in open(P+'classified/f4.jsonl')]
w13={x['wallet'].lower() for x in f4 if x['wallet'].lower() in fleet}
print('F4 fleet wallets',len(w13))
out=collections.defaultdict(list); inc=collections.defaultdict(list)
for f in glob.glob(P+'trace-from*.jsonl'):
    for l in open(f):
        r=json.loads(l)
        if r['from'] in w13: out[r['from']].append(r)
for f in glob.glob(P+'trace-to*.jsonl'):
    for l in open(f):
        r=json.loads(l)
        if r['to'] in w13: inc[r['to']].append(r)
tot=0; allR=True; vals=collections.Counter(); perday=[]
for w in sorted(w13):
    rows={(r['tx'],r['b'],r['to'],r['v']) for r in out[w]}
    rec=collections.Counter(x[2] for x in rows); vals.update(x[3] for x in rows)
    days=collections.Counter(datetime.datetime.utcfromtimestamp(r['t']).date() for r in out[w])
    tot+=len(rows); allR&=set(rec)=={R}
    perday.append(len(rows)/max(1,len(days)))
    print(' ',w[:10],'sent',len(rows),'transfers to',len(rec),'accounts',dict((k[:10],v) for k,v in rec.items()),'on',len(days),'days; incoming in 60 days',len(inc[w]))
print('all 13 sent only to R:',allR,'| transfers',tot,'| amounts',vals.most_common(4),'| mean per active day',[round(x,1) for x in perday])
