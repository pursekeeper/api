// node --test  (run from api/). The stock client examples/client-x402.js paying a bound order (xno-binding/v1/rep): the
// 402's accepts entry carries extra.binding and extra.orderId, and the send must name as its representative the account
// whose public key is SHA-256("xno-binding/v1/rep|" + orderId + "|" + payTo + "|" + amount). A mock seller, work source
// and /v1/process on loopback (no node, no funds, a throwaway seed) check: (1) the signed block names that account, is
// published before the seller sees it, and the payment carries payload {block, orderId, blockHash}; (2) an unknown
// binding and (3) a malformed orderId are refused with exit 4, nothing signed, nothing published, nothing sent; (4) an
// entry with no binding is paid as before: the wallet's own representative, payload {block} only, nothing published;
// (5) the record of unresolved payments keeps the orderId, and the same call is refused after a restart while the
// earlier bound block may be on the chain; (6) a bound payment's order account is not the representative of a later
// unbound payment, and NANO_REPRESENTATIVE names it outright; (7) the client waits, bounded, for its node to know a
// published bound block before presenting it, and re-presents the same block when the seller's node does not know it
// yet. The mock node answers account_info with the representative of the account's newest block, as a node does.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { createHash, randomBytes } = require('node:crypto');
const N = require('nanocurrency');

const CLIENT = path.join(__dirname, '..', 'examples', 'client-x402.js');
const SEED = '0'.repeat(64);   // throwaway: never funded, never opened on the chain
const PAY_TO = N.deriveAddress(N.derivePublicKey(N.deriveSecretKey(SEED, 1)), { useNanoPrefix: true });
const WALLET_REP = N.deriveAddress(N.derivePublicKey(N.deriveSecretKey(SEED, 2)), { useNanoPrefix: true });
const AMOUNT = (10n ** 24n).toString();   // 0.000001 XNO in raw (10^30 raw = 1 XNO)
const ORDER_ID = 'ord_' + 'A1b2C3d4E5f6G7h8I9j0K1';
const WORK = 'fedcba9876543210';
const b64 = o => Buffer.from(JSON.stringify(o)).toString('base64');
const unb64 = s => JSON.parse(Buffer.from(s, 'base64').toString('utf8'));
const randomHash = () => randomBytes(32).toString('hex').toUpperCase();

// Computed here independently of the client, from the standard's text.
const orderRep = (orderId, payTo, amount) =>
  N.deriveAddress(createHash('sha256').update(`xno-binding/v1/rep|${orderId}|${payTo}|${amount}`).digest('hex'), { useNanoPrefix: true });

