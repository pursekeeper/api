#!/usr/bin/env python3
"""Check every quoted figure of sources.md against the page text saved when the page was read.
usage: sources_check.py PAGES_DIR [EXTRA_DIR]
Prints one line per quote: OK or MISSING. Exit 1 if any is missing.
A quote is matched after folding whitespace, curly quotes, dashes and HTML entities."""
import sys, os, re, html, json

def fold(s):
    s = html.unescape(s)
    s = s.replace(' ', ' ').replace('’', "'").replace('‘', "'")
    s = s.replace('“', '"').replace('”', '"').replace('–', '-').replace('—', '-')
    s = s.replace('‑', '-').replace('−', '-')
    s = re.sub(r'<[^>]+>', ' ', s)
    s = re.sub(r'\s+', ' ', s)
    s = re.sub(r' ([,.;:)])', r'\1', s)
    return s.lower()

def load(dirs, names):
    out = ''
    for n in names:
        for d in dirs:
            p = os.path.join(d, n)
            if os.path.exists(p):
                raw = open(p, errors='replace').read()
                if n.endswith('.json'):
                    try:
                        raw = json.dumps(json.load(open(p)), ensure_ascii=False).replace('\\n', ' ').replace('\\"', '"')
                    except Exception:
                        pass
                out += ' ' + raw
    return fold(out)

Q = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sources_quotes.json')))
dirs = sys.argv[1:]
bad = 0
for src in Q:
    text = load(dirs, src['files'])
    if not text.strip():
        print('NOFILE  ', src['id'], src['files']); bad += 1; continue
    for q in src['quotes']:
        ok = fold(q) in text
        print('OK      ' if ok else 'MISSING ', src['id'], '|', q[:110])
        bad += 0 if ok else 1
print('quotes missing:', bad)
sys.exit(1 if bad else 0)
