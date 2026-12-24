// A question from the scheme's author on 2026-12-23 about Scenario 2 of the ninth draft of the Nano `exact` scheme
// (gist comment 6545658): the released middleware withholds the resource whenever /settle answers success:false, so
// should a confirmed, unserved block be answered as Scenario 1 (success:true) instead? This file follows one paying
// client request by request through the RELEASED packages, @x402/core 2.34.0 and @x402nano/exact 1.2.0, against a
// stand-in facilitator with a switch for WHO keeps the record that turns "already confirmed" into one success:
//   record 'none'  the ninth draft as written: a confirmed block is always success:false, error_block_already_confirmed
//   record 'any'   the facilitator remembers each hash it has answered success for; any other confirmed block that
//                  pays these requirements is answered success:true once
//   record 'own'   the same, but only for blocks this facilitator broadcast itself
//   atVerify       whether /verify also answers isValid:true for such a block (otherwise /verify is the ninth draft's)
// No key, no node, no payment. The chain is pretend and each row scripts its state. Flow: `authorization` in every
// row (the only one package 1.2.0 declares). My reading of the text, not anyone's released facilitator.
// Run: node tenth.cjs
const { x402ResourceServer, x402HTTPResourceServer } = require('@x402/core/server');
const { ExactNanoScheme } = require('@x402nano/exact/server');

const HASH = '0DF7EC8E0955E2A242E3C68B36CBDD639FBB56914AF63AE87295F17D30D9C9D4';
const PAYER = 'nano_3qgmh14nwztqw4wmcdzy4xpqeejey68chx6nciczwn9abji7ihhum9qtpmdr';
const PAYTO = 'nano_3ah94brzdm3e5nzzpstzcyxgkddt3ydgzi4478jshawrh7gtof5sb8twxqxt';
const TRIES = 3; // Scenario 4's retry, bounded here at three calls with no wait between them; the draft states no bound
const b64 = o => Buffer.from(JSON.stringify(o)).toString('base64');
const unb64 = s => JSON.parse(Buffer.from(s, 'base64').toString('utf8'));
const vfail = reason => ({ isValid: false, invalidReason: reason, payer: PAYER });
const vok = () => ({ isValid: true, payer: PAYER });
const sfail = (reason, tx) => ({ success: false, errorReason: reason, payer: PAYER, transaction: tx, network: 'nano:mainnet' });
const sok = () => ({ success: true, payer: PAYER, transaction: HASH, network: 'nano:mainnet' });

// The pretend chain. state: 'absent' | 'unconfirmed' | 'confirmed' | 'lost'. poll: what a broadcast's poll ends on.
// second: the state when the row's second /settle call arrives (the released core calls /settle a second time at
// once after `settlement_pending` with a hash).
function facilitator(chain, mode) {
  const calls = { verify: 0, settle: 0, process: 0 };
  let own = new Set(), reported = new Set();
  const base = () => chain.state === 'confirmed' ? 'error_block_already_confirmed' : chain.state === 'unconfirmed' ? 'settlement_pending'
    : chain.state === 'lost' ? 'error_previous_not_frontier' : null;
  const once = () => mode.record !== 'none' && !reported.has(HASH) && (mode.record === 'any' || own.has(HASH));
  return { calls, forget: () => { own = new Set(); reported = new Set(); },
    verify: async () => { calls.verify++; const r = base();
      if (r === 'error_block_already_confirmed' && mode.atVerify && once()) return vok();
      return r ? vfail(r) : vok(); },
    settle: async () => { calls.settle++;
      if (calls.settle === 2 && chain.second) chain.state = chain.second;
      const r = base();
      if (r === 'error_block_already_confirmed' && once()) { reported.add(HASH); return sok(); }   // the revision: Scenario 1, once
      if (r) return sfail(r, r === 'settlement_pending' || r === 'error_block_already_confirmed' ? HASH : '');
      calls.process++; own.add(HASH); chain.state = chain.poll;
      if (chain.state === 'confirmed') { reported.add(HASH); return sok(); }
      return sfail('settlement_pending', HASH);
    },
    getSupported: async () => ({ kinds: [{ x402Version: 2, scheme: 'exact', network: 'nano:mainnet' }], extensions: [], signers: {} }) };
}
const adapter = header => ({ getHeader: n => (/^payment-signature$/i.test(n) ? header : undefined), getMethod: () => 'GET', getPath: () => '/r',
  getUrl: () => 'https://example.com/r', getAcceptHeader: () => 'application/json', getUserAgent: () => 'test' });