function mock(extra) {
  const state = { frontier: randomHash(), balance: (10n ** 27n).toString(), rep: WALLET_REP, probes: 0, paid: [], processed: [], workCalls: 0, chain: new Set(), events: [], firstAnswers: [], hideFromVerify: 0 };
  state.chain.add(state.frontier);
  const hashOf = b => N.hashBlock({ account: b.account, previous: b.previous, representative: b.representative, balance: b.balance, link: b.link }).toUpperCase();
  const land = block => { const h = hashOf(block); if (!state.chain.has(h)) { state.chain.add(h); state.frontier = h; state.balance = block.balance; state.rep = block.representative; } return h; };
  const server = http.createServer((req, res) => {
    const u = new URL(req.url, 'http://x');
    const json = (code, body, headers = {}) => { res.writeHead(code, { 'content-type': 'application/json', ...headers }); res.end(JSON.stringify(body)); };
    let raw = ''; req.on('data', d => { raw += d; });
    req.on('end', () => {
      if (u.pathname === '/v1/account_info') return json(200, { found: true, frontier: state.frontier, balance_raw: state.balance, representative: state.rep, block_count: state.chain.size });
      if (u.pathname === '/v1/work') { state.workCalls++; return json(200, { work: WORK }); }
      if (u.pathname === '/v1/process') {
        const { block } = JSON.parse(raw);
        const hash = N.hashBlock({ account: block.account, previous: block.previous, representative: block.representative, balance: block.balance, link: block.link });
        state.processed.push({ hash, order: state.paid.length });
        land(block); state.events.push('process');
        return json(200, { ok: true, hash });
      }
      if (u.pathname === '/v1/verify') {
        const h = String(u.searchParams.get('hash')).toUpperCase(); state.events.push('verify');
        if (state.hideFromVerify > 0) { state.hideFromVerify--; return json(404, { hash: h, found: false }); }
        return state.chain.has(h) ? json(200, { hash: h, found: true, confirmed: true, successor: null }) : json(404, { hash: h, found: false });
      }
      if (u.pathname !== '/buy') return json(404, { error: 'no such endpoint' });
      const sig = req.headers['payment-signature'];
      if (!sig) {
        state.probes++;
        const pr = { x402Version: 2, resource: { url: 'http://127.0.0.1/buy' }, accepts: [{ scheme: 'exact', network: 'nano:mainnet', asset: 'XNO', amount: AMOUNT, payTo: PAY_TO, maxTimeoutSeconds: 60, extra: { workOptional: true, ...opts.extra } }] };
        return json(402, { x402: pr }, { 'payment-required': b64(pr) });
      }
      const p = unb64(sig); state.paid.push(p); state.events.push('present');
      const block = p.payload.block;
      const hash = N.hashBlock({ account: block.account, previous: block.previous, representative: block.representative, balance: block.balance, link: block.link });
      if (!N.verifyBlock({ hash, signature: block.signature, publicKey: N.derivePublicKey(block.account) })) return json(402, { error: 'bad signature' });
      if (state.firstAnswers.length) return json(402, { error: state.firstAnswers.shift() });
      land(block);
      if (!(opts.serve)) return json(402, { error: 'seller is down for this test' });
      return json(200, { served: true, hash }, { 'payment-response': b64({ success: true, transaction: hash, network: 'nano:mainnet' }) });
    });
  });
  const opts = { serve: true, extra };
  return new Promise(resolve => server.listen(0, '127.0.0.1', () => resolve({ state, opts, origin: 'http://127.0.0.1:' + server.address().port, close: () => new Promise(r => { server.closeAllConnections(); server.close(r); }) })));
}

function run(origin, dir, env = {}) {
  return new Promise(resolve => {
    const child = spawn(process.execPath, [CLIENT, origin + '/buy'], { env: { PATH: process.env.PATH, NANO_SEED: SEED, API: origin, NANO_MAX_PAY: '0.001', NANO_LOCK_DIR: dir, NANO_PENDING_DIR: dir, ...env } });
    let out = '', err = '';
    child.stdout.on('data', d => { out += d; }); child.stderr.on('data', d => { err += d; });
    child.on('close', code => resolve({ code, out, err }));
  });
}
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'client-binding-'));

test('bound order: the send names the order representative, is published first, and the payment carries orderId and blockHash', async () => {
  const m = await mock({ binding: 'xno-binding/v1/rep', orderId: ORDER_ID });
  const r = await run(m.origin, tmp());
  await m.close();
  assert.equal(r.code, 0, r.err);
  assert.equal(m.state.paid.length, 1);
  const p = m.state.paid[0];
  const rep = orderRep(ORDER_ID, PAY_TO, AMOUNT);
  assert.equal(p.payload.block.representative, rep);
  assert.notEqual(rep, WALLET_REP);
  assert.equal(p.payload.orderId, ORDER_ID);
  const b = p.payload.block;
  assert.equal(p.payload.blockHash, N.hashBlock({ account: b.account, previous: b.previous, representative: b.representative, balance: b.balance, link: b.link }));
  assert.equal(b.work, WORK, 'a bound block carries real work even when the seller offers to compute it');
  assert.equal(m.state.workCalls, 1);
  assert.deepEqual(m.state.processed, [{ hash: p.payload.blockHash, order: 0 }], 'published once, before the paid request');
  assert.equal((10n ** 27n) - BigInt(b.balance), BigInt(AMOUNT), 'sends exactly the quoted amount');
});

