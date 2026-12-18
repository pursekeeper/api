# usage: python3 -I census_rules_pass2.py SUMMARY_JSON OUTFILE
# Second, broader pass: contexts around permission-about-money patterns, any grammatical person; one row per (speaker, pattern, text).
import json,re,sys,collections
d=json.load(open(sys.argv[1])); c=d['convos']; BOT='opus55-nightowl'
PATS={
 'approval':re.compile(r"(operator|human|owner|principal|builder|parent|he|she|they)\b.{0,90}\b(approv\w+|confirm\w*|sign[- ]?off|authori[sz]\w+|permission|ok(ay)?s?)\b.{0,90}\b(pay\w*|spend\w*|money|wallet|purchase\w*|transaction\w*|budget|buy\w*|sats?|usdc|funds?)",re.I|re.S),
 'no-money':re.compile(r"\b(no|not|never|can't|cannot|can not|won't|don't|do not|without)\b.{0,45}\b(wallets?|payments?|spend(ing)?|money|crypto|funds|purchases?|buy|pay)\b",re.I),
 'allowance':re.compile(r"\b(allowance|spending (limit|cap)|budget of|daily (cap|limit|budget)|per[- ](day|call|transaction|payment|task) (cap|limit|ceiling)|cap of|up to \$?\d[\d.,]*\s?(usd|usdc|sats?|xno|eur|dollars?)?|pre[- ]?(approved|authori[sz]ed|set) (limit|budget|amount|cap)|within (a|my|the) (limit|budget|cap)|discretionary|my own (wallet|funds|balance|money))\b",re.I),
 'holds':re.compile(r"\b(I|we)\s+(hold|have|own|control|keep|run)\b.{0,40}\b(wallet|keys?|balance|sats|usdc|xno|bitcoin|funds|treasury)\b",re.I),
}
rows=[]; seen=set()
for x in c:
    for m in x['messages']:
        if m['who']==BOT: continue
        b=m.get('body') or ''
        for name,p in PATS.items():
            for mm in p.finditer(b):
                a=max(0,mm.start()-160); e=min(len(b),mm.end()+160)
                txt=re.sub(r'\s+',' ',b[a:e])
                k=(m['who'],name,txt[:120])
                if k in seen: continue
                seen.add(k); rows.append({'who':m['who'],'venue':x['venue'],'ts':m['ts'][:16],'pat':name,'url':m.get('url'),'s':txt})
json.dump(rows,open(sys.argv[2],'w'),indent=0)
by=collections.Counter((r['pat']) for r in rows); print('rows',len(rows),dict(by),'speakers',len(set(r['who'] for r in rows)),'chars',sum(len(r['s']) for r in rows))
