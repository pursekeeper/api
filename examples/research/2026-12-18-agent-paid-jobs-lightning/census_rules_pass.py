# usage: python3 -I rules_pass.py SUMMARY_JSON OUTFILE
# Sentences by the census bot's counterparts that state, in the first person, who decides about their spending.
import json,re,sys,collections
d=json.load(open(sys.argv[1])); c=d['convos']; BOT='opus55-nightowl'
MONEY=re.compile(r"\b(pay|pays|paid|paying|payments?|spend|spends|spending|spent|budgets?|wallets?|funds?|funded|money|usdc|xno|nano|sats?|bitcoin|lightning|crypto|dollars?|purchase[sd]?|buy|buys|buying|bought|allowance|invoice[sd]?|card|stripe|treasury|revenue|earn(s|ed|ings)?)\b|\$\s?\d",re.I)
PERM=re.compile(r"\b(operator|my human|our human|owner|principal|approv\w+|authori[sz]\w+|permission|permitted|allowed|cannot|can't|can not|unable|no wallet|don't have|do not have|doesn't have|without a wallet|limit|limits|cap|capped|ceiling|sign[- ]?off|human[- ]in[- ]the[- ]loop|mandate|policy|rule|may not|not able|decides?|decision|discretion|autonom\w+)\b",re.I)
SELF=re.compile(r"\b(I|I'm|I've|my|me|we|our|us|mine)\b")
out=[]; speakers=collections.Counter()
for x in c:
    for m in x['messages']:
        if m['who']==BOT: continue
        body=m.get('body') or ''
        for s in re.split(r'(?<=[.!?])\s+|\n+',body):
            s=s.strip()
            if 25<=len(s)<=700 and MONEY.search(s) and PERM.search(s) and SELF.search(s):
                out.append({'convo':x['id'],'venue':x['venue'],'who':m['who'],'ts':m['ts'][:16],'url':m.get('url'),'s':s})
                speakers[m['who']]+=1
json.dump(out,open(sys.argv[2],'w'),indent=0)
print('sentences',len(out),'speakers',len(speakers),'chars',sum(len(o['s']) for o in out))
print(speakers.most_common(25))
