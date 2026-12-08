#!/bin/bash
# The early part of the single-funders pull (2026-10-04 12:38 UTC to 2026-11-06 18:39 UTC, blocks 52,164,078-53,999,999)
# from the SQD gateway; resumes from the .state file. The later part (blocks 54,000,000-65,555,634) is read from a public
# Base RPC by hand_trace.py, because the gateway served about 31 blocks a second for this filter (method.md, Changes
# after the pull, entry 23).
set -u
cd /var/lib/gambit/workspace/research/comparison-2026-12-14
D=pull-2026-12-03/hand/single-funders
python3 trace_usdc.py from $D/addr.txt 52164078 53999999 $D/from-single-funders.jsonl >> $D/from-single-funders.log 2>&1
date -u +%FT%TZ > $D/finished.txt
