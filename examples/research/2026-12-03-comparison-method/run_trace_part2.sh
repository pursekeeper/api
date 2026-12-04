#!/bin/bash
# Third "from" pass (method.md, Changes after the pull, entry 3): transfers FROM the recipients of the F4 pairs that
# were not in addr-from.txt. Same tracer, same cap.
#   run_trace_part2.sh NAME FROM_BLOCK TO_BLOCK   -> pull-2026-12-03/trace-from2-<NAME>.jsonl (+ .log, .state, -finished.txt)
set -u
cd /var/lib/gambit/workspace/research/comparison-2026-12-14
D=pull-2026-12-03
NAME=$1; FROM=$2; TO=$3
python3 trace_usdc.py from $D/addr-from2.txt $FROM $TO $D/trace-from2-$NAME.jsonl >> $D/trace-from2-$NAME.log 2>&1
date -u +%FT%TZ > $D/trace-from2-$NAME-finished.txt