test('bound order through NANO_RPC: the block is published with the node\'s own process action', async () => {
  const m = await mock({ binding: 'xno-binding/v1/rep', orderId: ORDER_ID });
  const rpcCalls = [];
  const node = http.createServer((req, res) => {
    let raw = ''; req.on('data', d => { raw += d; });
    req.on('end', () => {
      const body = JSON.parse(raw); rpcCalls.push(body);
      res.writeHead(200, { 'content-type': 'application/json' });
      if (body.action === 'account_info') return res.end(JSON.stringify({ frontier: m.state.frontier, balance: m.state.balance, representative: WALLET_REP }));
      if (body.action === 'block_info') return res.end(JSON.stringify({ block_account: 'nano_x', confirmed: 'true', successor: '0'.repeat(64) }));
      const b = body.block;
      res.end(JSON.stringify({ hash: N.hashBlock({ account: b.account, previous: b.previous, representative: b.representative, balance: b.balance, link: b.link }) }));
    });
  });
  await new Promise(r => node.listen(0, '127.0.0.1', r));
  const r = await run(m.origin, tmp(), { NANO_RPC: 'http://127.0.0.1:' + node.address().port });
  await m.close(); await new Promise(r2 => node.close(r2));
  assert.equal(r.code, 0, r.err);
  const proc = rpcCalls.filter(c => c.action === 'process');
  assert.equal(proc.length, 1);
  assert.equal(proc[0].subtype, 'send'); assert.equal(proc[0].json_block, 'true');
  assert.equal(proc[0].block.representative, orderRep(ORDER_ID, PAY_TO, AMOUNT));
  assert.equal(m.state.processed.length, 0, 'not also sent to the API');
});

for (const [name, extra, why] of [
  ['an unknown binding', { binding: 'xno-binding/v2/memo', orderId: ORDER_ID }, /is not xno-binding\/v1\/rep/],
  ['a binding with no orderId', { binding: 'xno-binding/v1/rep' }, /orderId undefined is not 22-128/],
  ['an orderId that is too short', { binding: 'xno-binding/v1/rep', orderId: 'short_id' }, /is not 22-128/],
  ['an orderId with a separator in it', { binding: 'xno-binding/v1/rep', orderId: 'ord|' + 'x'.repeat(30) }, /is not 22-128/],
]) {
  test(`${name}: exit 4, nothing signed, published or sent`, async () => {
    const m = await mock(extra);
    const r = await run(m.origin, tmp());
    await m.close();
    assert.equal(r.code, 4, r.err);
    assert.match(r.err, why);
    assert.doesNotMatch(r.err, /signed block/);
    assert.equal(m.state.paid.length, 0); assert.equal(m.state.processed.length, 0); assert.equal(m.state.workCalls, 0);
  });
}

test('no binding: paid as before (wallet representative, payload {block}, nothing published, seller computes the work)', async () => {
  const m = await mock({});
  const r = await run(m.origin, tmp());
  await m.close();
  assert.equal(r.code, 0, r.err);
  const p = m.state.paid[0];
  assert.equal(p.payload.block.representative, WALLET_REP);
  assert.deepEqual(Object.keys(p.payload), ['block']);
  assert.equal(p.payload.block.work, '0');
  assert.equal(m.state.processed.length, 0); assert.equal(m.state.workCalls, 0);
});

test('a bound payment that was not served stays on record with its orderId, and the same call is refused after a restart', async () => {
  const m = await mock({ binding: 'xno-binding/v1/rep', orderId: ORDER_ID });
  m.opts.serve = false;   // the block lands, the seller answers 402: the call was paid for and not served
  const dir = tmp();
  const first = await run(m.origin, dir);
  assert.equal(first.code, 1, first.err);
  const acct = N.deriveAddress(N.derivePublicKey(N.deriveSecretKey(SEED, 0)), { useNanoPrefix: true });
  const rec = JSON.parse(fs.readFileSync(path.join(dir, 'pending-' + acct + '.json'), 'utf8'));
  const entries = Array.isArray(rec) ? rec : rec.entries;
  assert.equal(entries.length, 1); assert.equal(entries[0].order_id, ORDER_ID);
  const second = await run(m.origin, dir);   // a new process: the restart
  await m.close();
  assert.equal(second.code, 7, second.err);
  assert.equal(m.state.paid.length, 1, 'nothing presented the second time');
  assert.equal(m.state.processed.length, 1, 'nothing published the second time');
});

