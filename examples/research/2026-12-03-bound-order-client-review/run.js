// Loopback harness for pursekeeper/api#145 (head ff73315). No node, no funds, a throwaway seed (all zeros, as in the
// PR's own test). Three runs of the PR's client against a mock that keeps state the way a node does: account_info
// answers the representative of the account's newest block.
'use strict';
const http = require('node:http');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { createHash, randomBytes } = require('node:crypto');
const N = require(path.join(process.argv[2], 'node_modules', 'nanocurrency'));
const CLIENT = path.join(process.argv[2], 'examples', 'client-x402.js');
const SEED = '0'.repeat(64);
const PAY_TO = N.deriveAddress(N.derivePublicKey(N.deriveSecretKey(SEED, 1)), { useNanoPrefix: true });
const WALLET_REP = N.deriveAddress(N.derivePublicKey(N.deriveSecretKey(SEED, 2)), { useNanoPrefix: true });
const AMOUNT = (10n ** 24n).toString();
const ORDER_ID = 'ord_' + 'A1b2C3d4E5f6G7h8I9j0K1';
const b64 = o => Buffer.from(JSON.stringify(o)).toString('base64');
const unb64 = s => JSON.parse(Buffer.from(s, 'base64').toString('utf8'));
const hashOf = b => N.hashBlock({ account: b.account, previous: b.previous, representative: b.representative, balance: b.balance, link: b.link }).toUpperCase();
const orderRep = (orderId, payTo, amount) => N.deriveAddress(createHash('sha256').update(`xno-binding/v1/rep|${orderId}|${payTo}|${amount}`).digest('hex'), { useNanoPrefix: true });

// firstAnswers: what the seller says to the first, second, ... presentation of a bound payment before it serves.
function mock(firstAnswers = []) {
  const s = { frontier: randomBytes(32).toString('hex').toUpperCase(), balance: (10n ** 27n).toString(), rep: WALLET_REP, chain: new Set(), paid: [], processed: [] };
  s.chain.add(s.frontier);
  const land = block => { const h = hashOf(block); if (s.chain.has(h)) return h; s.chain.add(h); s.frontier = h; s.balance = block.balance; s.rep = block.representative; return h; };
  const server = http.createServer((req, res) => {
    const u = new URL(req.url, 'http://x');
    const json = (code, body, headers = {}) => { res.writeHead(code, { 'content-type': 'application/json', ...headers }); res.end(JSON.stringify(body)); };
    let raw = ''; req.on('data', d => { raw += d; });
    req.on('end', () => {
      if (u.pathname === '/v1/account_info') return json(200, { found: true, frontier: s.frontier, balance_raw: s.balance, representative: s.rep, block_count: s.chain.size });
      if (u.pathname === '/v1/work') return json(200, { work: 'fedcba9876543210' });
      if (u.pathname === '/v1/process') { const { block } = JSON.parse(raw); const h = land(block); s.processed.push(h); return json(200, { ok: true, hash: h }); }
      if (u.pathname === '/v1/verify') { const h = String(u.searchParams.get('hash')).toUpperCase(); return s.chain.has(h) ? json(200, { hash: h, found: true, confirmed: true, successor: null }) : json(404, { hash: h, found: false }); }
      const bound = u.pathname === '/bound';
      if (!bound && u.pathname !== '/plain') return json(404, { error: 'no such endpoint' });
      const sig = req.headers['payment-signature'];
      if (!sig) {
        const pr = { x402Version: 2, resource: { url: 'http://127.0.0.1' + u.pathname }, accepts: [{ scheme: 'exact', network: 'nano:mainnet', asset: 'XNO', amount: AMOUNT, payTo: PAY_TO, maxTimeoutSeconds: 60, extra: bound ? { binding: 'xno-binding/v1/rep', orderId: ORDER_ID } : { workOptional: true } }] };
        return json(402, { x402: pr }, { 'payment-required': b64(pr) });
      }
      const p = unb64(sig); s.paid.push({ path: u.pathname, keys: Object.keys(p.payload), representative: p.payload.block.representative, at: Date.now() });
      if (bound && firstAnswers.length) return json(402, { error: firstAnswers.shift() });
      const h = land(p.payload.block);
      return json(200, { served: true, hash: h }, { 'payment-response': b64({ success: true, transaction: h, network: 'nano:mainnet' }) });
    });
  });
  return new Promise(resolve => server.listen(0, '127.0.0.1', () => resolve({ s, origin: 'http://127.0.0.1:' + server.address().port, close: () => new Promise(r => { server.closeAllConnections(); server.close(r); }) })));
}
function run(origin, p, dir) {
  return new Promise(resolve => {
    const child = spawn(process.execPath, [CLIENT, origin + p], { env: { PATH: process.env.PATH, NANO_SEED: SEED, API: origin, NANO_MAX_PAY: '0.001', NANO_LOCK_DIR: dir, NANO_PENDING_DIR: dir } });
    let out = '', err = '';
    child.stdout.on('data', d => { out += d; }); child.stderr.on('data', d => { err += d; });
    child.on('close', code => resolve({ code, out, err }));
  });
}
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'pr145-'));
const last = (err, n = 3) => err.trim().split('\n').slice(-n).map(l => '      | ' + l.slice(0, 300)).join('\n');

(async () => {
  const commitment = orderRep(ORDER_ID, PAY_TO, AMOUNT);
  console.log('wallet representative before  ', WALLET_REP);
  console.log('order commitment account      ', commitment);

  console.log('\nRUN A: a bound call, then an ordinary call from the same wallet');
  let m = await mock(); let dir = tmp();
  let r1 = await run(m.origin, '/bound', dir); let r2 = await run(m.origin, '/plain', dir); await m.close();
  console.log('  bound call: exit', r1.code, ' block representative', m.s.paid[0].representative);
  console.log('  plain call: exit', r2.code, ' block representative', m.s.paid[1].representative, ' payload keys', m.s.paid[1].keys.join(','));
  console.log('  plain call names the wallet representative:', m.s.paid[1].representative === WALLET_REP, '| names the order commitment of the earlier call:', m.s.paid[1].representative === commitment);

  for (const [name, sentence] of [
    ['RUN B: the seller\'s node has not seen the block at the first presentation', 'the Nano node does not know this block (Block not found)'],
    ['RUN C: the seller\'s node has the block, not confirmed, at the first presentation', 'The Nano block is not confirmed yet. Present it again once it is.'],
  ]) {
    console.log('\n' + name + '\n  first answer: 402 {"error": ' + JSON.stringify(sentence) + '}, every later answer: 200');
    m = await mock([sentence]); dir = tmp();
    const r = await run(m.origin, '/bound', dir);
    console.log('  exit', r.code, ' presentations', m.s.paid.length, ' published', m.s.processed.length, ' stdout', JSON.stringify(r.out.trim().slice(0, 120)));
    console.log(last(r.err, 2));
    if (r.code !== 0) {   // the same command again, as a caller that reads only the exit code would do
      const again = await run(m.origin, '/bound', dir);
      console.log('  the same command again: exit', again.code, ' presentations in total', m.s.paid.length, ' published in total', m.s.processed.length);
      console.log(last(again.err, 1));
    }
    await m.close();
  }
})();
