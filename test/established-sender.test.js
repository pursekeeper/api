// node --test (run from api/). A bearer hash (X-Nano-Payment) presented less than a minute after its send used to be
// answered "retry in a minute" whatever the paying account, because a one-time checkout wallet's fee block can follow its
// share by a few seconds. The README said only a wallet shorter than three blocks is held. On 2026-12-14 a 41-block
// account waited 85 s for a 0.001 XNO call (ledger 603). Since then: a send at height 4 or above in its account is
// credited at once; a send among the account's first three blocks is still held; a fee block after the send still refuses
// it; a missing height is never read as "established".
'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
process.env.NANO_RPC = 'http://node.test/rpc';
process.env.CHECKOUT_SECOND_LOOK_MS = '5';
require('./guard-data');   // every write under data/ is dropped before the server boots
const { server, credits, loadPurposes, establishedSender, ESTABLISHED_HEIGHT, FEE_COLLECTORS } = require('../server');
const ready = loadPurposes();

const TO = 'nano_1xug1q5t7nxoj3ywwzokiea9jz8fq8qfgzp8pbyfr3co3e5xgj755uofu8ue';
const FEE = [...FEE_COLLECTORS][0];
// Invented accounts (valid shape, no key behind them): never a real payer, so no list in data/ can name them.
const acct = (c) => 'nano_1' + c.repeat(59);
const PRICE = (10n ** 27n).toString();
const nowS = () => Math.floor(Date.now() / 1000);

// One invented payment per case: hash -> { from, height, age (s), next (the block after it, or none), calls }
const CASES = {
  ['A1'.repeat(32)]: { from: acct('a'), height: '41', age: 5 },
  ['B2'.repeat(32)]: { from: acct('b'), height: '2', age: 5 },
  ['C3'.repeat(32)]: { from: acct('c'), height: '41', age: 5, next: { type: 'send', account: FEE, amount: '1', hash: 'CD'.repeat(32), height: '42' } },
  ['D4'.repeat(32)]: { from: acct('d'), age: 5 },                       // no height in the node's answer
  ['E5'.repeat(32)]: { from: acct('e'), height: '3', age: 5 },          // one below the bar
  ['F6'.repeat(32)]: { from: acct('f'), height: '4', age: 5 },          // at the bar
  ['A7'.repeat(32)]: { from: acct('g'), height: '2', age: 120 },        // short account, but the minute has passed
};
const historyCalls = {};
globalThis.fetch = async (url, opts) => {
  const b = JSON.parse(opts.body);
  let a;
  const c = CASES[b.hash] || CASES[b.head];
  if (b.action === 'block_info' && c) {
    a = { block_account: c.from, subtype: 'send', amount: PRICE, confirmed: 'true', height: c.height || '1',
      local_timestamp: String(nowS() - c.age), contents: { link_as_account: TO } };
  } else if (b.action === 'account_history' && c) {
    historyCalls[b.head] = (historyCalls[b.head] || 0) + 1;
    const row = { hash: b.head, type: 'send', account: TO, amount: PRICE, local_timestamp: String(nowS() - c.age) };
    if (c.height) row.height = c.height;
    a = { history: c.next ? [row, c.next] : [row] };
  } else {
    a = { error: 'unexpected rpc ' + b.action };
  }
  return { ok: true, json: async () => a };
};

async function get(pathqs, hash) {
  const res = { headers: {}, status: null, body: null,
    setHeader(k, v) { this.headers[String(k).toLowerCase()] = v; },
    getHeader(k) { return this.headers[String(k).toLowerCase()]; },
    writeHead(s) { this.status = s; }, end(out) { this.body = out ? JSON.parse(String(out)) : null; } };
  const handlers = server.listeners('request');
  await handlers[handlers.length - 1]({ url: pathqs, method: 'GET',
    headers: { host: 'pursekeeper.dev', 'x-nano-payment': hash }, socket: { remoteAddress: '127.0.0.1' } }, res);
  return res;
}
const H = Object.keys(CASES);

test('pure: only the send that paid us, alone, at the bar or above, is an established sender', () => {
  const row = (height) => ({ hash: H[0], type: 'send', account: TO, height });
  assert.equal(ESTABLISHED_HEIGHT, 4);
  assert.equal(establishedSender([row('41')], TO, H[0]), true);
  assert.equal(establishedSender([row('4')], TO, H[0].toLowerCase()), true, 'hash case does not matter');
  assert.equal(establishedSender([row('3')], TO, H[0]), false);
  assert.equal(establishedSender([row('2')], TO, H[0]), false);
  assert.equal(establishedSender([row(undefined)], TO, H[0]), false, 'no height is not established');
  assert.equal(establishedSender([row('abc')], TO, H[0]), false);
  assert.equal(establishedSender([row('41'), { type: 'send', account: FEE }], TO, H[0]), false, 'a block after it is feePassthrough\'s to judge');
  assert.equal(establishedSender([{ ...row('41'), account: acct('z') }], TO, H[0]), false, 'not a send to us');
  assert.equal(establishedSender([{ ...row('41'), type: 'receive' }], TO, H[0]), false);
  assert.equal(establishedSender([{ ...row('41'), hash: H[1] }], TO, H[0]), false, 'another block at the head');
  assert.equal(establishedSender([], TO, H[0]), false);
  assert.equal(establishedSender(undefined, TO, H[0]), false);
});

test('a 5 s old send from a 41-block account pays for the call at once, with one look at the account', async () => {
  await ready;
  const r = await get('/v1/echo?msg=hi', H[0]);
  assert.equal(r.status, 200, JSON.stringify(r.body));
  assert.equal(r.body.echo, 'hi');
  assert.equal(historyCalls[H[0]], 1, 'no second look for an account with history');
  assert.equal(credits[H[0]], '0', 'the 0.001 XNO is spent on this call');
});

test('a 5 s old send that is its account\'s second block is still held: two looks, 402, "retry in a minute", nothing credited', async () => {
  await ready;
  const r = await get('/v1/echo?msg=hi', H[1]);
  assert.equal(r.status, 402, JSON.stringify(r.body));
  assert.match(JSON.stringify(r.body), /retry in a minute/);
  assert.match(JSON.stringify(r.body), /first three blocks/);
  assert.equal(historyCalls[H[1]], 2);
  assert.equal(credits[H[1]], undefined);
});

test('a fee send right after it refuses the hash whatever the height', async () => {
  await ready;
  const r = await get('/v1/echo?msg=hi', H[2]);
  assert.equal(r.status, 402, JSON.stringify(r.body));
  assert.doesNotMatch(JSON.stringify(r.body), /retry in a minute/);
  assert.equal(credits[H[2]], undefined);
});

test('no height in the node\'s answer, or a height one below the bar: held', async () => {
  await ready;
  for (const h of [H[3], H[4]]) {
    const r = await get('/v1/echo?msg=hi', h);
    assert.equal(r.status, 402, h + ' ' + JSON.stringify(r.body));
    assert.match(JSON.stringify(r.body), /retry in a minute/);
    assert.equal(credits[h], undefined);
  }
});

test('a send at the bar (height 4) is served at once', async () => {
  await ready;
  const r = await get('/v1/echo?msg=hi', H[5]);
  assert.equal(r.status, 200, JSON.stringify(r.body));
});

test('unchanged: a short account whose send is over a minute old is served', async () => {
  await ready;
  const r = await get('/v1/echo?msg=hi', H[6]);
  assert.equal(r.status, 200, JSON.stringify(r.body));
});
