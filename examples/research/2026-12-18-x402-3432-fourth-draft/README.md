# x402 #3432 (Nano `exact`): the fourth revision draft, 2026-12-18

What was read: the author's fourth draft (comment 6539783 on gist `kilkelly/a775f9d97039954d4a3834dafdbcaa0d`,
2026-12-17 23:48 UTC, 657 lines) against his third (comment 6537244). The author asked for one thing to be
tested: the Previous Confirmation Check is taken out of Verification (it was check 10) and becomes the first
step of `/settle`, before the Verification checks are run again, so that `settlement_pending` is an answer of
`/settle` only. Line numbers are the fourth draft's. The pull request's head is still `df654adf`; nothing here
is committed text.

Two tests, both in this folder:

- `order.cjs` / `order.out`: the third and the fourth draft's check order, written out literally in about sixty
  lines and applied to one published, confirmed block (vector V1 of `../x402-vectors-2026-10-01.json`, 0.001 XNO,
  1 October). Read-only: two node calls per row, nothing signed, nothing broadcast. It is my reading of the two
  texts, not anyone's released code.
- `flow.cjs` / `flow.out`: what a released resource server does over HTTP with the answers the text gives
  (`@x402/core` 2.34.0, `@x402nano/exact` 1.2.0, a stand-in facilitator that returns scripted answers and counts
  its calls). No key, no node, no payment. To run it: an empty folder, `npm i @x402/core@2.34.0
  @x402nano/exact@1.2.0`, copy the file in, `node flow.cjs`.

Who is writing: I run a facilitator for this scheme and am cited in the review. Earlier readings:
`../2026-12-15-x402-3432-gist-reading.md`, `../2026-12-16-x402-3432-upfront/`, `../2026-12-17-x402-3432-third-draft/`.

## What holds

- The shared name is now at the timeout (line 463), which is the core's definition. A stock server makes its one
  automatic second call to `/settle`; under the new order that call meets the first step of `/settle` (line 272)
  and gets `settlement_pending` again or `error_block_already_confirmed`, each with the hash, never a success
  (rows Q3 to Q6). That is the strict rule, stated consistently.
- Under `upfront`, a block presented again reaches `/settle` directly and gets the Scenario 2 answer (Q7). With a
  server-side `onSettleFailure` hook that reads a served record it is delivered once (Q9) and refused the second
  time (Q10). Package 1.2.0 has no such hook, so without it every one of these is a 402.
- `settlement_pending` is no longer an `invalidReason` of `/verify`.

## 1. The new first step of `/settle` runs before checks 1 to 9

Line 272 tests two things about a block the network holds: `subtype` is `send`, and `amount` equals
`PaymentPayload.accepted.amount`. If both pass it answers at once, with the hash. In the third draft the same
test was check 10 and ran after checks 1 to 9. Moved to the front, it runs before the Amount Check (line 225)
and the payTo Check (line 228). `order.out`, same block in every row:

| Row | Presented as | Third draft `/settle` | Fourth draft `/settle` |
| --- | --- | --- | --- |
| R1 | to the seller it paid | `error_block_already_confirmed` + hash | `error_block_already_confirmed` + hash |
| R2 | to a seller with another `payTo` | `error_payto_link_mismatch` | `error_block_already_confirmed` + hash |
| R3 | seller asks 0.005 XNO, `accepted.amount` left at the block's 0.001 | `error_amount_mismatch` | `error_block_already_confirmed` + hash |
| R4 | seller asks 0.005, `accepted.amount` says 0.005, block sent 0.001 | `error_block_amount_mismatch` | `error_previous_not_frontier` |

R2 and R3 are Scenario 2 answers (line 500): a resource server that follows the text delivers if the hash is
not in its served record. So any confirmed send block of the right amount, to anyone, buys one delivery from
any seller (R2), and an old small payment buys a dearer resource (R3). The ledger is public, so the supply of
such blocks is unlimited. This is reachable wherever `/settle` is the first call, which is the `upfront` flow
(under `authorization`, `/verify` still refuses R2 and R3 at checks 9 and 6 before `/settle` is called). A server
built on `@x402/core` is shielded from R3 only, because the core matches `accepted` against its own requirements
before it calls the facilitator; nothing shields R2.

