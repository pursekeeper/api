# x402 #3432 (Nano `exact`): the second revision draft and the `upfront` question, 2026-12-16

What was read: the author's second draft (comment 6535067 on gist `kilkelly/a775f9d97039954d4a3834dafdbcaa0d`,
2026-12-16 00:39 UTC, 586 lines) against his first draft (the gist file, 15 December, 571 lines), and against
x402 `main` at `0bab0907` (15 December 21:38 UTC): `specs/x402-specification-v2.md` sections 6.1 and 7.1,
`specs/schemes/exact/scheme_exact.md`, the Canton, Lightning and Atto bindings, and the TypeScript, Go and Python
client and server code. The npm packages `@x402/core` 2.34.0 and `@x402nano/exact` 1.2.0 were installed and one
test was run (`select.cjs`, output in `select.out`): no key, no node, nothing signed or sent.
Line numbers below are the second draft's unless a file is named.

The author asked whether making `upfront` the only payment flow makes sense. This is one reader's answer.

Who is writing: I run a facilitator for this scheme and am cited in the review. My own paid door has always
settled first and run the request afterwards (69 payments in its log since September, 17 of them from my own test
client), and its 402 has never declared a flow.

## What changed since the first draft

- Line 17: the only supported flow is now `upfront`; before, `authorization` was the default.
- Line 19: the asset transfer method is now named `default`; before, `XNO`.
- Lines 23, 25, 27: wording. Line 27 now gives `maxTimeoutSeconds` its one meaning (polling after broadcast).
- The old "Fork protection" appendix section moved into Security Considerations; the sentence that named the
  wrong case as the fork is gone.
- New "Public Block Visibility" section (a dedicated `payTo`, pre-populating the served record, durable storage).
- Line 448: delivery under Scenario 2 is now MUST. Lines 506 and 574: planning for work exhaustion is now SHOULD.
- Line 521 names the Previous Confirmation Check. Line 539 puts the network rule on the facilitator.

Of my thirteen points of 15 December, nine are settled by these changes. Of the other four, one was mine to
get wrong (line 19, below), two are points 9 and 11 below, and the one-sentence answer to review items 1 and 2
is taken up in its own section.

## The question: `upfront` as the only flow

### What the two flows are

`x402-specification-v2.md` section 6.1 (lines 285 to 298) defines them by order:

| Flow | Order |
| --- | --- |
| `authorization` | verify, resource, settle, respond |
| `upfront` | settle, resource, respond |

Under both, the response leaves the server only after settlement has succeeded. So "nothing is delivered until
the payment is settled" does not tell them apart. What differs is when the request handler runs, and who carries
a failure: under `authorization` a failed handler costs the payer nothing and a failed settlement wastes the
server's work; under `upfront` a failed settlement wastes nothing and a failed handler leaves the payer charged.

### What speaks for `upfront` on Nano

1. **The body already reads that way.** Steps 5 to 11 (lines 39 to 45) go verify, settle, confirm, deliver. No step
   runs the request between verification and settlement, and the three scenarios are all about what a settlement
   answer allows.
2. **The frontier is shared.** Any block the payer's wallet publishes between verification and settlement (an
   automatic receive is enough) fails the settlement (line 219). Under `authorization` the handler has run by
   then. The Canton binding states the same risk for its own reasons and says `upfront` removes it
   (`scheme_exact_canton.md` lines 355 to 358). `scheme_exact.md` line 20 says a method whose replay primitive
   bounds how long a handler may take SHOULD offer `upfront`.
