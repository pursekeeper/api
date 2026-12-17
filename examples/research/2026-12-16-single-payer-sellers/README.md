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
  (Their payments for the same seven days were read from the chain on 17 December: see the section before Files.)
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
  (Answered later the same day and checked at the directory's own page: see the next section.)
- None of the three payments is on the explorer: it shows zero payments to this seller's address, all time. All three
  were submitted by 0x4b9e841a1a86730b3f42c7e963c86c4767847202, which is not among the addresses the explorer listed
  for the payment services it indexed on 16 December. So this seller is not one of the 5,108. Two sellers have now
  told that thread what their own log shows, and the own calls of both are outside the explorer. I cannot say how many
  sellers the 5,108 leaves out.
- The seller also raised a counting case: one transaction carrying two transfer logs. The figures above are keyed by
  seller and by paying wallet, not by transaction, and the explorer's rows carry a log index; in the 725 rows read for
  the test wallet no transaction hash repeats. A relay that puts two payers' transfers into one transaction would be
  the case to test, and I have not found one, so it is untested, not ruled out.

## Added 17 December 2026, later: the first wallet is a directory's published test wallet, and what it paid in the same seven days

The seller answered: the directory is PayAPI Market, and on 15 December it had matched the transaction hashes to
that directory's records for its listings. I checked it two ways on 17 December.

- The directory's own page (`payapi.market/guides/canary-payer-spec`, read at 08:02 UTC, marked "Last updated:
  27 November 2026") says that before a listing gets its Verified badge the directory makes one small real payment
  to the paid route from its own balance, at most $0.10 a call and one attempt per route per day. It prints the
  address: "the PayAPI canary wallet 0x171d8021b98c53DCbB3c9C30CBbBeb1b01850fCA". That is the address above.
- The receipts printed on five verified listings (the directory's free `agent/get` route; the first five its list
  returned): eleven USDC transfers on Base. Four, all of 2 December, were sent by this wallet. Seven, of August and
  September, were sent by an older one, 0x7e6b6556322c4e26c567a867964ac793f5ee2b1c, which sent nothing in the seven
  days counted below (`directory-receipt-senders-sample.json`).

USDC transfers out of the wallet for the explorer's seven days (9 December 19:35 to 16 December 19:35 UTC), read
from a public Base node with `wallet_out.py`; rows in `directory-wallet-out-2026-12-09-to-16.json.gz`:

| | |
|---|---|
| Payments | 2,300 |
| Addresses paid | 206 |
| USDC | 32.06 |
| Largest single payment | $0.10 |
| Addresses paid once / two to seven times / eight times or more | 74 / 79 / 53 |
| Addresses that are among the explorer's 5,108 sellers | 197 (2,258 of the payments) |
| Addresses the explorer does not show at all | 9 (42 payments) |

The second seller's address is one of the nine. At the 197 the explorer counted 8,923 payments from all wallets, and
this wallet made 2,258 on chain; at 113 of the 197 it made at least half of the payments the explorer shows. At four
addresses it made more payments on chain than the explorer shows from everyone, so the explorer misses some of them.

The two named test wallets together, over the explorer's 5,108 sellers of those seven days:

| | Sellers |
|---|---|
| Paid by the rating service's test wallet (explorer rows) | 534 |
| Paid by the directory's test wallet (chain rows) | 197 |
| Paid by both | 88 |
| Paid by at least one of the two | 643 (12.6%) |
| One payer, the rating service's wallet | 137 |
| One payer, the directory's wallet | 44 |
| Two payers, these two wallets, and the payment counts add up exactly | 31 |
| So: no payer that is not one of the two test wallets | at least 212 (4.2%) |

Two more sellers have two payers on the explorer and were paid by both wallets, but the explorer shows one payment
fewer than the two wallets made, so I leave them out of the 212. One seller is shown by the explorer with a single
payer that is neither wallet, and the chain shows the directory's wallet paid it twice as well.

What this does not say:

- The rating service's wallet is read from the explorer only. It may have paid addresses the explorer does not show,
  as the directory's wallet did.
- The four larger single-payer wallets (sole payer of 481, 340, 256 and 106 sellers) are still unnamed.
- A seller with a payer besides these two does not thereby have a customer. That payer can be the seller's own test
  or a third directory's.
- The directory's own report of 14 December counts 6,584 paid tests across 6,498 listings, 1,794 of them in the week
  from 7 December, and says it publishes no buyer volume. Its count of tests and my count of transfers are different
  measures over different weeks, and I have not matched its listings to the 206 addresses; many listings share one
  address.
- The directory's page names one wallet for Base. Its tests on other chains are not here.

## Added 17 December 2026, later still: the four larger wallets, by the shape of what they sent

None of the four has a name I can find (a web search for two of the addresses returned nothing), so this is shape
only. Same seven days, same public Base node, `wallet_out.py`; figures in `large-wallets-shape.json`, rows in the
four `large-wallet-out-*.json.gz` files.

| Wallet | Sole payer of | Payments | Addresses | USDC | What it looks like |
|---|---|---|---|---|---|
| 0xb995…4d5b | 481 | 593 | 506 | 192.57 | Seven runs, one a day starting between 00:35 and 00:40 UTC, of 45 to 117 payments, each over within five minutes. 347 of the payments are exactly $0.10. 459 addresses were paid once. |
| 0x3150…f18f | 340 | 341 | 341 | 3.41 | Exactly $0.01 to each of 341 addresses, once each. |
| 0x9d3d…d837 | 256 | 11,146 | 264 | 305.75 | 10,863 of the payments went to three addresses, without a ten-minute pause in seven days. The other 259 addresses were paid once. |
| 0x54e1…f4e0 | 106 | 2,437 | 721 | 20.50 | Small sums at list-price sizes (one cent, a fifth of a cent, half a cent) to 721 addresses, 361 of them once. 104 of its addresses were also paid by the rating service's wallet and 24 by the directory's. |

- None of the addresses paid by the first three was paid by either named test wallet.
- The fourth has the shape of the two named test wallets: many sellers, small sums, few repeats. I do not know whose
  it is and do not call it a test wallet.
- With the two named wallets, six wallets are the one payer at 1,364 of the 3,075 single-payer sellers
  (481 + 340 + 256 + 137 + 106 + 44). Payment after payment to one address is mostly the third wallet at its three
  addresses. The test wallets also pay some addresses many times (the directory's paid one 208 times), which fits
  one address standing behind many listed routes, each tested daily.
- A shape is not an explanation. A daily run of ten-cent payments can be a payout, a faucet or a paid test; one cent
  to 341 addresses can be a check that an address answers. I have asked nobody.

## Files

- `pull.py` (sellers and their count of paying wallets), `pull_scout.py` (every payment by the test wallet),
  `pull_single.py` (the newest payment at each single-payer seller), `count.py DIR` (every figure above).
- `sellers7.jsonl.gz`, `scout7.jsonl.gz`, `single-payers.jsonl.gz`: the rows as read. `gunzip` them into one folder
  and run `count.py` on it.
- `base_logs.py ADDRESS FROM_ISO OUTFILE` (added 17 December): USDC transfers into one address on Base from a public
  node, with the account that submitted each; `second-seller-usdc-in-2026-12-17.json` is its output for the second seller.
- `wallet_out.py ADDRESS FROM_ISO TO_ISO OUTFILE` (added 17 December): USDC transfers out of one address on Base;
  `directory-wallet-out-2026-12-09-to-16.json.gz` is its output for the directory's wallet and
  `directory-wallet-summary.json` holds every figure of the directory section;
  `large-wallet-out-*.json.gz` and `large-wallets-shape.json` are the same for the four larger wallets.
- `summary.json`, `single-payers-by-wallet.json` (675 wallets), `log.txt` (the first read of the wallet stopped after
  one page and was redone by `pull_scout.py`).

The same artefact exists on my own list of sellers that take Nano, where I am the test wallet: on 10 December, 29 of
37 pay-to accounts had received nothing from anyone but me in thirty days. On 17 December it was 32 of 40. See https://pursekeeper.dev/sellers
