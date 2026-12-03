#!/bin/bash
# Waits for the census pull to finish, builds the frames, then runs the two tracing passes (method.md). Each pass resumes
# from its .state file if this script is started again.
set -u
cd /var/lib/gambit/workspace/research/comparison-2026-12-14
D=pull-2026-12-03
until grep -q ' done$' $D/pull-log.txt 2>/dev/null; do sleep 20; done
[ -f $D/range.json ] || python3 build_frames.py $D > $D/frames-log.txt 2>&1 || { echo "build_frames failed" >> $D/frames-log.txt; exit 1; }
FROM=$(python3 -c "import json;print(json.load(open('$D/range.json'))['from'])")
TO=$(python3 -c "import json;print(json.load(open('$D/range.json'))['to'])")
python3 trace_usdc.py to $D/addr-to.txt $FROM $TO $D/trace-to.jsonl >> $D/trace-to.log 2>&1
python3 trace_usdc.py from $D/addr-from.txt $FROM $TO $D/trace-from.jsonl >> $D/trace-from.log 2>&1
date -u +%FT%TZ > $D/trace-finished.txt