// ---- A server that follows the ninth draft, in three hooks of the released core.
// Before /verify. Scenario 4: on `settlement_pending` from /verify, verify again (at most TRIES calls). Scenario 5: on
// `error_block_already_confirmed` from /verify, let the request through only if the record shows the hash unserved.
// A Verification Response carries no hash, so `hashFrom` says where the server gets it: 'settle' asks /settle, whose
// answer (Scenario 2) has it; 'block' stands for a server that computes it from the block itself.
const scenario45Hook = (served, f, hashFrom) => async ctx => {
  let v, n = 0;
  do { v = await f.verify(ctx.paymentPayload, ctx.requirements); n++; }
  while (v && v.isValid === false && v.invalidReason === 'settlement_pending' && n < TRIES);
  if (v && v.isValid === false && v.invalidReason === 'error_block_already_confirmed') {
    let hash = HASH;
    if (hashFrom === 'settle') { const r = await f.settle(ctx.paymentPayload, ctx.requirements); hash = r && r.errorReason === 'error_block_already_confirmed' ? r.transaction : null; }
    if (hash && !served.has(hash)) { return { skip: true, result: vok() }; }
  }
  return { skip: true, result: v };
};
// After a failed /settle. Scenario 2: deliver once on `error_block_already_confirmed` with an unserved hash, and record.
// Scenario 3: `settlement_pending` is left as it is (MUST NOT deliver).
const scenario2Hook = served => async ctx => { const r = ctx && ctx.result;
  if (r && r.errorReason === 'error_block_already_confirmed' && r.transaction && !served.has(r.transaction)) { served.add(r.transaction); return { recovered: true, result: sok() }; } };
// After a successful /settle. Scenario 1: record the hash.
const scenario1Hook = served => async ctx => { const r = ctx && ctx.result; if (r && r.success && r.transaction) served.add(r.transaction); };

// One row = one payload, several requests. Each entry of `requests` is null (leave the chain as it is), a state (set
// before the request), or 'FORGET' (the party holding the record restarts with an empty one before the request).
// opts.thirdParty: the block was confirmed on the chain before the row starts and the presenter is not its payer.
async function row(label, chain, requests, mode, hooks = {}, opts = {}) {
  let served = new Set(); const f = facilitator(chain, mode);
  const core = new x402ResourceServer(f).register('nano:mainnet', new ExactNanoScheme());
  const servedRef = { has: h => served.has(h), add: h => served.add(h) };
  if (hooks.settle) core.onSettleFailure(hooks.settle(servedRef, f));
  if (hooks.verify) core.onBeforeVerify(hooks.verify(servedRef, f, 'block'));
  if (hooks.record) core.onAfterSettle(hooks.record(servedRef, f));
  const accepts = { scheme: 'exact', network: 'nano:mainnet', payTo: PAYTO, price: { amount: '1000000000000000000000000000', asset: 'XNO' }, maxTimeoutSeconds: 120 };
  const http = new x402HTTPResourceServer(core, { 'GET /r': { accepts, description: 'd', mimeType: 'application/json' } });
  await http.initialize();
  const first = await http.processHTTPRequest({ adapter: adapter(undefined), path: '/r', method: 'GET' });
  const required = unb64(first.response.headers['PAYMENT-REQUIRED']);
  const header = b64({ x402Version: 2, resource: required.resource, accepted: required.accepts[0], payload: { block: { type: 'state' } } });
  console.log(label);
  let handlerRuns = 0, deliveries = 0;
  for (let i = 0; i < requests.length; i++) {
    const q = requests[i]; let note = '';
    if (q === 'FORGET') { f.forget(); served = new Set(); note = ' (record lost before this request)'; }
    else if (typeof q === 'string') chain.state = q;
    const before = { ...f.calls }, stateIn = chain.state;
    const res = await http.processHTTPRequest({ adapter: adapter(header), path: '/r', method: 'GET', paymentHeader: header });
    const show = h => { const ps = h && h['PAYMENT-RESPONSE'] ? unb64(h['PAYMENT-RESPONSE']) : null, pr = h && h['PAYMENT-REQUIRED'] ? unb64(h['PAYMENT-REQUIRED']) : null;
      return ps ? 'PAYMENT-RESPONSE errorReason "' + ps.errorReason + '"' : 'PAYMENT-REQUIRED error "' + (pr && pr.error) + '"'; };
    let out;
    if (res.type === 'payment-error') out = res.response.status + ' before the handler; ' + show(res.response.headers);
    else if (res.type === 'payment-verified') {
      handlerRuns++;
      const s = await http.processSettlement(res.paymentPayload, res.paymentRequirements, res.declaredExtensions, { request: { adapter: adapter(header), path: '/r', method: 'GET' }, responseBody: Buffer.from('{}') });
      if (s.success) { deliveries++; out = '200, resource delivered'; }
      else out = (s.response ? s.response.status : '?') + ', the handler ran and its response is withheld; ' + show(s.response && s.response.headers);
    } else out = res.type;
    console.log('   request', i + 1, '| block when it arrives:', stateIn.padEnd(11), '| /verify', f.calls.verify - before.verify, '/settle', f.calls.settle - before.settle, 'broadcast', f.calls.process - before.process, '| block after:', chain.state.padEnd(11), '|', out + note);
  }
  const end = opts.thirdParty ? (deliveries ? 'SERVED ' + deliveries + ' TIME' + (deliveries > 1 ? 'S' : '') + ' ON A BLOCK THE PRESENTER DID NOT PAY' : 'a block the presenter did not pay: not served')
    : chain.state === 'confirmed' ? (deliveries > 1 ? 'PAID ONCE, SERVED ' + deliveries + ' TIMES' : deliveries ? 'paid and served' : 'PAID, NOT SERVED') : (deliveries ? 'SERVED, NOT PAID' : 'not paid, not served');
  console.log('   end: block', chain.state + ';', 'deliveries', deliveries + ';', 'handler runs', handlerRuns + ';', end);
}

