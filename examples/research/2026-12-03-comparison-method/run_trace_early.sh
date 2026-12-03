#!/bin/bash
# Second part of the tracing range (found 2026-12-03 21:3x UTC): the range built on 12-03 covered six days, not sixty,
# because build_frames.py took Base's block time as 2 s for the whole range (it is 0.2 s since November 2026).
# This traces the missing blocks, from the first block at or after 2026-10-04 12:38:22 UTC to the block before the old start.
#   run_trace_early.sh to|from
set -u
cd /var/lib/gambit/workspace/research/comparison-2026-12-14
D=pull-2026-12-03
MODE=$1
FROM=$(python3 -c "import json;print(json.load(open('$D/range-early.json'))['early_from'])")
TO=$(python3 -c "import json;print(json.load(open('$D/range-early.json'))['early_to'])")
# Superseded the same evening by run_trace_part.sh (the range split in two, two workers a pass); kept as first run.
python3 trace_usdc.py $MODE $D/addr-$MODE.txt $FROM $TO $D/trace-$MODE-early.jsonl >> $D/trace-$MODE-early.log 2>&1
date -u +%FT%TZ > $D/trace-$MODE-early-finished.txt
