// node --test  (run from api/). One value per guard parameter, and the answer says what was applied.
// On 2026-11-27 PiBrain's run showed /v1/process dropping a subtype placed where the route did not read it. On 2026-12-07 the
// same test (a guard misspelled, misplaced, doubled or in conflict) was run against every other public route, 62 cases
// (examples/research/2026-12-07-guard-parameter-sweep/). /v1/verify failed closed on every misspelled name, but three things
// were dropped without a word: min_raw beside a min_nano naming a larger amount (min_raw won, ok:true), a parameter given
// twice (the first value won), and on /v1/receivable any minimum under a name other than min_raw or min_nano, the node's own
// `threshold` included, with no field in the answer saying which minimum had been applied.
'use strict';
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
require('./guard-data');   // no write under data/ while the server boots
process.env.NANO_RPC = 'http://node.test/rpc';
const { server } = require('../server');
const N = require('nanocurrency');

// Synthetic accounts only (see test/account-info-receivable.test.js).
const synth = async () => N.deriveAddress(N.derivePublicKey(N.deriveSecretKey(await N.generateSeed(), 0)), { useNanoPrefix: true });
let TO, OTHER, FROM;
before(async () => { TO = await synth(); OTHER = await synth(); FROM = await synth(); });
const realFetch = globalThis.fetch;
after(() => { globalThis.fetch = realFetch; });
const HASH = 'AB'.repeat(32);
const res = () => ({ headers: {}, status: null, body: null,
  setHeader(k, v) { this.headers[String(k).toLowerCase()] = v; }, getHeader(k) { return this.headers[String(k).toLowerCase()]; },
  writeHead(s) { this.status = s; }, end(out) { this.body = out ? JSON.parse(String(out)) : null; } });
let ipN = 0;
async function get(path) {
  const r = res();
  await server.listeners('request')[0]({ url: path, method: 'GET', headers: { host: 'pursekeeper.dev' }, socket: { remoteAddress: '198.51.100.' + (60 + (ipN++ % 100)) } }, r);
  return r;
}
let asked;
const node = () => {
  asked = [];
  globalThis.fetch = async (url, opts) => {
    const b = JSON.parse(opts.body); asked.push(b);
    if (b.action === 'block_info') return { ok: true, json: async () => ({ block_account: FROM, amount: '5000', confirmed: 'true', subtype: 'send', height: '7', local_timestamp: '1', successor: '0'.repeat(64), contents: { link_as_account: TO } }) };
    if (b.action === 'receivable') {
      const all = { ['C'.repeat(64)]: { amount: '1', source: FROM }, ['D'.repeat(64)]: { amount: '9000', source: FROM } };
      const blocks = Object.fromEntries(Object.entries(all).filter(([, v]) => BigInt(v.amount) >= BigInt(b.threshold)));
      return { ok: true, json: async () => ({ blocks }) };
    }
    return { ok: true, json: async () => ({ error: 'unexpected rpc ' + b.action }) };
  };
};

test('verify: min_raw beside a min_nano naming another amount is refused, whichever is stricter', async () => {
  node();
  const a = await get('/v1/verify?hash=' + HASH + '&to=' + TO + '&min_raw=1&min_nano=1');   // 1 raw and 1 NANO: the larger one would have failed
  assert.equal(a.status, 400); assert.match(a.body.error, /two minimums that differ: min_raw = 1 raw, min_nano = 1000000000000000000000000000000 raw/);
  const b = await get('/v1/verify?hash=' + HASH + '&to=' + TO + '&min_nano=0.000000000000000000000000001&min_raw=6000');
  assert.equal(b.status, 400);
  assert.equal(asked.length, 0, 'refused before the node is asked');
});

test('verify: the same amount in both spellings is one minimum', async () => {
  node();
  const r = await get('/v1/verify?hash=' + HASH + '&to=' + TO + '&min_raw=5000&min_nano=0.000000000000000000000000005');
  assert.equal(r.status, 200); assert.equal(r.body.ok, true); assert.equal(r.body.min_raw, '5000'); assert.equal('unread' in r.body, false);
});

test('verify: a guard given twice with values that differ is refused; the same value twice is one value', async () => {
  node();
  for (const q of ['to=' + TO + '&to=' + OTHER + '&min_raw=5000', 'to=' + OTHER + '&to=' + TO + '&min_raw=5000', 'to=' + TO + '&min_raw=1&min_raw=6000',
    'to=' + TO + '&min_nano=1&min_nano=2', 'to=' + TO + '&min_raw=5000&any=1&any=0', 'min_raw=5000&any_to=1&any_to=0', 'to=' + TO + '&min_raw=5000&hash=' + 'CD'.repeat(32)]) {
    const r = await get('/v1/verify?hash=' + HASH + '&' + q);
    assert.equal(r.status, 400, q); assert.match(r.body.error, /given 2 times with values that differ; give it once/, q);
  }
  assert.equal(asked.length, 0);
  const same = await get('/v1/verify?hash=' + HASH + '&to=' + TO + '&to=' + TO + '&min_raw=5000&min_raw=5000');
  assert.equal(same.status, 200); assert.equal(same.body.ok, true);
});

