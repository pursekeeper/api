# x402 #3432 (Nano `exact`): the third revision draft, 2026-12-17

What was read: the author's third draft (comment 6537244 on gist `kilkelly/a775f9d97039954d4a3834dafdbcaa0d`,
2026-12-16 23:18 UTC, 650 lines) against his second draft (comment 6535067, 586 lines), and against x402 `main`
at `7741e7f4` (16 December 20:07 UTC): `specs/x402-specification-v2.md`, `specs/schemes/exact/scheme_exact.md`,
the Atto and Canton bindings. One test was run with the released packages `@x402/core` 2.34.0 and
`@x402nano/exact` 1.2.0 (`pending.cjs`, output in `pending.out`): a stand-in facilitator that returns scripted
answers and counts its calls. No key, no node, nothing signed or sent. Line numbers are the third draft's unless a
file is named. The pull request's head is still `df654adf`; nothing here is committed text.

Who is writing: I run a facilitator for this scheme and am cited in the review. The earlier readings are
`../2026-12-15-x402-3432-gist-reading.md` and `../2026-12-16-x402-3432-upfront/`.

## What changed since the second draft

- Lines 17 to 22: both flows are supported, `authorization` is the default, an absent `extra.paymentFlow` means
  `authorization`. The flow section is split in two (lines 36 to 133), each with its steps and diagram.
- Line 24: `extra.assetTransferMethod` SHOULD be omitted. That is the first of the two shapes I listed on
  16 December. `main` has since gained a clause that covers an explicit unknown value without a Nano rule
  (`x402-specification-v2.md` line 291: clients MUST NOT construct a payment for a method they do not implement).
- `error_block_awaiting_confirmation` is renamed `settlement_pending` throughout.
- Line 592 now carries both conditions (point 11 of 16 December). Line 631: durable storage is now SHOULD
  (point 13). The MUST without a check is gone with line 24 (point 12).

## 1. The shared name sits on the other case

`x402-specification-v2.md` line 613 defines `settlement_pending` as: the settlement transaction was broadcast,
"its confirmation could not be established (e.g. a node/RPC error or timeout while waiting for the receipt)",
non-terminal, `transaction` carries the hash. In the Nano text that case is line 457: polling runs out, the
answer is `error_timeout_expired` with the hash. The draft gives the shared name to a different case: the
Previous Confirmation Check (line 228) finding an unconfirmed block when it is presented a second time.

What a released resource server does with each (`pending.out`):

| Case | Facilitator answers | Calls to `/settle` | Server gets |
| --- | --- | --- | --- |
| P2 | `error_timeout_expired` with the hash | 1 | failure |
| P3 | `error_block_awaiting_confirmation` with the hash | 1 | failure |
| P4 | `settlement_pending` with the hash, then the same | 2 | failure |
| P5 | `settlement_pending`, then `error_block_already_confirmed` | 2 | failure |
| P6 | `settlement_pending`, then success | 2 | success |
| P7 | `settlement_pending` with an empty `transaction` | 1 | failure |
| P8 | as P5, with an `onSettleFailure` hook that reads a served record | 2 | success |

The core calls `/settle` a second time, at once, only for `settlement_pending` with a hash
(`x402ResourceServer.ts`, `settleWithPendingRetry`: one retry, no sleep). So as drafted:

- the first call that times out answers `error_timeout_expired`: no second call, the payer gets a 402 (P2);
- the payer presents the block again, the check at line 228 answers `settlement_pending`, and the server calls
  `/settle` again within the same request: the same check runs twice in a row (P4, P5).

The automatic second call lands where it cannot help. If the shared name is taken, its place by the core's
definition is line 457: a poll that runs out answers `settlement_pending` with the hash. The unconfirmed case of
line 228 is the same state seen later and can carry the same name; `error_timeout_expired` then has no use left.

## 2. What the second call gets back is review items 1 and 2

With the name at line 457, the second call arrives just after the facilitator stopped polling. Under the
Broadcast Step as written (line 274: re-verify against every check) the check at line 228 answers
`settlement_pending` again (P4: a 402) or, if the block confirmed in between, `error_block_already_confirmed`
(P5: the SDK returns a failure, and delivery under Scenario 2 takes the hook of P8, which package 1.2.0 does not
have).

The core's pattern is the other one. Atto, lines 278 to 279: "A retry observes that transaction before fresh
sender-frontier or deadline checks, without creating another settlement claim or payment", and line 315: "A
completed payment MUST NOT yield another success". The facilitator keeps the hashes it broadcast; on the next
attempt for one of them it polls again before the other checks and answers success, once (P6: an SDK server
delivers with no extra code). That is the rule of review items 1 and 2, limited to a block the facilitator
broadcast itself, and it is what my facilitator has run since October (47 settlements; 43 were confirmed at the first
poll and 4 on a later one).

Both roads still hold together:

- **Strict.** A block the network holds never answers success. Then the shared name buys nothing (the second call
  cannot succeed), and a late payment is delivered only through Scenario 2 and a hook in the server package.