(async () => {
  const ver = n => JSON.parse(require('fs').readFileSync(require('path').join(__dirname, 'node_modules', n, 'package.json'), 'utf8')).version;
  console.log('@x402/core', ver('@x402/core'), '| @x402nano/exact', ver('@x402nano/exact'), '| flow: authorization in every row | facilitator: a stand-in with a switch for who keeps the record | retry bound in the hooks:', TRIES, 'calls');
  const late = () => ({ state: 'absent', poll: 'unconfirmed' }), quick = () => ({ state: 'absent', poll: 'unconfirmed', second: 'confirmed' }), plain = () => ({ state: 'absent', poll: 'confirmed' });
  const LATE = [null, null, 'confirmed', null], hooks = { verify: scenario45Hook, settle: scenario2Hook, record: scenario1Hook };
  const A = 'LATE: the poll runs out; presented again while unconfirmed; again once confirmed; then once more', B = 'QUICK: the poll runs out; the block confirms before the core\'s own second /settle call; presented again', C = 'PLAIN: confirms inside the poll; presented again';
  console.log('=== 1. the ninth draft as written, released packages, no hook');
  let m = { record: 'none' };
  await row('Z1  ' + A, late(), LATE, m);
  await row('Z2  ' + B, quick(), [null, null], m);
  console.log('=== 2. the record at the Resource Server: three hooks (before /verify, after a failed /settle, after a good /settle); the facilitator is the ninth draft\'s');
  await row('Z3  ' + A, late(), LATE, m, hooks);
  await row('Z4  ' + B, quick(), [null, null], m, hooks);
  await row('Z5  LATE, then the Resource Server loses its record, then presented again', late(), [null, null, 'confirmed', 'FORGET'], m, hooks);
  await row('Z6  a confirmed send to payTo of the right amount, copied from the chain and presented twice by someone else', { state: 'confirmed' }, [null, null], m, hooks, { thirdParty: true });
  console.log('=== 3. the record at the Facilitator, any confirmed block, success once at /settle only (/verify unchanged); released packages, no hook');
  m = { record: 'any', atVerify: false };
  await row('Z7  ' + A, late(), LATE, m);
  await row('Z8  ' + B, quick(), [null, null], m);
  console.log('=== 4. the same, and /verify also passes such a block; released packages, no hook');
  m = { record: 'any', atVerify: true };
  await row('Z9  ' + A, late(), LATE, m);
  await row('Z10 ' + B, quick(), [null, null], m);
  await row('Z11 ' + C, plain(), [null, null], m);
  await row('Z12 LATE, then the Facilitator loses its record, then presented again', late(), [null, null, 'confirmed', 'FORGET'], m);
  await row('Z13 a confirmed send to payTo of the right amount, copied from the chain and presented twice by someone else', { state: 'confirmed' }, [null, null], m, {}, { thirdParty: true });
  console.log('=== 5. the record at the Facilitator, only blocks it broadcast itself, at /verify and /settle; released packages, no hook');
  m = { record: 'own', atVerify: true };
  await row('Z14 ' + A, late(), LATE, m);
  await row('Z15 ' + B, quick(), [null, null], m);
  await row('Z16 ' + C, plain(), [null, null], m);
  await row('Z17 LATE, then the Facilitator loses its record, then presented again', late(), [null, null, 'confirmed', 'FORGET'], m);
  await row('Z18 the poll runs out; the Facilitator loses its record; the block confirms; presented again', late(), [null, 'FORGET', 'confirmed'], m);
  await row('Z19 a confirmed send to payTo of the right amount, copied from the chain and presented twice by someone else', { state: 'confirmed' }, [null, null], m, {}, { thirdParty: true });
})().catch(e => { console.error('FATAL', e); process.exit(1); });