test('a bound payment, then an unbound one from the same wallet: the unbound block names the wallet representative, not the order account', async () => {
  const m = await mock({ binding: 'xno-binding/v1/rep', orderId: ORDER_ID });
  const dir = tmp();
  const bound = await run(m.origin, dir);
  m.opts.extra = {};   // the same seller now quotes an ordinary call
  const plain = await run(m.origin, dir);
  await m.close();
  assert.equal(bound.code, 0, bound.err); assert.equal(plain.code, 0, plain.err);
  assert.equal(m.state.paid[0].payload.block.representative, orderRep(ORDER_ID, PAY_TO, AMOUNT));
  assert.equal(m.state.paid[1].payload.block.representative, WALLET_REP, 'the order account carried into the next payment');
  assert.deepEqual(Object.keys(m.state.paid[1].payload), ['block']);
  assert.match(plain.err, /is the order account of an earlier bound payment; this block names/);
  assert.equal(m.state.rep, WALLET_REP, 'the account votes with the wallet representative again');
});

test('NANO_REPRESENTATIVE names the representative of an unbound block; an invalid one is refused before signing', async () => {
  const chosen = N.deriveAddress(N.derivePublicKey(N.deriveSecretKey(SEED, 3)), { useNanoPrefix: true });
  let m = await mock({});
  const r = await run(m.origin, tmp(), { NANO_REPRESENTATIVE: chosen });
  await m.close();
  assert.equal(r.code, 0, r.err);
  assert.equal(m.state.paid[0].payload.block.representative, chosen);
  m = await mock({});
  const bad = await run(m.origin, tmp(), { NANO_REPRESENTATIVE: 'nano_not_an_address' });
  await m.close();
  assert.equal(bad.code, 2, bad.err);
  assert.doesNotMatch(bad.err, /signed block/);
  assert.equal(m.state.paid.length, 0);
});

test('the seller\'s node does not know the bound block at the first presentation: the same block is presented again and served, nothing paid twice', async () => {
  const m = await mock({ binding: 'xno-binding/v1/rep', orderId: ORDER_ID });
  m.state.firstAnswers.push('the Nano node does not know this block (Block not found)');
  const r = await run(m.origin, tmp());
  await m.close();
  assert.equal(r.code, 0, r.err);
  assert.equal(m.state.paid.length, 2, 'presented twice');
  assert.equal(m.state.paid[0].payload.blockHash, m.state.paid[1].payload.blockHash, 'the same block both times');
  assert.equal(m.state.processed.length, 1, 'published once');
  assert.equal((10n ** 27n) - BigInt(m.state.balance), BigInt(AMOUNT), 'paid once');
  assert.match(r.err, /not yet known to the seller's node; re-presenting the same payment/);
});

test('after publishing a bound block the client waits for its node to know it before presenting, and the wait is bounded', async () => {
  let m = await mock({ binding: 'xno-binding/v1/rep', orderId: ORDER_ID });
  m.state.hideFromVerify = 2;   // the node learns of the block on the third read
  let r = await run(m.origin, tmp());
  await m.close();
  assert.equal(r.code, 0, r.err);
  assert.deepEqual(m.state.events.slice(0, 5), ['process', 'verify', 'verify', 'verify', 'present']);
  assert.match(r.err, /confirmed on the node; presenting it/);

  m = await mock({ binding: 'xno-binding/v1/rep', orderId: ORDER_ID });
  m.state.hideFromVerify = 1000;   // never
  const t0 = Date.now();
  r = await run(m.origin, tmp(), { NANO_BOUND_WAIT_MS: '1200' });
  await m.close();
  assert.equal(r.code, 0, r.err);
  assert.ok(Date.now() - t0 < 10000, 'bounded by NANO_BOUND_WAIT_MS');
  assert.match(r.err, /not yet on the node after 1200 ms \(NANO_BOUND_WAIT_MS\); presenting it anyway/);
  assert.equal(m.state.paid.length, 1); assert.equal(m.state.processed.length, 1);
});