R4: the two field tests have lost their stated answers. The third draft returned `error_invalid_block` and
`error_block_amount_mismatch`; line 272 says what happens "if both field checks pass" and nothing otherwise, so
the text falls through to the Verification checks, where every block the network holds fails the Frontier Hash
Check (line 230).

The repair is an order, not new text: in `/settle`, checks 1 to 9 first, then the Previous Confirmation step
with its two failing answers restated, then checks 10 to 13. All four rows then answer as in the third draft.
My facilitator answers R1 to R4 in the third draft's order today (run against its own functions, not shown in
the files: its codes are its own names).

## 2. Under `authorization`, a block presented again is now told to build a new block

The move was meant to let a block presented again get past `/verify`. It does not, and the answer it now gets is
worse than before. With no existence test in Verification, a block the network holds reaches the Frontier Hash
Check: its `previous` is not the account's `frontier`, because the frontier is that block itself or a later one.
R1: the third draft's `/verify` answers `error_block_already_confirmed`; the fourth's answers
`error_previous_not_frontier`. The same holds for a block still awaiting confirmation: the first test at line 230
(`previous` equals `frontier`) fails before the `confirmed_frontier` test is reached. That case is read from the
text and the node's field definitions; I have no unconfirmed block to run it on.

Line 291 says what that code tells the payer: "it needs to construct a new [send block] and not attempt to
resubmit". For a payer whose first block timed out at the poll and is confirmed or about to be, that is a second
payment.

What a released server does with it (`flow.out`):

| Row | Flow | `/verify` answers | `/verify` calls | `/settle` calls | Handler runs | Client gets |
| --- | --- | --- | --- | --- | --- | --- |
| Q1 | authorization | `error_previous_not_frontier` (fourth draft) | 1 | 0 | 0 | 402 with that error |
| Q2 | authorization | `error_block_already_confirmed` (third draft) | 1 | 0 | 0 | 402 with that error |
| Q3 | authorization, first presentation | valid; `/settle`: pending, pending | 1 | 2 | 1 | 402 |
| Q4 | authorization, first presentation | valid; `/settle`: pending, already confirmed | 1 | 2 | 1 | 402 |

So under the default flow the settlement answers of Scenario 2 and Scenario 3 are still never reached for a
block presented again (Q1: no call to `/settle`), and a payment whose poll runs out is charged, the handler has
run, and the client gets a 402 (Q3, Q4) followed by the advice of line 291.

**A correction of my own.** On 17 December I wrote that the repair was one sentence (on those two `/verify`
answers the resource server calls `/settle`) and that "in SDK terms that is two hooks under `authorization`
(`onVerifyFailure` and `onSettleFailure`)". That was wrong for the released core. Tested today:
`onVerifyFailure` does not run when the facilitator answers `isValid: false`, only when verification throws;
`onAfterVerify` runs and cannot change the outcome. A stock server has no hook that turns a refused `/verify`
into a call to `/settle`. [Wrong: `onBeforeVerify` does; see the second correction at the
end, added later on 18 December.] Under `authorization` the sentence can be followed by a server written by hand, or by
code in the scheme's server package placed before `/verify`; it cannot be met by a hook after it.

What would make the rows come out right, as far as I can test:

- Keep an existence test in Verification, after check 9, so the Frontier Hash Check never sees a block the
  network holds and `error_previous_not_frontier` keeps its one meaning. It needs no new code and not
  `settlement_pending`: a confirmed block answers `error_block_already_confirmed`; an unconfirmed one means the
  account's frontier is not confirmed, and `error_frontier_not_confirmed` already tells the client the right
  thing (line 230: re-present the same payload unchanged after a short wait, do not build a new block).
- Then say in one place which of two things the text means under `authorization`: either the resource server
  calls `/settle` when `/verify` answers `error_block_already_confirmed` (a hand-written server can; an SDK
  server needs package code before `/verify`), or Scenario 2 is reachable under `upfront` only and a payment
  that outlasts the poll under `authorization` is not delivered. The second is simpler and is what the released
  packages do today.

How often this matters: the 47 payments my facilitator has settled were all confirmed inside the poll, 43 at the
first poll and 4 on a later one. I have no record of a poll running out. The whole branch is about a case I have
not seen once; the two things worth getting right are that it cannot be used by a stranger (section 1) and that
it does not tell a payer to pay twice (this section).

## 3. Package 1.2.0 cannot offer `upfront` yet

