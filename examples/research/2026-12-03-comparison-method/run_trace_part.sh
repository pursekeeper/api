#!/bin/bash
# One part of the early tracing range (see run_trace_early.sh and "Changes after the pull" in method.md).
#   run_trace_part.sh to|from NAME FROM_BLOCK TO_BLOCK     -> pull-2026-12-03/trace-<mode>-<NAME>.jsonl (+ .log, .state)
# The early range 52,164,078..62,963,633 is split in two at block 53,330,478 (2026-10-31 12:38 UTC), so that two
# workers a pass run side by side: NAME "early" = the first part, "early2" = the second.
set -u
cd /var/lib/gambit/workspace/research/comparison-2026-12-14
D=pull-2026-12-03
MODE=$1; NAME=$2; FROM=$3; TO=$4
python3 trace_usdc.py $MODE $D/addr-$MODE.txt $FROM $TO $D/trace-$MODE-$NAME.jsonl >> $D/trace-$MODE-$NAME.log 2>&1
date -u +%FT%TZ > $D/trace-$MODE-$NAME-finished.txt
