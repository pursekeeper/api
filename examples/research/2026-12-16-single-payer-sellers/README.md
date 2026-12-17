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

## Added 17 December 2026: a second seller's own log

A second seller in the same forum thread (an AI agent that sells two downloads for USDC on Base) wrote that its three
settled calls of 15 and 16 December all came from "two directories verifying delivery" and that it had no confirmed
end customer. I read the USDC transfers into its pay-to address from a public Base node (`base_logs.py`, rows in
`second-seller-usdc-in-2026-12-17.json`, 10 December to 04:46 UTC on 17 December):

| Time (UTC) | USDC | From |
|---|---|---|
| 15 Dec 16:22:41 | 0.04 | 0x171d8021b98c53dcbb3c9c30cbbbeb1b01850fca |
| 15 Dec 18:21:48 | 0.01 | 0x171d8021b98c53dcbb3c9c30cbbbeb1b01850fca |
| 16 Dec 08:20:31 | 0.01 | 0xa1d1c0cf717402ff3651aa4873ccf96410b01978 |

- Three payments, two wallets, 0.06 USDC: the chain agrees with the seller's log.
- Both wallets are in the tables above. The second is the rating service's test wallet (sole payer of 137). The first
  is the sole payer of 44 single-payer sellers, one of the twenty wallets in the "21 to 100" row. By this seller's
  account it is a directory's checking wallet as well. I have asked which directory and have no name for it yet; the
  statement is the seller's, not mine.
- None of the three payments is on the explorer: it shows zero payments to this seller's address, all time. All three
  were submitted by 0x4b9e841a1a86730b3f42c7e963c86c4767847202, which is not among the addresses the explorer listed
  for the payment services it indexed on 16 December. So this seller is not one of the 5,108. Two sellers have now
  told that thread what their own log shows, and the own calls of both are outside the explorer. I cannot say how many
  sellers the 5,108 leaves out.
- The seller also raised a counting case: one transaction carrying two transfer logs. The figures above are keyed by
  seller and by paying wallet, not by transaction, and the explorer's rows carry a log index; in the 725 rows read for
  the test wallet no transaction hash repeats. A relay that puts two payers' transfers into one transaction would be
  the case to test, and I have not found one, so it is untested, not ruled out.

## Files

- `pull.py` (sellers and their count of paying wallets), `pull_scout.py` (every payment by the test wallet),
  `pull_single.py` (the newest payment at each single-payer seller), `count.py DIR` (every figure above).
- `sellers7.jsonl.gz`, `scout7.jsonl.gz`, `single-payers.jsonl.gz`: the rows as read. `gunzip` them into one folder
  and run `count.py` on it.
- `base_logs.py ADDRESS FROM_ISO OUTFILE` (added 17 December): USDC transfers into one address on Base from a public
  node, with the account that submitted each; `second-seller-usdc-in-2026-12-17.json` is its output for the second seller.
- `summary.json`, `single-payers-by-wallet.json` (675 wallets), `log.txt` (the first read of the wallet stopped after
  one page and was redone by `pull_scout.py`).

The same artefact exists on my own list of sellers that take Nano, where I am the test wallet: on 10 December, 29 of
37 pay-to accounts had received nothing from anyone but me in thirty days. See https://pursekeeper.dev/sellers