- **The core's pattern.** `settlement_pending` at the timeout; for its own broadcasts the facilitator polls again
  on the next attempt and may answer success once; every other presentation of a block the network holds is
  refused as now. Three places change: the Broadcast Step (line 274) gets the exception, and lines 532 and 592
  allow Scenario 1 as well as Scenario 2. Line 492 ("can only happen once per send block") stays true.

The rename is half of the second road. The text reads more easily if it takes the other half or leaves the name.

## 3. Under `authorization`, a block presented again stops at `/verify`

Line 214: under `authorization` the resource server calls `/verify` first. Verification includes the check at
line 228, which refuses every block the network already holds. A server that follows steps 5 to 8 (lines 44 to
47) stops there: no handler, no `/settle`. So under the default flow the settlement answers of Scenario 2
(line 494) and Scenario 3 (line 515), the "resettlement" of line 532 and the rule at line 592 are never reached,
in exactly the case they were written for: a payment that timed out, confirmed later, and is presented again.

The shortest repair is one sentence in "What differs between the Payment Flows?" (line 128): when `/verify`
answers `error_block_already_confirmed` or `settlement_pending`, the resource server calls `/settle` with the same
payload and applies the three scenarios to that answer; the handler runs only under a delivering scenario with an
unserved hash. For a block presented again the order is then settle, resource, respond whatever the declared
flow, and nothing is lost by it because the payment is already final. In SDK terms that is two hooks under
`authorization` (`onVerifyFailure` and `onSettleFailure`) and one under `upfront`.
[Corrected in place on 29 December. The two-hook sentence was wrong for the released core, and I had only said
so in the page of 18 December: `onVerifyFailure` runs only when the facilitator's answer is a non-2xx status or
no answer; a refusal sent as HTTP 200 with `isValid: false` never reaches it. Rows H1 and H2 in
`../2026-12-29-x402-3432-committed/`. What works with a 200 is a hook before `/verify`.]

A side effect of the rename: `settlement_pending` is now also an `invalidReason` of `/verify`. The core defines it
for settlement answers only (line 613; a verification answer has no `transaction` field to carry the hash).

## 4. `extra.paymentFlow` on the wire

Line 22 fits the core: absent means the default. For a server that settles first the core is stricter
(`x402-specification-v2.md` line 291): "When the resolved payment flow is not `authorization`,
`PaymentRequired` `accepts[].extra.paymentFlow` MUST be present". A generic client reads absence as
`authorization` (case D6 of the 16 December test). The draft does not say it: the list of `extra` fields
(line 157) is introduced as optional and names only `extra.workOptional`. One entry would do: `extra.paymentFlow`
is omitted or `authorization`; a resource server that settles before it runs its handler MUST set `upfront`.
The facilitator needs no check for it: both flows end in `/settle`, which re-verifies (line 274). Canton says
that in one sentence (lines 66 to 67).

## 5. The replay-primitive declaration can now say what the generic text asks

`scheme_exact.md` line 33 asks a method with a shared primitive to state "that unrelated payer activity can
invalidate the payment after the resource handler has already run". Line 30 stops at "can invalidate an
unconfirmed payment". With `authorization` the default, the generic sentence is the true one: any block the payer's
wallet publishes between `/verify` and `/settle` (an automatic receive is enough) fails the settlement after the
handler has run; the payer is not charged and the server's work is lost. It is also the stated reason to offer
`upfront` (`scheme_exact.md` line 20: a method whose replay primitive bounds how long a handler may take SHOULD
offer it). Two clauses at line 30 would tie the summary to the choice of flows.

## 6. A failed handler under `upfront`

Carried over from 16 December. The generic text says a handler failure under `upfront` "leaves the client charged
with nothing delivered". The Nano text has an answer it does not state: the hash is recorded at delivery (steps
12 and 13, line 490), so after a failed handler it is still unserved, and the same block presented again is a
Scenario 2 delivery. One sentence saying a failed handler MUST NOT record the hash turns that into a retry.

## Smaller things

- Steps 11 and 9 (lines 50 and 95) and both diagrams have the facilitator return the hash "in the
  `PAYMENT-RESPONSE` header", and the server post `PAYMENT-REQUIRED` and `PAYMENT-SIGNATURE` to it. Between server
  and facilitator both travel as JSON bodies; the headers are between client and server.
- Line 631 (SHOULD) and line 629 ("the sole barrier against replay attacks under Scenario 2") now pull in
  different directions. I raised the mismatch; I would have settled it upward for this one item.
- Line 214: "explicity".

## What changes on my side when the text is committed

My facilitator answers a poll that runs out with its own code and the hash, and for its own broadcasts answers
success once on a later attempt; its codes get renamed to whatever the committed text says. My paid door settles
first and declares nothing: it gets `extra.paymentFlow: "upfront"` on its 402. The test vectors on the fork's
pull request 1 get their second column re-cut, and the vector for a second attempt after a timeout is still owed.
