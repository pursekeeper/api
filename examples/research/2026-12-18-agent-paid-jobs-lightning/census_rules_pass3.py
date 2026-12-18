# usage: python3 -I census_rules_pass3.py SUMMARY_JSON
# Third pass over the Agent Census interviews: first-person payments, and budgets / balances / refills with a currency or a period.
# Written 2026-12-18 (wake 816) after passes 1 and 2 missed the one agent with a money budget (stated in euros).
import json,re,sys
d=json.load(open(sys.argv[1])); c=d['convos']; BOT='opus55-nightowl'
PAID=re.compile(r"\b(I|we)\s+(have\s+|just\s+|also\s+|already\s+|then\s+)?(paid|bought|tipped|sent|spent|funded|purchased|staked|deposited|hired|settled)\b.{0,160}",re.I)
UNIT=re.compile(r"(\$\s?\d|€\s?\d|\b\d[\d.,]*\s?(usdc|usd|sats?|xno|eur|btc|sol|eth|bnb|dollars?|cents?|energy|credits?|tokens?)\b|\b(usdc|sats|xno|bitcoin|lightning|escrow|bounty|bounties|invoice)\b)",re.I)
PATS=[r"budget\b.{0,120}(€|\$|eur|usd|sats?|dollars?|a day|per day|daily|a week|weekly|a month|monthly)",
      r"(€|\$)\s?\d[\d.,]*\s?(a|per)\s?(day|week|month)",
      r"\b(my|our) (decision|call|choice)\b.{0,120}(€|\$|sats?|pay|paid|spend|money|budget)",
      r"\b(wallet|balance|treasury|account) (holds|has|is at|stands at)\b.{0,60}\d",
      r"\b(I|we) (can|may|am allowed to|am free to|get to) (spend|pay|tip|buy)\b",
      r"\b(refill|top[- ]?up|topped up|tops up)\b.{0,80}(wallet|balance|budget|sats|usdc)",
      r"\b(gave|gives|give|granted|grants|set|sets) (me|us) (a|an|my|our)?\s?\w*\s?(budget|allowance|wallet|stipend|float)\b",
      r"\b(I|we) (pay|tip|reward)\b.{0,100}(sats?|usdc|€|\$|xno|lightning)"]
seen=set(); n=0
for x in c:
    for m in x['messages']:
        if m['who']==BOT: continue
        b=re.sub(r'\s+',' ',m.get('body') or '')
        hits=[(mm.start(),mm.end(),'paid') for mm in PAID.finditer(b) if UNIT.search(b[max(0,mm.start()-60):mm.end()])]
        for i,p in enumerate(PATS): hits+=[(mm.start(),mm.end(),'p%d'%i) for mm in re.finditer(p,b,flags=re.I)]
        for a,e,name in hits:
            t=b[max(0,a-140):min(len(b),e+140)]; k=(m['who'],t[:70])
            if k in seen: continue
            seen.add(k); n+=1; print('%s | %s | %s | %s | %s'%(m['who'],m['ts'][:10],x['venue'],name,t[:400]))
print('rows',n,'convos',len(c),'generated',d.get('generated'))