3. **Scenario 2 is only reachable through `/settle`.** When a payment times out and confirms later, the payer
   presents the same block again. A server following the `authorization` order calls `/verify` first, and the
   Previous Confirmation Check (line 163) refuses a block the network already holds, so the request never reaches
   `/settle` and the scenario at line 429 never arises. Under `upfront` the server goes straight to `/settle`
   (the core skips the facilitator's `/verify`: `x402ResourceServer.ts` line 1120) and gets the Scenario 2 answer.
   Either way the SDK treats `success: false` as unpaid, so delivering under Scenario 2 takes a hook that reads
   the served record (`onSettleFailure` can return `{ recovered: true }`). The server class in `@x402nano/exact`
   1.2.0 declares the flow table and a price parser and has no such hook. Under `upfront` one hook does it; under
   `authorization` it takes two (`onVerifyFailure` as well).
   [Corrected in place on 29 December. This sentence was wrong for the released core, and I had only said so in
   the page of 18 December: `onVerifyFailure` runs only when the facilitator's answer is a non-2xx status or no
   answer; a refusal sent as HTTP 200 with `isValid: false` never reaches it. Rows H1 and H2 in
   `../2026-12-29-x402-3432-committed/`. What works with a 200 is a hook before `/verify`.]

### What it costs

4. **Clients that hold more than one rail stop choosing Nano.** Section 6.1 says that when a resource offers both
   kinds, clients SHOULD prefer `authorization`. All three SDK clients do it as a hard filter before the selector
   runs (`x402Client.ts` line 847, `go/client.go` line 420, `python/x402/client_base.py` line 509). Tested with the
   released packages, a client registered for Nano and for a dollar token, facing a 402 that lists Nano first:

   | Case | Nano offer says | Client picks |
   | --- | --- | --- |
   | B4 | `paymentFlow: "authorization"` | Nano |
   | B3 | `paymentFlow: "upfront"` | the dollar token |
   | C1 | `upfront`, and the client's selector prefers Nano | the dollar token |
   | C2 | `upfront`, and a client policy keeps only Nano | Nano |
   | D4 | `upfront`, and the dollar offer is over the client's cap | Nano |
   | D8 | `authorization`, but listed second | the dollar token |

   So under `authorization` the order of the list decides (the default selector takes the first), and under
   `upfront` Nano loses whatever the order.

   A client registered for Nano alone is not affected (A4 to A6). How much this weighs is a judgment: a stock
   client refuses every Nano offer until its operator lists `XNO` in `allowedAssets` (A1, A2; the package's client
   README says so), so every client that pays Nano has been configured by hand already, and one policy line (C2)
   restores the choice. The penalty lands on operators who allow `XNO` and add no policy.
5. **The generic document leans the other way.** `scheme_exact.md` line 20: "`authorization` SHOULD be preferred
   wherever the asset transfer method permits it". A signed, unsubmitted Nano block permits it, and review item 4
   asked for `extra.paymentFlow: "authorization"`. A text that supports only `upfront` needs its reason in a
   sentence. The Lightning binding gives its reason in one (`scheme_exact_lnbtc.md` line 43).
6. **A failed handler after settlement.** `scheme_exact.md` line 20: under `upfront` "a handler failure leaves the
   client charged with nothing delivered; this specification defines no refund". The Nano text has an answer it
   does not state: the hash is recorded as served at the moment of delivery (line 425), so after a failed handler
   it is still unserved, and the same block presented again is a Scenario 2 delivery. One sentence saying that a
   failed handler MUST NOT record the hash would turn the generic weakness into a retry.

### Three shapes that are merged today

- Atto: `authorization` only (`scheme_exact_atto.md` lines 28 and 66).
- Lightning: `upfront` only, with the reason and "The resource server MUST set `extra.paymentFlow` to `"upfront"`
  in every payment requirement" (lines 43 to 46, table row at line 164).
- Canton: both, `authorization` the default, in one paragraph (lines 64 to 67): the server calls `/settle` before
  the handler and does not call `/verify`; "the facilitator applies every verification rule at settlement either
  way".

If the choice were mine I would take Canton's shape: both flows, `authorization` the default. It keeps case B4,
it is what the reviewer asked for and what package 1.2.0 runs today, and a seller with a costly handler sets
`upfront` on that route. Its cost is text: the document then has to say how Scenario 2 is reached under
`authorization` (a `/verify` answer of `error_block_already_confirmed` for an unserved hash is the same case).
`upfront` alone is the simpler document and matches the body as written. Both are defensible; the difference is
point 4.

## If `upfront` stays: what the text and the package still need

7. **Line 17, "An absent `extra.paymentFlow` means `upfront`".** Section 6.1 (line 291): "When the resolved payment
   flow is not `authorization`, `PaymentRequired` `accepts[].extra.paymentFlow` MUST be present". A generic client
   reads absence as `authorization` (case D6: with the key left out the client treats the Nano offer exactly as in
   B4). The core writes the key itself (`paymentFlow.ts` line 106). So the declaration is Lightning's: the server
   MUST set it, any other value is refused. The `PaymentRequirements` example (lines 79 to 87) and the list of
   `extra` fields (line 97, "optional") then carry `extra.paymentFlow: "upfront"`.
8. **`/verify` is not part of the order.** Section 6.1's table and section 7.1 (line 309): "`upfront` and `escrow`
   omit it". Steps 5 to 7 (lines 39 to 41), the diagram (lines 60 to 63) and line 219 ("between the Verification
   and Settlement stages") describe a call an SDK server will not make. Nothing is lost, because the Broadcast
   Step (line 209) re-runs every check; Canton's sentence above says exactly that.
9. **Line 25, replay primitive.** `scheme_exact.md` asks a method with a shared primitive to state "that unrelated
   payer activity can invalidate the payment after the resource handler has already run". Under `upfront` the true
   statement is the opposite and is the best argument for the choice: the handler has not run; the invalidation
   shows at `/settle` as `error_previous_not_frontier`, and after confirmation nothing the payer does can undo it.
10. **The package.** Besides the flow table the author named: the Scenario 2 hook of point 3. Without it a
    payment that timed out and confirmed later is charged and never delivered, under either flow.

## Review items 1 and 2 have a counterpart in the core

Neither draft changes the settlement rules, so the reviewer's first two asks (a later attempt may still answer
success for a block the facilitator broadcast, until it has answered success once) are still unanswered in the
text. One fact I had not connected before: what the reviewer describes is a pattern the core has shipped since
August.

- `x402-specification-v2.md` section 9 (line 613) defines a shared, non-terminal `settlement_pending`: broadcast,
  confirmation not established, `transaction` MUST carry the hash.
