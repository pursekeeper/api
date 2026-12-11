// node --test  (run from api/). The helpers behind examples/client-x402.js's bound orders (xno-binding/v1/rep). They
// use Node built-ins only and the client exports them before it loads nanocurrency, so these run without node_modules.
// (1) A bound payment's order account never becomes the representative of a later unbound payment (pursekeeper's
// review of #145, run A). (2) After the
// client publishes a bound block it waits, bounded, for its node to know the block; and a seller's "block not found"
// for a bound block re-presents the same payment instead of ending the call unserved (run B). No network, no keys.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
// Required (not run), the client hands over these helpers before it loads nanocurrency (the guard at its top).
const { readRepRecord, writeRepRecord, chooseRepresentative, waitUntilSeen, rePresentReason } = require('../examples/client-x402.js');
const KEEP_ORDER_REPS = 256;

// Placeholders of the right shape; the helpers compare strings and never decode an address.
const WALLET_REP = 'nano_1dzcca9ycmtx3q79mocmu95zdduxptp3gp5fqkmb1ownscpweggzah8cb4rb';
const ORDER_A = 'nano_1ibatfcr5tmmegwddjejc79xfpw5ywtd779qyfk6b3pc881ctyfckn6fzmsm';
const ORDER_B = 'nano_33q9dassq66es6mcay83n5kypqgpzjikr9bkc9ope9xch1borfphgehj4ozj';
const CHOSEN = 'nano_3rrf6cus8pye6o1kzi5n6wwjof8bjb7ff4xcgesi3njxid6x64pms6onw1f9';
const tmpFile = () => path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'bound-rep-')), 'representative-x.json');

// The node reports the representative of the account's newest block; this walks the same sequence the client does.
function pay(state, orderRep, envRep = '') {
  const choice = chooseRepresentative({ frontierRep: state.frontierRep, orderRep, record: readRepRecord(state.file), envRep });
  if (choice.fault) return choice;
  if (choice.write) writeRepRecord(state.file, choice.write);
  state.frontierRep = choice.representative;   // the block lands; it is now the newest
  return choice;
}

test('run A: a bound payment, then an unbound one: the unbound block names the wallet representative again', () => {
  const s = { frontierRep: WALLET_REP, file: tmpFile() };
  assert.equal(pay(s, ORDER_A).representative, ORDER_A);
  const plain = pay(s, null);
  assert.equal(plain.representative, WALLET_REP, 'the order account must not carry into the next payment');
  assert.equal(plain.restored, true);
  assert.equal(pay(s, null).representative, WALLET_REP, 'and stays the wallet\'s after that');
});

test('two bound payments in a row, then an unbound one: the wallet representative, not either order account', () => {
  const s = { frontierRep: WALLET_REP, file: tmpFile() };
  assert.equal(pay(s, ORDER_A).representative, ORDER_A);
  assert.equal(pay(s, ORDER_B).representative, ORDER_B);
  const rec = readRepRecord(s.file);
  assert.equal(rec.own, WALLET_REP, 'the record keeps the wallet\'s own, not the first order account');
  assert.deepEqual(rec.order_reps, [ORDER_A, ORDER_B]);
  assert.equal(pay(s, null).representative, WALLET_REP);
});

test('with no bound payment the representative is the node\'s answer as before, and nothing is written', () => {
  const s = { frontierRep: WALLET_REP, file: tmpFile() };
  const c = pay(s, null);
  assert.equal(c.representative, WALLET_REP); assert.equal(c.write, null); assert.equal(c.restored, false);
  assert.equal(readRepRecord(s.file), null);
  assert.equal(chooseRepresentative({ frontierRep: undefined, orderRep: null, record: null, envRep: '' }).representative, undefined, 'passed through unchanged');
});

test('NANO_REPRESENTATIVE names the representative of every unbound block, and becomes the one restored after a bound payment', () => {
  const s = { frontierRep: WALLET_REP, file: tmpFile() };
  assert.equal(pay(s, null, CHOSEN).representative, CHOSEN);
  assert.equal(pay(s, ORDER_A, CHOSEN).representative, ORDER_A, 'a bound block still names its order account');
  assert.equal(readRepRecord(s.file).own, CHOSEN);
  assert.equal(pay(s, null).representative, CHOSEN, 'restored from the record without the variable');
});

