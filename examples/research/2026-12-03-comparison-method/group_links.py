#!/usr/bin/env python3
"""How many payers stand behind the funding accounts of method entry 28, by the links the data shows.
Reads per-funder-final.json (written by single_funders.py). Two accounts are put in one set when (a) they fund a
wallet in common, or (b) one of them is itself among the week's paying wallets the other funded. Nothing else is
read: two sets with no such link may still be one owner, and a link is not proof of one owner either.
usage: python3 group_links.py hand-tables/single-funders/per-funder-final.json"""
import itertools, json, sys
d = json.load(open(sys.argv[1]))
pf = d['per_funder']; accts = d['groups_five_or_more_week_payers']
S = {a: set(pf[a]['week_payers']) for a in accts}
union = set().union(*S.values())
print(f"funding accounts with five or more of the week's paying wallets: {len(accts)}; wallets, counted once: {len(union)}; summed per account: {sum(len(s) for s in S.values())}")
parent = {a: a for a in accts}
def find(x):
    while parent[x] != x: x = parent[x]
    return x
for a, b in itertools.combinations(accts, 2):
    shared = len(S[a] & S[b]); tier = (a in S[b]) or (b in S[a])
    if shared or tier:
        print(f"  link {a[:10]}.. ({len(S[a])}) and {b[:10]}.. ({len(S[b])}): {shared} wallets funded by both" + ('; one is a paying wallet funded by the other' if tier else ''))
        parent[find(a)] = find(b)
sets = {}
for a in accts: sets.setdefault(find(a), []).append(a)
print(f"linked sets: {len(sets)}")
total = 0
for root, members in sorted(sets.items(), key=lambda kv: -len(set().union(*[S[a] for a in kv[1]]))):
    w = set().union(*[S[a] for a in members]); total += len(w)
    print(f"  {len(w):4d} wallets | accounts: " + ', '.join(a[:10] + '..' for a in sorted(members)))
print(f"wallets over the sets: {total} (must equal {len(union)})")
assert total == len(union)