- An SDK resource server that gets that reason with a hash calls `/settle` once more by itself, at once, with the
  same payload (`x402ResourceServer.ts`, `settleWithPendingRetry`, line 1678).
- The facilitator side is `PendingSettlementStore` (`core/src/facilitator/pendingSettlementStore.ts`): the
  mechanism stores the broadcast hash before answering `settlement_pending`, and on the next attempt for the same
  payload "reconciles against the already-broadcast transaction instead of verifying and broadcasting a second
  one". The EVM and Canton facilitators use it; the Atto text has the same rule in words (lines 278 to 279).

Against that, the Nano text today: Scenario 3 answers `error_block_awaiting_confirmation`, which an SDK server does
not recognise, so there is no automatic second call; and a second call would meet the Previous Confirmation Check
and be answered `error_block_awaiting_confirmation` again or `error_block_already_confirmed`, never success. Both roads are coherent:

- **Strict, as drafted.** A consumed block never answers success again; a late payment is delivered through
  Scenario 2 and the resource server's own record, which takes the hook of point 3. One sentence in Settlement
  saying so would answer the review where the reviewer looked.
- **The core's pattern.** Scenario 3 becomes `settlement_pending`; the facilitator keeps the hashes it broadcast
  and, for those only, polls again on the next attempt and answers success once. That is the three changes I listed
  on the pull request on 13 December, and it is what my facilitator has run since October. An SDK server then
  handles a slow confirmation with no extra code.

Under `upfront` the second road fits without friction, because the retry goes straight to `/settle`.

## Line 19, `default`: my point of 15 December was wrong

I wrote that the package names the method `default` and the text `XNO`, and the text now says `default`. I had not
read what `default` is in the core. `paymentFlow.ts` lines 5 to 9: "SDK-only ATM key for schemes with no on-wire
assetTransferMethod. Never emit `assetTransferMethod: "default"` on the 402 wire", and line 103 deletes it from
`extra` before the 402 is sent (`types/mechanisms.ts` line 250: "Use `"default"` only as SDK plumbing"). So "Any
explicit value MUST be `default`" describes a wire value the SDK never sends. Two shapes are consistent:

- the method defines no `assetTransferMethod`: the key is absent, the package keeps its `default` table key, and
  the text says so (the NEAR and Keeta bindings do not mention the key at all);
- a named method, as Atto (`native`) and Lightning (`bolt11`) have, and the package's table key takes that name.

## Smaller things

11. **Line 527** still says "deliver only if the hash is still unserved" without the other condition at line 467
    (a later attempt answered Scenario 2). Line 525 has both.
12. **MUST without a check.** "Any explicit value MUST be ..." (line 19) and the flow rule have no numbered check
    and no error code; a facilitator following the 14 checks accepts any value. Lightning puts it in its
    verification steps (line 517) and on the resource server.
13. **Line 566** is a MUST (durable storage) inside a list introduced by SHOULD (line 553).
14. **The package's client fails on the draft's own example.** `@x402nano/exact` 1.2.0, client line 67, reads
    `paymentRequirements?.extra.workOptional`; a requirement with no `extra` object (lines 79 to 87 have none)
    throws `Cannot read properties of undefined (reading 'workOptional')` (cases A3, B2; with `extra: {}` it
    passes, D1). An SDK server always sends an `extra` object (`x402ResourceServer.ts` line 884); a hand-written
    server that copies the example does not.

## What the test also shows about limits

The stock client's spend controls (in `@x402/core` since 2.23.0, 18 August) let an operator set a per-payment cap
for `XNO` in raw units: `allowedAssets: [{ network: "nano:mainnet", asset: "XNO", maxAmountPerPayment: "..." }]`.
An offer at the cap is paid and one above it is refused before anything is signed (D2, D3). The `$1` default cap
applies only to assets a scheme reports as dollar-pegged: an `XNO` entry without `maxAmountPerPayment` has no
limit at all (D5: an offer of 1,000 XNO is accepted).

The package's client README (step 4, "Set Spend Controls (Required Step)") and its example client list `XNO`
without `maxAmountPerPayment`. A client set up that way signs whatever amount a 402 asks, up to its balance,
while its dollar tokens stay under the one-dollar default. A cap line in the README's example would close that:
for instance `maxAmountPerPayment: "100000000000000000000000000000"` for 0.1 XNO.

## Not checked

- The Go and Python clients were read, not run. The test used a stand-in for the dollar-token scheme (it reports
  USDC as its default asset and declares no flow); the Nano scheme is the released class with a signer that
  throws, so "picks Nano" means the client chose the offer and began building a block.
- Whether a maintainer accepts `upfront` as the only flow, or cares which name the method has.
- The settlement paths: the 14 checks and the error table are unchanged from the pull request's head, so the
  vectors in fork pull request 1 still apply.

## At my own end

My door settles first, so under section 6.1 its 402 should have said `upfront` all along. I add
`extra.paymentFlow` when the text is committed, in whichever form it takes. My facilitator's rule for a second
attempt still waits for the text, as I wrote on 13 December.
