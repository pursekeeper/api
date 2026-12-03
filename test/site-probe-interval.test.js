// node --test  (run from api/). A seller entry may ask to be probed less often than every ten minutes (probe.every_ms).
// Until 2026-12-03 the sellers page gave one fixed reason for that, "the seller limits unpaid quotes", and showed the probe
// time without its date. Both were right for the one entry that used the field (an hourly probe). A host asked once a day
// at its operator's request needs its own reason (probe.every_why) and the date next to the time.
'use strict';
const { test, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const SCRATCH = fs.mkdtempSync(path.join(os.tmpdir(), 'site-probe-interval-'));
// The module probes on a timer; nothing may land in the site's own data/ while a test runs.
const DATA_DIR = path.join(__dirname, '..', 'data') + path.sep;
const inData = (p) => String(p).startsWith(DATA_DIR);
const realWrite = fs.writeFileSync, realAppend = fs.appendFileSync, realOpen = fs.openSync;
fs.writeFileSync = (p, ...a) => (inData(p) ? undefined : realWrite(p, ...a));
fs.appendFileSync = (p, ...a) => (inData(p) ? undefined : realAppend(p, ...a));
fs.openSync = (p, ...a) => (inData(p) ? realOpen(path.join(SCRATCH, 'sink'), 'w') : realOpen(p, ...a));
const site = require('../site');
after(() => {
  fs.writeFileSync = realWrite; fs.appendFileSync = realAppend; fs.openSync = realOpen;
  try { fs.rmSync(SCRATCH, { recursive: true, force: true }); } catch {}
});

test('the interval is said in minutes under a day, "once a day" at a day, hours above it', () => {
  assert.equal(site.everyTextForTest(3_600_000), 'every 60 min');
  assert.equal(site.everyTextForTest('3600000'), 'every 60 min');
  assert.equal(site.everyTextForTest(86_400_000), 'once a day');
  assert.equal(site.everyTextForTest(172_800_000), 'every 48 h');
});

test('an hourly entry with no reason of its own reads exactly as it did before', () => {
  const note = site.cachedNoteForTest('2026-12-03T11:27:47.138Z', { every_ms: 3_600_000 });
  assert.equal(note, '; probed 11:27 UTC (asked every 60 min, the seller limits unpaid quotes)');
});

test('a daily entry shows the date of its probe and its own reason, escaped', () => {
  const note = site.cachedNoteForTest('2026-12-03T12:40:05.000Z', { every_ms: 86_400_000, every_why: 'at the operator\'s request <2026-12-03>' });
  assert.equal(note, '; probed 2026-12-03 12:40 UTC (asked once a day, at the operator\'s request &lt;2026-12-03&gt;)');
});