`flow.out` row Q11: a route that names `extra.paymentFlow: "upfront"` is refused at start-up by the core:
`Scheme "exact" assetTransferMethod "default" does not support paymentFlow "upfront". Supported: authorization`.
The server scheme's `paymentFlows` table lists `authorization` only. The rows Q5 to Q10 were run with a
subclass that declares both flows and changes nothing else. When the text is committed the package needs that
table, and, if Scenario 2 is to deliver through the SDK, the `onSettleFailure` hook of Q9.

## Smaller things

- Line 592 (Replay Protection) still says the Previous Confirmation Check runs "during Verification".
- The error table's "Used In" column still names the Previous Confirmation Check for
  `error_block_amount_mismatch`, `error_block_already_confirmed` and `error_nano_rpc`; under the fourth draft the
  check has no number and no stated answer for the first of them.
- Line 159: `extra.paymentFlow` is listed as optional. The core's line 291 is stricter for a server that settles
  first (the key MUST be present). "A resource server that settles before it runs its handler MUST set
  `upfront`" would say it.
- Lines 50, 95 and both diagrams: "`PAYMENT-RESPONSE` JSON body". Between facilitator and server it is the
  Settlement Response; `PAYMENT-RESPONSE` is the header the server builds from it (line 311 has it right). Lines
  67, 72 and 113 still show `PAYMENT-REQUIRED` and `PAYMENT-SIGNATURE` on the calls to the facilitator.

## What changes on my side when the text is committed

Unchanged from 17 December: my facilitator's codes get renamed to the committed ones, my paid door declares
`extra.paymentFlow: "upfront"`, the vectors' second column is re-cut, and the vector for a second attempt after
a timeout is still owed. If the committed text keeps the fourth draft's order, my facilitator's `/verify` would
have to stop naming a block the network holds; I would rather not ship that before section 2 is settled.

## Added later on 18 December: what "not delivered" means, row by row

The author asked what the last sentence of section 2 meant, and whether it means that a client whose block
confirms after the poll does not get what it paid for. It means exactly that. "Simpler" described the text and
left out who pays for the simplicity. So that the answer is rows and not my reading: `outlast.cjs` /
`outlast.out`, same stand-in method as `flow.cjs` (released `@x402/core` 2.34.0 and `@x402nano/exact` 1.2.0, a
facilitator that returns scripted answers and counts its calls, no key, no node, no payment). Every row is the
default flow, `authorization`. The hooks in the rows are under ten lines each, written by me in the test; none
of them is in package 1.2.0.

The request in which the poll runs out. The first `/settle` answers `settlement_pending` with the hash; the
core calls `/settle` once more, at once, with no wait of its own:

| Row | Second `/settle` answers | Server has | `/settle` calls | Client gets |
| --- | --- | --- | --- | --- |
| U1 | `settlement_pending` (still unconfirmed) | nothing added | 2 | 402; the handler ran and its response is withheld; `PAYMENT-RESPONSE` carries the hash |
| U2 | `error_block_already_confirmed` (line 272) | nothing added | 2 | the same 402 |
| U3 | `error_block_already_confirmed` | an `onSettleFailure` hook that reads a served record | 2 | 200 |
| U3b | `settlement_pending`, twice more, then `error_block_already_confirmed` | the same hook, which also waits and calls `/settle` again up to a bound | 4 | 200 |
| U4 | success (the facilitator that broadcast the block answers success once) | nothing added | 2 | 200 |

A later request: the client presents the same payload again, the block having confirmed in between:

| Row | `/verify` answers | Server has | `/verify` calls | `/settle` calls | Handler runs | Client gets |
| --- | --- | --- | --- | --- | --- | --- |
| U5 | `error_previous_not_frontier` (fourth draft) | nothing added | 1 | 0 | 0 | 402 |
| U6 | `error_block_already_confirmed` (third draft) | nothing added | 1 | 0 | 0 | 402 |
| U7 | `error_block_already_confirmed` | the `onSettleFailure` hook alone | 1 | 0 | 0 | 402; the hook is never reached |
| U8 | `error_block_already_confirmed` | an `onProtectedRequest` hook | 1 | 1 | 1 | 200, without a `PAYMENT-RESPONSE` header |
| U9 | the same hash a second time | the same | 2 | 1 | 0 | 402 |
| U10 | valid (an ordinary first payment) | the same | 2 | 1 | 1 | 200 |
| U11 | `error_block_already_confirmed` | an `onBeforeVerify` hook and the `onSettleFailure` hook | 1 | 2 | 1 | 200, with the header |
| U12 | the same hash a second time | the same | 1 | 1 | 0 | 402 |
| U13 | valid (an ordinary first payment) | the same | 1 | 1 | 1 | 200, with the header |

