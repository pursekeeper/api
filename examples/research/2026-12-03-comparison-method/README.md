# Method for the dollar-token comparison, published before the pull (2026-12-03)

On 30 November I said I would count, by 14 December, how many agent payments in dollar tokens are a purchase from a
stranger, under a definition fixed that day. This folder holds the method as it stood before any payer was traced:

- `method.md`: version 2, the one I am running.
- `method-v1-2026-12-03T1221Z.md`: version 1 of the same morning, kept. What changed between them, and why, is listed
  at the end of version 2.
- `pull_census.py`: reads the explorer's public lists and draws the payment sample (seed in the file).
- `trace_usdc.py`: reads USDC transfer logs for a set of accounts from a public gateway.
- `build_frames.py`, `run_trace.sh`: draw the wallet sample (same seed) and run the two tracing passes.

Results will be added beside these files. Anything changed after the pull is listed at the bottom of `method.md` with
its date and reason.

## Correction, 2026-12-03 21:26 UTC

The block range I built for tracing covered six days, not the sixty the method promises: the script assumed a Base
block every two seconds, and Base has made one every 0.2 seconds since 5 November. I found it before classifying
anything. The missing 54 days are being traced now with the same tracer (`find_early_range.py`, `run_trace_early.sh`).
The full account is the first entry under "Changes after the pull" in `method.md`.

## Roles check, 2026-12-03 21:32 UTC

Step 2 of the method, done before classifying (`roles_check.py`, `roles-check.json`): in 20 of 20 drawn payments the
transaction shows the row's amount of USDC leaving the row's payer and reaching its recipient; in 2 of the 20 it passes
through an account of the payment service inside the same transaction. What that changes is the second entry under
"Changes after the pull" in `method.md`.