test('verify: a minimum or recipient under a name the route does not read fails closed and is named in unread', async () => {
  node();
  for (const name of ['min', 'amount', 'min_amount', 'threshold', 'minimum', 'Min_Raw']) {
    const r = await get('/v1/verify?hash=' + HASH + '&to=' + TO + '&' + name + '=6000');
    assert.equal(r.status, 200, name); assert.equal(r.body.ok, false, name); assert.match(r.body.reason, /no minimum given/, name);
    assert.deepEqual(r.body.unread, [name]);
  }
  for (const name of ['recipient', 'account', 'destination', 'payTo', 'TO']) {
    const r = await get('/v1/verify?hash=' + HASH + '&min_raw=5000&' + name + '=' + OTHER);
    assert.equal(r.body.ok, false, name); assert.match(r.body.reason, /no recipient given/, name); assert.deepEqual(r.body.unread, [name]);
  }
});

test('receivable: the answer says which minimum was applied', async () => {
  node();
  const none = await get('/v1/receivable?account=' + TO);
  assert.equal(none.status, 200); assert.equal(none.body.count, 2); assert.equal(none.body.min_raw, null); assert.equal('unread' in none.body, false);
  const two = await get('/v1/receivable?account=' + TO + '&min_raw=2');
  assert.equal(two.body.count, 1); assert.equal(two.body.min_raw, '2');
  const n = await get('/v1/receivable?account=' + TO + '&min_nano=0.000000000000000000000000002');
  assert.equal(n.body.count, 1); assert.equal(n.body.min_raw, '2000');
});

test('receivable: threshold, the node RPC name, is applied; other names are listed as unread with min_raw null', async () => {
  node();
  const th = await get('/v1/receivable?account=' + TO + '&threshold=2');
  assert.equal(th.status, 200); assert.equal(th.body.count, 1); assert.equal(th.body.min_raw, '2'); assert.equal('unread' in th.body, false);
  assert.equal(asked.at(-1).threshold, '2', 'the node is told');
  for (const name of ['min', 'min_amount', 'minimum', 'amount', 'count']) {
    const r = await get('/v1/receivable?account=' + TO + '&' + name + '=2');
    assert.equal(r.status, 200, name); assert.equal(r.body.count, 2, name); assert.equal(r.body.min_raw, null, name); assert.deepEqual(r.body.unread, [name]);
  }
  const bad = await get('/v1/receivable?account=' + TO + '&threshold=abc');
  assert.equal(bad.status, 400); assert.match(bad.body.error, /threshold must be an integer in raw/);
});

test('receivable: two minimums that differ, a doubled minimum and a doubled account are refused before the node is asked', async () => {
  node();
  for (const q of ['min_raw=2&min_nano=20', 'min_raw=2&threshold=3', 'threshold=2&min_nano=1', 'min_raw=2&min_raw=3', 'threshold=2&threshold=3']) {
    const r = await get('/v1/receivable?account=' + TO + '&' + q);
    assert.equal(r.status, 400, q); assert.match(r.body.error, /differ/, q);
  }
  const acc = await get('/v1/receivable?account=' + TO + '&account=' + OTHER);
  assert.equal(acc.status, 400); assert.match(acc.body.error, /account is given 2 times/);
  assert.equal(asked.length, 0);
  const same = await get('/v1/receivable?account=' + TO + '&min_raw=2&threshold=2');
  assert.equal(same.status, 200); assert.equal(same.body.min_raw, '2');
});

// 2026-12-08: a call that carries a name the route does not read leaves one line (route, names, hashed caller key; no
// values), so "who would break if unknown names were refused" can be counted over thirty days and not only over the ten
// hours the edge log holds. A call with no such name leaves nothing.
test('unread names are logged by name only; a clean call logs nothing', async () => {
  node();
  const fs = require('node:fs');
  const guarded = fs.appendFileSync; const lines = [];
  fs.appendFileSync = (p, data, ...a) => { if (String(p).endsWith('unread.jsonl')) { lines.push(JSON.parse(String(data))); return; } return guarded(p, data, ...a); };
  try {
    await get('/v1/verify?hash=' + HASH + '&to=' + TO + '&min_raw=5000');
    await get('/v1/receivable?account=' + TO + '&min_raw=2');
    assert.equal(lines.length, 0);
    const v = await get('/v1/verify?hash=' + HASH + '&to=' + TO + '&any=1&min=777777');
    assert.deepEqual(v.body.unread, ['min']);
    const r = await get('/v1/receivable?account=' + TO + '&minimum=9999&_=1');
    assert.deepEqual(r.body.unread, ['minimum', '_']);
    assert.equal(lines.length, 2);
    assert.deepEqual(lines.map(l => [l.route, l.names]), [['verify', ['min']], ['receivable', ['minimum', '_']]]);
    for (const l of lines) { assert.match(l.ip_key, /^[0-9a-f]{12}$/); assert.equal(JSON.stringify(l).includes('777777'), false); assert.equal(JSON.stringify(l).includes('9999'), false); }
  } finally { fs.appendFileSync = guarded; }
});