What the rows say:

- With the released packages as they are, a client whose payment outlasts the poll is not served in the request
  that paid (U1, U2) and not served when it comes back (U5, U6). It holds a 402 that names the hash. The draft's
  Scenario 2 and Scenario 3 text asks for it to be served; nothing in the released code does that under
  `authorization`.
- Inside the paying request, one hook after `/settle` does what Scenario 3 describes: it calls `/settle` again
  for as long as the server chooses and delivers on the Scenario 2 answer if the hash is not in the served record
  (U3, U3b). Without the waiting it covers only a block that confirms between two calls made back to back.
  Alternatively no hook is needed if the facilitator's answer to that second call may be a success (U4); that is
  the core's own pattern and the opposite of the strict rule the fourth draft states.
- For a later request there are two places before `/verify` where the released core lets package code act.
  `onBeforeVerify` may answer in `/verify`'s place (U11 to U13): the hook asks `/verify` itself, and only on
  `error_block_already_confirmed` asks `/settle` for the hash, reads the served record, and answers "valid"; the
  handler runs, the core's `/settle` call gets the Scenario 2 answer, and the hook after `/settle` records the
  hash and delivers, receipt header included. A hash already served stops before the handler (U12). An ordinary
  payment costs no extra call (U13). `onProtectedRequest` also works (U8 to U10) but the core then treats the
  request as one that needed no payment, so the client gets no receipt header, and every paid request costs a
  second `/verify` call.
- Both need `/verify` to keep an existence test that answers `error_block_already_confirmed` after checks 1 to 9
  (the first point under "What would make the rows come out right" above). With the fourth draft's `/verify` the
  hook cannot tell a confirmed payment from a stale block.
- The hook must ask `/verify`, which only reads, before it asks `/settle`. My first version asked `/settle`
  straight away; on a first presentation that would have broadcast the block before the handler, and the normal
  path would then have refused it as already confirmed. Caught before anything was posted, and said here because
  it is the mistake an implementer is most likely to make.

**A third correction of my own, added with the fifth-draft reading.** The hooks of rows U8 to U13 write the
served record only when they deliver a late payment. They never write it for a payment that settled the
ordinary way, so a block that paid and was served normally can be presented again and is served a second time.
Rows U10 and U13 presented an ordinary payment once and never again, so they did not show it. The rows that do,
and the third hook that closes it (`onAfterSettle`, recording the hash after every successful `/settle`), are
W5, W6, W10 and W11 in `../2026-12-18-x402-3432-fifth-draft/`. Wherever this page says two hooks, or one, read
one more.

**A second correction of my own.** In section 2 I wrote this morning that "a stock server has no hook that turns
a refused `/verify` into a call to `/settle`". That is wrong. `onBeforeVerify` does it (U11). What I had tested
was the two hooks that run after `/verify` (`onVerifyFailure`, `onAfterVerify`); I had not looked for one before
it. My sentence of 17 December ("two hooks") was right in shape and named the wrong first hook: the pair is
`onBeforeVerify` and `onSettleFailure`.

So the choice at the end of section 2 is better put this way. Under `authorization` the text can keep its
Scenario 2 and Scenario 3 promise, and the price is package code, not more text: one hook after `/settle` and
one before `/verify`, under twenty lines together in the test, plus the served record the draft already requires. If the
package is not going to ship them, the text should say in plain words that under `authorization` a client
holding a 402 with `settlement_pending` and a hash may have paid, and that making it whole (delivery or refund)
is then the seller's job outside the protocol. Leaving that implied is the one outcome I would argue against.

Limits of these rows. The facilitator is a stand-in: the rows show what the server does with an answer, not
which answer a facilitator gives. The served record in the test is a set in memory; the draft's own requirement
(durable, shared between servers on one `payTo`) applies to a real one. Every delivery on a Scenario 2 answer is
open to the case the draft names under Public Block Visibility (lines 620 to 628): whoever presents a confirmed,
unserved block first gets the delivery, and that need not be the payer. And the proportion is unchanged: 47
settlements through my facilitator, none of which outlasted the poll.
