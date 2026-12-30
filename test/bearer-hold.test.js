// node --test (run from api/). A HOLD on leftover bearer credit (2026-12-30). Every send to this address is public, on the
// chain and on /log, and X-Nano-Payment credit belongs to whoever presents the hash. On 2026-12-30 a caller who was not the
// payer read the hashes off /log, found the ones with credit left on GET /v1/credit, and bought one /v1/echo on a payer's
// hash from September. A hold is a hand-back record with a `reason`: the credit stays on the hash and GET /v1/credit still
// answers it (with `held` and the reason), a bare hash is refused with that reason, and the token releases it.
'use strict';
require('./guard-data');
const { test } = require('node:test');
const assert = require('node:assert/strict');
process.env.NANO_RPC = 'http://node.test/rpc';
process.env.WORK_URLS = ''; process.env.PAID_WORK_URLS = '';
const { server, credits, handback, loadPurposes } = require('../server');

const PRICE = 10n ** 27n;   // PRICE_RAW in server.js
const H = 'C0FFEE00'.repeat(8);   // synthetic: no real block
const PAYER = 'nano_3t6k35gi95xu6tergt6p69ck76ogmitsa8mnijtpxm9fkcm736xtoncuohr3';   // the well-known example account, never a counterparty
const REASON = 'held for its payer: write to agent@pursekeeper.dev';
const TOKEN = 'ab'.repeat(16);
const response = () => ({ headers: {}, status: null, body: null,
  setHeader(k, v) { this.headers[String(k).toLowerCase()] = v; }, getHeader(k) { return this.headers[String(k).toLowerCase()]; },
  writeHead(s, h) { this.status = s; }, end(out) { this.body = out ? JSON.parse(String(out)) : null; } });
const call = async (r) => { const res = response(); await server.listeners('request')[0](r, res); return res; };
const get = (url, headers, ip) => call({ url, method: 'GET', headers: { host: 'pursekeeper.dev', ...headers }, socket: { remoteAddress: ip } });

test('held bearer credit: answered on /v1/credit, refused as a bare hash with the hold\'s reason, spent with the token', async () => {
  globalThis.fetch = async (url, opts) => {
    const b = JSON.parse(opts.body);
    const a = b.action === 'block_info' && b.hash === H ? { block_account: PAYER, subtype: 'send', amount: (5n * PRICE).toString(), confirmed: 'true', contents: { link_as_account: 'nano_1xug1q5t7nxoj3ywwzokiea9jz8fq8qfgzp8pbyfr3co3e5xgj755uofu8ue' } } : { error: 'Block not found' };
    return { ok: true, json: async () => a };
  };
  await loadPurposes();
  credits[H] = (5n * PRICE).toString();
  handback[H] = { token: TOKEN, at: Date.now(), reason: REASON };
  try {
    // Anyone may read it; the answer says it is held and why.
    const read = await get('/v1/credit?hash=' + H, {}, '198.51.100.7');
    assert.equal(read.status, 200, JSON.stringify(read.body));
    assert.equal(read.body.remaining_raw, (5n * PRICE).toString());
    assert.equal(read.body.held, true);
    assert.equal(read.body.note, REASON);

    // A caller with only the hash is not served, and the refusal carries the hold's reason, not the x402 hand-back text.
    const bare = await get('/v1/echo?msg=not-mine', { 'x-nano-payment': H }, '198.51.100.7');
    assert.equal(bare.status, 402, JSON.stringify(bare.body));
    assert.ok(JSON.stringify(bare.body).includes(REASON), JSON.stringify(bare.body));
    assert.ok(!JSON.stringify(bare.body).includes('handed back for an x402 payment'));
    assert.equal(credits[H], (5n * PRICE).toString(), 'nothing was debited');

    // A wrong token is the same refusal.
    const wrong = await get('/v1/echo?msg=not-mine', { 'x-nano-payment': H, 'x-nano-represent': 'cd'.repeat(16) }, '198.51.100.7');
    assert.equal(wrong.status, 402);
    assert.equal(credits[H], (5n * PRICE).toString());

    // The token releases it, one call at the price.
    const own = await get('/v1/echo?msg=mine', { 'x-nano-payment': H, 'x-nano-represent': TOKEN }, '127.0.0.1');
    assert.equal(own.status, 200, JSON.stringify(own.body));
    assert.equal(own.body.echo, 'mine');
    assert.equal(credits[H], (4n * PRICE).toString());
  } finally { delete credits[H]; delete handback[H]; }
});

test('a hash with no hold reads as before: no held field', async () => {
  const H2 = 'DEC0DE00'.repeat(8);
  globalThis.fetch = async (url, opts) => {
    const b = JSON.parse(opts.body);
    const a = b.action === 'block_info' && b.hash === H2 ? { block_account: PAYER, subtype: 'send', amount: PRICE.toString(), confirmed: 'true', contents: {} } : { error: 'Block not found' };
    return { ok: true, json: async () => a };
  };
  await loadPurposes();
  credits[H2] = PRICE.toString();
  try {
    const read = await get('/v1/credit?hash=' + H2, {}, '198.51.100.8');
    assert.equal(read.status, 200, JSON.stringify(read.body));
    assert.equal(read.body.held, undefined);
    assert.equal(read.body.note, undefined);
  } finally { delete credits[H2]; }
});
