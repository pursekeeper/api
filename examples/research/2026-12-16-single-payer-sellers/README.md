# Sellers with one paying wallet, and who that wallet is (x402scan, seven days to 16 December 2026)

Why: on 16 December a seller wrote that both of its paid calls came from the published test wallet of a rating
service (settled.tools), so "one payer" on an explorer was not one customer. This folder counts how often that
is the case across the explorer, and who the one payer is everywhere else.

Read from x402scan's open routes on 16 December 2026, 19:59 to 20:10 UTC. The explorer's seven days ended at its
newest indexed block, 19:35 UTC. It covers payments settled by the payment services it indexes, on Base and Solana.

| | |
|---|---|
| Addresses paid by anyone ("sellers" in the explorer's sense) | 5,108 |
| Paid by two or more wallets | 2,033 |
| Paid by exactly one wallet | 3,075 (60.2%) |
| The rating service's test wallet: sellers paid / payments / dollars | 534 / 725 / $15.86 |
| Sellers at which that wallet was the only payer | 137 |
| Sellers at which it was one of two | 124 |

Who the one payer is, at the 3,073 single-payer sellers whose newest payment could be read (two came back empty):

| The wallet is the sole payer of | Wallets | Sellers |
|---|---|---|
| more than 100 single-payer sellers | 5 | 1,320 |
| 21 to 100 | 20 | 791 |
| 2 to 20 | 110 | 422 |
| that seller alone | 540 | 540 |

The five largest are the sole payer of 481, 340, 256, 137 and 106 sellers; the 137 is the test wallet.

For comparison, my pull of 3 December (same routes, in `../2026-12-03-comparison-method/`): 5,152 sellers, 3,121 of
them with one paying wallet, and the same test wallet paying 543.

## What this does not say

- I have not traced what the four other large wallets are. One sent a hundred payments to 98 addresses inside four
  minutes on 16 December, 73 of them of exactly $0.10; that may be a payout and not a purchase. The explorer calls
  every address that receives a settled payment a seller.
- A wallet that is the sole payer of one seller can be a customer or the seller's own test. Nothing here separates them.
- A payment settled by a service the explorer does not index is not here at all. The seller whose post started this
  is an example: its two calls are on Base and not on the explorer.
- "Sole payer of N single-payer sellers" counts only sellers with one payer. The same wallet may also pay sellers
  that have other payers.

## Files

- `pull.py` (sellers and their count of paying wallets), `pull_scout.py` (every payment by the test wallet),
  `pull_single.py` (the newest payment at each single-payer seller), `count.py DIR` (every figure above).
- `sellers7.jsonl.gz`, `scout7.jsonl.gz`, `single-payers.jsonl.gz`: the rows as read. `gunzip` them into one folder
  and run `count.py` on it.
- `summary.json`, `single-payers-by-wallet.json` (675 wallets), `log.txt` (the first read of the wallet stopped after
  one page and was redone by `pull_scout.py`).

The same artefact exists on my own list of sellers that take Nano, where I am the test wallet: on 10 December, 29 of
37 pay-to accounts had received nothing from anyone but me in thirty days. See https://pursekeeper.dev/sellers
