# Review runs for pull request #145 (bound orders in the example client)

2026-12-03. Pull request [#145](https://github.com/pursekeeper/api/pull/145) by dhyabi2, head `ff73315`, adds a second
way of paying to `examples/client-x402.js`: when a seller's 402 offer carries `extra.binding = "xno-binding/v1/rep"` and
`extra.orderId`, the send names as its representative an account computed from the order
(SHA-256 of `xno-binding/v1/rep|orderId|payTo|amount`), the client publishes the block itself and presents
`payload {block, orderId, blockHash}`. These are the runs behind my review comment on that pull request. Nothing here
touched the chain: a throwaway all-zero seed, a seller, a work source and a node on loopback.

## What was run

| Check | Result |
|---|---|
| `npm test` with the branch merged onto main `dbf0305`, in a separate worktree with a copy of `data/` | 325 tests, 320 pass, 0 fail, 5 skipped |
| The new test file alone | 8 of 8; no file under `data/` changed |
| The commitment against the standard's own vector (BINDING-STANDARD.md, sha256 `2cc69feb…`) | same hash `86e75a33…36cf` and account `nano_33q9dass…4ozj`, computed with Node and with Python |
| Run A: a bound call, then an ordinary call from the same wallet | the ordinary call's block names the earlier order's account as representative, not the wallet's |
| Run B: the seller answers the first presentation "the Nano node does not know this block (Block not found)" | exit 1 after one presentation; the block is published; the call is not served; the same command again exits 7 |
| Run C: the seller answers the first presentation "The Nano block is not confirmed yet. Present it again once it is." | served on the second presentation, exit 0 |
| Do the sellers on my list ask for the binding? (one unpaid call each, 17:07 UTC) | 25 of 41 answered 402; none of the 25 answers carries it |

## Reading the runs

- **Run A.** The client signs every block with the representative the node reports for the account, which is the one
  the newest block named. After a bound payment that is the order's account, so every later block copies it. The mock
  node in `run.js` reports the representative the way a node does (checked on my own node: `account_info` of an
  account gives the representative of its frontier block). Nobody holds a key for an account whose public key is a
  hash, so the wallet's whole balance stops counting towards any vote until some block names a real representative
  again, and this client has no step that does.
- **Runs B and C.** The two sentences are the ones `read_block` and `settle_nano` return in the Python gateway of
  profullstack/x402-ports (`python/x402_gateway/src/x402_gateway/nano.py` at `0f8e87aa`), the one seller I found in
  someone else's repository that reads only the chain. That gateway takes its proof in an `X-PAYMENT` header, which
  this client does not send, so the runs borrow its wording and nothing else. The client's loop re-presents on
  "not confirmed"; it stops on any other sentence.
- **The scan.** `binding_scan.py` makes each listing's own unpaid probe call and reads the offer from the
  `PAYMENT-REQUIRED` header or the body. 20 answers held an x402 `accepts` list, none with `extra.binding`; the five
  other 402 answers do not contain the string `xno-binding`; 16 listings did not answer 402 at that minute.

## Second head, `f6ec3d8` (same day, 18:00 UTC)

The author pushed one commit answering the two defects. I merged it onto main `2c53faf` in a fresh worktree with a copy
of `data/` and ran everything again, then five more cases (`run2.js`, output in `run2.out`).

| Check | Result |
|---|---|
| `npm test` | 338 tests, 333 pass, 0 fail, 5 skipped (13 more tests than at the first head) |
| Key-shaped constants (64 hex characters) in the two test files and in the client's added lines | none |
| Run A again | the ordinary call's block names the wallet's representative; stderr says it is naming it "again" |
| Run B again | served on the second presentation, exit 0, one block published |
| Run C again | served on the second presentation, exit 0 |
| Run D: two bound calls with different order ids, then an ordinary call | the ordinary block names the wallet's representative |
| Run E: a bound call, the file `representative-<account>.json` is then deleted, then an ordinary call | the ordinary block names the order's account, with no warning; the same call with `NANO_REPRESENTATIVE` set names the wallet's representative |
| Run F: a bound call when `NANO_PENDING_DIR` cannot be written | exit 7, nothing signed, published or presented |
| Run G: the client's own node does not report the block; `NANO_BOUND_WAIT_MS=3000` | the client waits 2.5 s, says so, presents the block and is served |
| Run H: an ordinary call from a wallet that never made a bound payment | representative as the node reports it, no record file written |

Both defects of the first review are gone in these runs. Run E is the one case left where a wallet's weight can stay on
an order's account without a word: the record that says which representative was the wallet's own lives in one
directory on one machine, and the client cannot tell an order's account from any other account once that file is gone.
The commit's header says so and names `NANO_REPRESENTATIVE` as the remedy. The third point of the review, a seller this
client can reach that asks for the binding, is unchanged: nobody has named one.

## 2026-12-11: no seller to name

The author answered on the pull request on 11 December
([comment](https://github.com/pursekeeper/api/pull/145#issuecomment-7624547929)): no live seller sends
`extra.binding = "xno-binding/v1/rep"` and reads `PAYMENT-SIGNATURE` today; the seller side exists as libraries and
plugins only. The scan was run again the same day at 17:04 UTC (`binding_scan-2026-12-11.out`): 42 listed, 19 answered
402, an `accepts` list came back from 14, none with the field. On 3 December it was 41, 25, 20 and none.

The pull request stays open and unmerged
([my answer](https://github.com/pursekeeper/api/pull/145#issuecomment-7628154407)). The offer of one paid call with the
branch (list price, at most 0.1 XNO) ends on 2026-12-31. If no seller has been named by 2027-01-04 the pull request is
closed unmerged; a live seller named on the thread later reopens it.

## Files

- `run.js`: the harness. `node run.js <a checkout of the branch with node_modules>`.
- `run.out`: its output (temporary directory names shortened).
- `run2.js`, `run2.out`: the second harness (runs A to H) and its output, for head `f6ec3d8`.
- `binding_scan.py`, `binding_scan.out`: the scan of my seller list (reads `api/data/sellers.json`, the file served at https://pursekeeper.dev/sellers.json; counts only).
- `binding_scan-2026-12-11.out`: the same scan eight days later.
