// node --test (run from api/). The facilitator's documented code for a PaymentPayload that fails the x402 v2 schema is
// invalid_block (check 2 of the table in its docs: "paymentPayload matches the x402 v2 PaymentPayload schema  invalid_block").
// Since ad48aa9 (2026-10-18) the failing field's path is appended to the reason, and codeFor() then matched that path against
// the later patterns: a schema failure on accepted.network/scheme/asset answered requirements_mismatch and one on
// accepted.payTo invalid_payto, while the same failure on accepted.amount, accepted itself or resource.* stayed invalid_block.
// The code a client branches on depended on which field name the zod issue happened to carry.
'use strict';
require('./guard-data');
process.env.BROADCAST_FILE = require('node:path').join(require('node:os').tmpdir(), 'pk-broadcast-schema-' + process.pid + '.json');
const { test } = require('node:test');
const assert = require('node:assert/strict');
const f = require('../facilitator');

const PAY_TO = 'nano_1xug1q5t7nxoj3ywwzokiea9jz8fq8qfgzp8pbyfr3co3e5xgj755uofu8ue';
const REQ = { scheme: 'exact', network: 'nano:mainnet', asset: 'XNO', payTo: PAY_TO, amount: (10n ** 27n).toString(), maxTimeoutSeconds: 5 };
const block = { type: 'state', account: PAY_TO, previous: '0'.repeat(64), representative: PAY_TO, balance: '1', link: '0'.repeat(64), signature: '0'.repeat(128), work: '0'.repeat(16) };
const deps = { rpc: async b => { throw new Error('the node must not be asked about a payload that fails the schema (' + b.action + ')'); } };

for (const field of ['network', 'scheme', 'asset', 'payTo', 'amount']) {
  test(`verify: accepted.${field} missing fails the PaymentPayload schema -> invalid_block, as documented`, async () => {
    const accepted = { ...REQ }; delete accepted[field];
    const r = await f.verifyRequest({ x402Version: 2, paymentPayload: { x402Version: 2, accepted, payload: { block } }, paymentRequirements: REQ }, deps);
    assert.equal(r.isValid, false);
    assert.match(r.invalidMessage, /does not match x402 v2 PaymentPayload schema/);
    assert.equal(r.invalidReason, 'invalid_block', r.invalidMessage);
  });
}

// 2026-12-17: the refusal text kept per pay-to address (private stats file) must never hold a signature or a hash:
// a signature beside public chain state is a spendable block. refusalText() is the only way text reaches that record.
test('refusalText: hex runs of 32 or more characters are replaced by their length, the rest is kept and cut at 240', () => {
  const sig = 'AB'.repeat(64), hash = 'c0ffee'.repeat(11).slice(0, 64);
  const t = f.refusalText('block.signature ' + sig + ' does not match; previous ' + hash + ' work 0123456789abcdef\nnext line');
  assert.equal(t, 'block.signature <hex 128> does not match; previous <hex 64> work 0123456789abcdef next line');
  assert.ok(!/[0-9a-fA-F]{32,}/.test(t));
  assert.equal(f.refusalText('x'.repeat(500)).length, 240);
  assert.equal(f.refusalText(undefined), '');
  assert.equal(f.refusalText('payload does not match x402 v2 PaymentPayload schema (accepted.network: Required)'), 'payload does not match x402 v2 PaymentPayload schema (accepted.network: Required)');
});

// 2026-12-17: the block's own schema failure names its first failing field, and the code stays invalid_block whichever
// field that is (signature, work and link each have a later pattern of their own in the code table).
const SEND = { type: 'state', account: PAY_TO, previous: 'A'.repeat(64), representative: PAY_TO, balance: '1', link: 'B'.repeat(64), signature: 'C'.repeat(128), work: '0'.repeat(16) };
const BLOCK_FAULTS = [
  ['signature missing', (({ signature, ...b }) => b)(SEND), /\(block\.signature: /],
  ['signature too short', { ...SEND, signature: 'AB' }, /\(block\.signature: /],
  ['link is an address', { ...SEND, link: PAY_TO }, /\(block\.link: /],
  ['balance is a number', { ...SEND, balance: 1 }, /\(block\.balance: /],
  ['type is send', { ...SEND, type: 'send' }, /\(block\.type: /],
  ['an extra key, subtype, inside the block', { ...SEND, subtype: 'send' }, /\(block: .*subtype/],
  ['the block sent as a JSON string', JSON.stringify(SEND), /\(block: /],
];
for (const [name, blk, re] of BLOCK_FAULTS) {
  test(`verify: block schema failure (${name}) -> invalid_block, and the text names what failed`, async () => {
    const r = await f.verifyRequest({ x402Version: 2, paymentPayload: { x402Version: 2, accepted: REQ, payload: { block: blk } }, paymentRequirements: REQ }, deps);
    assert.equal(r.isValid, false);
    assert.equal(r.invalidReason, 'invalid_block', r.invalidMessage);
    assert.match(r.invalidMessage, /^payload\.block is not a Nano state block/);
    assert.match(r.invalidMessage, re);
    assert.ok(!/[0-9a-fA-F]{32,}/.test(r.invalidMessage), 'no value from the block in the text: ' + r.invalidMessage);
  });
}