test('an order account on the account with no own representative on record is refused, not copied', () => {
  const c = chooseRepresentative({ frontierRep: ORDER_A, orderRep: null, record: { own: null, order_reps: [ORDER_A] }, envRep: '' });
  assert.match(c.fault, /Set NANO_REPRESENTATIVE/);
  assert.equal(chooseRepresentative({ frontierRep: ORDER_A, orderRep: null, record: { own: null, order_reps: [ORDER_A] }, envRep: CHOSEN }).representative, CHOSEN);
});

test('the record: a damaged file throws (never read as empty), xrb_ compares as nano_, and the order list is capped', () => {
  const f = tmpFile();
  fs.writeFileSync(f, '{"own": 3}');
  assert.throws(() => readRepRecord(f), /not a \{own, order_reps\} record/);
  const c = chooseRepresentative({ frontierRep: ORDER_A.replace(/^nano_/, 'xrb_'), orderRep: null, record: { own: WALLET_REP, order_reps: [ORDER_A] }, envRep: '' });
  assert.equal(c.representative, WALLET_REP);
  const many = Array.from({ length: KEEP_ORDER_REPS }, (_, i) => 'nano_' + String(i).padStart(60, '1'));
  const b = chooseRepresentative({ frontierRep: WALLET_REP, orderRep: ORDER_B, record: { own: WALLET_REP, order_reps: many }, envRep: '' });
  assert.equal(b.write.order_reps.length, KEEP_ORDER_REPS);
  assert.equal(b.write.order_reps.at(-1), ORDER_B);
  writeRepRecord(f, b.write);
  assert.equal((fs.statSync(f).mode & 0o777), 0o600);
});

// A clock the test moves, so the waits take no real time.
function clock() { let t = 0; return { now: () => t, sleep: async ms => { t += ms; } }; }

test('run B, before presenting: the client waits until its node has the block confirmed, and no longer', async () => {
  const c = clock(); const asked = [];
  const answers = [{ found: false }, null, { found: true, confirmed: false }, { found: true, confirmed: true }];
  const seen = await waitUntilSeen(async h => { asked.push(h); return answers.shift(); }, 'AB', { budgetMs: 10000, intervalMs: 500, ...c });
  assert.equal(seen, 'confirmed');
  assert.equal(asked.length, 4); assert.equal(c.now(), 1500);
});

test('the wait is bounded: a node that never has the block costs at most the budget, then the block is presented anyway', async () => {
  const c = clock(); let n = 0;
  assert.equal(await waitUntilSeen(async () => { n++; return { found: false }; }, 'AB', { budgetMs: 10000, intervalMs: 500, ...c }), 'unseen');
  assert.ok(c.now() <= 10000, 'waited ' + c.now()); assert.equal(n, 21);
  const c2 = clock();
  assert.equal(await waitUntilSeen(async () => { throw new Error('down'); }, 'AB', { budgetMs: 2000, intervalMs: 500, ...c2 }), 'unknown');
  assert.equal(await waitUntilSeen(async () => ({ found: true, confirmed: false }), 'AB', { budgetMs: 0, ...clock() }), 'seen');
});

test('run B, after presenting: "block not found" from the seller re-presents a bound payment; an unbound one is unchanged', () => {
  const notFound = 'the Nano node does not know this block (Block not found)';
  assert.equal(rePresentReason(notFound, true), 'unseen');
  assert.equal(rePresentReason('Block not found', true), 'unseen');
  assert.equal(rePresentReason(notFound, false), null, 'an unbound block may never have been broadcast: unchanged, stop and read its fate');
  assert.equal(rePresentReason('The Nano block is not confirmed yet. Present it again once it is.', true), 'unconfirmed');
  assert.equal(rePresentReason('payment broadcast, not confirmed', false), 'unconfirmed');
  assert.equal(rePresentReason('seller is down for this test', true), null);
  assert.equal(rePresentReason('Account not found', true), null, 'an account, not the block');
  assert.equal(rePresentReason(undefined, true), null);
});
