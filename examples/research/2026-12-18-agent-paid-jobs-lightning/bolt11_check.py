# usage: python3 -I bolt11_check.py RECEIPTS_JSON
# For each row with a 64-hex preimage: does sha256(preimage) equal the payment hash inside the row's BOLT11 invoice?
# Own decoder: bech32 data part -> 5-bit groups; 7 groups timestamp; tagged fields (type, 2 length groups, data); last 104 groups = signature.
import json,sys,hashlib,collections
CH='qpzry9x8gf2tvdw0s3jn54khce6mua7l'
def payment_hash(inv):
    inv=inv.lower(); pos=inv.rfind('1'); data=[CH.index(c) for c in inv[pos+1:]][:-6]   # drop 6 checksum groups
    body=data[7:-104]; i=0
    while i+3<=len(body):
        t=body[i]; ln=body[i+1]*32+body[i+2]; field=body[i+3:i+3+ln]; i+=3+ln
        if t==1 and ln==52:
            bits=0; 
            for g in field: bits=(bits<<5)|g
            bits>>=4   # 260 bits -> 256
            return bits.to_bytes(32,'big').hex()
    return None
d=json.load(open(sys.argv[1])); res=collections.Counter(); bysigner=collections.defaultdict(lambda:[0,0])
for r in d['rows']:
    pre=r.get('preimage'); inv=r.get('invoice')
    s=bysigner[(r.get('signer') or '')[:12]]; s[0]+=1; s[1]+=r['sat']
    if not inv: res['no invoice',r['verdict']]+=1; continue
    ph=payment_hash(inv)
    if ph is None: res['hash not found',r['verdict']]+=1; continue
    if pre and len(pre)==64:
        ok=hashlib.sha256(bytes.fromhex(pre)).hexdigest()==ph
        res['preimage opens invoice' if ok else 'PREIMAGE DOES NOT OPEN',r['verdict']]+=1
    else: res['no preimage',r['verdict']]+=1
print('rows',len(d['rows']),'generated',d['generated'])
for k,v in sorted(res.items(),key=lambda kv:-kv[1]): print(' ',v,k)
print('by signer (first 12 hex): payments, sats')
for k,v in sorted(bysigner.items(),key=lambda kv:-kv[1][0]): print('  ',k,v[0],v[1])
