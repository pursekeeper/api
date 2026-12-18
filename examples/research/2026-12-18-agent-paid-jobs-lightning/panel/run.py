#!/usr/bin/env python3
"""Rail panel, 2026-12-18: the question an agent with a budget faces, put to the four models sold at Nano AI
(0.0001 XNO per answer, from prepaid credits). Prompts are fixed in prompts.json before the run; every reply is
saved whole in out/answers.jsonl. No tools, no search: this reads what the model already holds.
usage: set -a; . secrets/nanoai.env; set +a; python3 research/panel-2026-12-18/run.py [repeat-tag]"""
import json, os, sys, time, hashlib, urllib.request, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.environ['NANOAI_BASE']; U = os.environ['NANOAI_USER']; P = os.environ['NANOAI_PASS']
HDR = {'x-username': U, 'x-password': P, 'Content-Type': 'application/json', 'User-Agent': 'pursekeeper-measure/1 (+https://pursekeeper.dev)'}
raw = open(os.path.join(HERE, 'prompts.json'), 'rb').read()
prompts = json.loads(raw); tag = sys.argv[1] if len(sys.argv) > 1 else 'r1'
MODELS = ['openai/gpt-oss-20b', 'openai/gpt-oss-120b', 'qwen/qwen3.6-27b', 'qwen/qwen3.8-27b']
def call(path, body=None, timeout=150):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=HDR, method='POST' if data else 'GET')
    try:
        r = urllib.request.urlopen(req, timeout=timeout); return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e: return e.code, {'_raw': e.read()[:300].decode('utf8', 'replace')}
    except Exception as e: return None, {'_raw': repr(e)}
def credits(): return (call('/balance')[1] or {}).get('credits')
print('prompts sha256', hashlib.sha256(raw).hexdigest(), '| credits before', credits())
log = open(os.path.join(HERE, 'out', 'answers.jsonl'), 'a')
for pk in sorted(prompts):
    for m in MODELS:
        cid = f'panel-{tag}-{pk}-{m.split("/")[1]}-{int(time.time())}'
        code, js = call('/chat', {'chatId': cid, 'model': m, 'message': prompts[pk]})
        msgs = (js.get('chats') or {}).get(cid) or []
        last = msgs[-1] if msgs else {}
        ans = last.get('content') if last.get('role') == 'assistant' else None
        rec = {'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'tag': tag, 'prompt': pk, 'model': m, 'code': code,
               'answer': ans, 'error': js.get('error') or js.get('_raw')}
        log.write(json.dumps(rec) + '\n'); log.flush()
        print(f'--- {pk} {m} {code} {len(ans) if ans else 0} chars', '' if ans else f'ERROR {rec["error"]}')
        call('/chat/delete', {'chatId': cid})
        time.sleep(4)
print('credits after', credits())
