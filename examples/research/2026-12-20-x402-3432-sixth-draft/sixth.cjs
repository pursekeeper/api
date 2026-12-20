// The sixth draft of the Nano `exact` scheme (gist comment 6543242, 2026-12-20 00:23Z), one paying client followed
// request by request through the RELEASED packages: @x402/core 2.34.0 and @x402nano/exact 1.2.0.
// No key, no node, no payment. The facilitator below is the same stand-in as in fifth.cjs (the sixth draft does not
// change the facilitator's rules): Previous Confirmation as check 10 of Verification; /settle re-verifies, then
// broadcasts, then polls; the poll running out answers `settlement_pending` with the hash. The chain is pretend and
// each row scripts its state. It is my reading of the text, not anyone's released facilitator. Checks 1 to 9 pass in
// every row. Flow: `authorization` (the default, and the only one package 1.2.0 declares) in every row.
// What is new here: a server that does what the sixth draft's Scenario 4 and Scenario 5 say, built from the hooks the
// released core has, and every payment it serves is presented AGAIN in the same row.
// Run: node sixth.cjs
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

// The pretend chain. state: 'absent' (the node has no such block and the account's frontier is the block's `previous`)
// | 'unconfirmed' | 'confirmed' | 'lost' (another block with the same `previous` was confirmed; this one is gone and
// the frontier is the other block). poll: what the first poll ends on. second: the state when the core's second /settle
// call arrives (it comes at once). chain.during = { k: state }: the state changes just before the k-th /verify call of
// the current request, which is how a row moves the chain while a server is retrying.
function draftFacilitator(chain) {
  const calls = { verify: 0, settle: 0, process: 0 };
  let inRequest = 0;
  const verification = () =>
    chain.state === 'confirmed' ? 'error_block_already_confirmed'   // check 10, block found, confirmed
    : chain.state === 'unconfirmed' ? 'settlement_pending'           // check 10, block found, not confirmed
    : chain.state === 'lost' ? 'error_previous_not_frontier'         // check 10 finds nothing; check 12: the frontier is the other block
    : null;                                                          // 'absent': every check passes
  return { calls, newRequest: () => { inRequest = 0; },
    verify: async () => { calls.verify++; inRequest++;
      if (chain.during && chain.during[inRequest]) chain.state = chain.during[inRequest];
      const r = verification(); return r ? vfail(r) : vok(); },
    settle: async () => { calls.settle++;
      if (calls.settle === 2 && chain.second) chain.state = chain.second;
      const r = verification();                                      // Broadcast Step: "re-verify against the full set"
      if (r) return sfail(r, r === 'settlement_pending' || r === 'error_block_already_confirmed' ? HASH : '');
      calls.process++; chain.state = chain.poll;                     // broadcast, then the poll; chain.poll is how it ends
      return chain.state === 'confirmed' ? sok() : sfail('settlement_pending', HASH);
    },
    getSupported: async () => ({ kinds: [{ x402Version: 2, scheme: 'exact', network: 'nano:mainnet' }], extensions: [], signers: {} }) };
}
const adapter = header => ({ getHeader: n => (/^payment-signature$/i.test(n) ? header : undefined), getMethod: () => 'GET', getPath: () => '/r',
  getUrl: () => 'https://example.com/r', getAcceptHeader: () => 'application/json', getUserAgent: () => 'test' });

// ---- A server that follows the sixth draft, in three hooks of the released core.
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
    if (hash && !served.has(hash)) { if (hashFrom === 'block') passedUnderScenario5.add(JSON.stringify(ctx.paymentPayload)); return { skip: true, result: vok() }; }
  }
  return { skip: true, result: v };
};
// Scenario 5 read as "deliver on the Verification Response itself", inside the core's own flow: the hook before
// /verify (hashFrom 'block') marks the payload it let through, and a hook before /settle answers in /settle's place
// for a marked payload, recording the hash. No /settle call is made for that request.
let passedUnderScenario5 = new Set();
const scenario5SkipSettleHook = served => async ctx => { const key = JSON.stringify(ctx.paymentPayload);
  if (passedUnderScenario5.has(key)) { passedUnderScenario5.delete(key); if (!served.has(HASH)) { served.add(HASH); return { skip: true, result: sok() }; } } };
// After a failed /settle. Scenario 2: deliver once on `error_block_already_confirmed` with an unserved hash, and record.
// Scenario 3: `settlement_pending` is left as it is (MUST NOT deliver).
const scenario2Hook = served => async ctx => { const r = ctx && ctx.result;
  if (r && r.errorReason === 'error_block_already_confirmed' && r.transaction && !served.has(r.transaction)) { served.add(r.transaction); return { recovered: true, result: sok() }; } };
// After a successful /settle. Scenario 1: record the hash.
const scenario1Hook = served => async ctx => { const r = ctx && ctx.result; if (r && r.success && r.transaction) served.add(r.transaction); };

// ---- Scenario 5 read as "deliver on the Verification Response itself", with no /settle call: the only place the
// released core lets a server do that is a hook at the HTTP layer that grants access. It needs the hash from the block.
const scenario5GrantHook = (served, f, core) => async (ctx, routeConfig) => {
  const h = ctx.adapter.getHeader('payment-signature'); if (!h) return;
  let payload; try { payload = unb64(h); } catch (e) { return; }
  const reqs = await core.buildPaymentRequirementsFromOptions([routeConfig.accepts], ctx);
  const match = core.findMatchingRequirements(reqs, payload); if (!match) return;
  let v, n = 0;
  do { v = await f.verify(payload, match); n++; } while (v && v.isValid === false && v.invalidReason === 'settlement_pending' && n < TRIES);
  if (v && v.isValid === false && v.invalidReason === 'error_block_already_confirmed' && !served.has(HASH)) { served.add(HASH); return { grantAccess: true }; }
};

// One row = one client, one payload, several requests. Each entry of `requests` is null (leave the chain as it is), a
// state (set before the request), or { before, during: { k: state }, poll: how a broadcast in this request ends }.
async function row(label, chain, requests, hooks = {}) {
  const served = new Set(), f = draftFacilitator(chain);
  const core = new x402ResourceServer(f).register('nano:mainnet', new ExactNanoScheme());
  if (hooks.settle) core.onSettleFailure(hooks.settle(served, f));
  if (hooks.verify) core.onBeforeVerify(hooks.verify(served, f, hooks.hashFrom));
  if (hooks.record) core.onAfterSettle(hooks.record(served, f));
  if (hooks.beforeSettle) core.onBeforeSettle(hooks.beforeSettle(served, f));
  passedUnderScenario5 = new Set();
  const accepts = { scheme: 'exact', network: 'nano:mainnet', payTo: PAYTO, price: { amount: '1000000000000000000000000000', asset: 'XNO' }, maxTimeoutSeconds: 120 };
  const http = new x402HTTPResourceServer(core, { 'GET /r': { accepts, description: 'd', mimeType: 'application/json' } });
  if (hooks.request) http.onProtectedRequest(hooks.request(served, f, core));
  await http.initialize();
  const first = await http.processHTTPRequest({ adapter: adapter(undefined), path: '/r', method: 'GET' });
  const required = unb64(first.response.headers['PAYMENT-REQUIRED']);
  const header = b64({ x402Version: 2, resource: required.resource, accepted: required.accepts[0], payload: { block: { type: 'state' } } });
  console.log(label);
  let handlerRuns = 0, deliveries = 0;
  for (let i = 0; i < requests.length; i++) {
    const q = requests[i]; chain.during = null;
    if (typeof q === 'string') chain.state = q;
    else if (q) { if (q.before) chain.state = q.before; chain.during = q.during || null; if (q.poll) chain.poll = q.poll; }
    f.newRequest();
    const before = { ...f.calls }, stateIn = chain.state;
    const res = await http.processHTTPRequest({ adapter: adapter(header), path: '/r', method: 'GET', paymentHeader: header });
    const show = h => { const ps = h && h['PAYMENT-RESPONSE'] ? unb64(h['PAYMENT-RESPONSE']) : null, pr = h && h['PAYMENT-REQUIRED'] ? unb64(h['PAYMENT-REQUIRED']) : null;
      return ps ? 'PAYMENT-RESPONSE errorReason "' + ps.errorReason + '", invalidReason ' + JSON.stringify(ps.invalidReason) + ', transaction ' + (ps.transaction ? 'present' : 'absent')
        : 'PAYMENT-REQUIRED error "' + (pr && pr.error) + '"; PAYMENT-RESPONSE header absent'; };
    let out;
    if (res.type === 'payment-error') out = res.response.status + ' before the handler; ' + show(res.response.headers);
    else if (res.type === 'no-payment-required') { handlerRuns++; deliveries++; out = '200, access granted by the hook, resource delivered, PAYMENT-RESPONSE header absent'; }
    else if (res.type === 'payment-verified') {
      handlerRuns++;
      const s = await http.processSettlement(res.paymentPayload, res.paymentRequirements, res.declaredExtensions, { request: { adapter: adapter(header), path: '/r', method: 'GET' }, responseBody: Buffer.from('{}') });
      if (s.success) { deliveries++; out = '200, resource delivered, PAYMENT-RESPONSE header ' + (s.headers && s.headers['PAYMENT-RESPONSE'] ? 'present' : 'absent'); }
      else out = (s.response ? s.response.status : '?') + ', the handler ran and its response is withheld; ' + show(s.response && s.response.headers);
    } else out = res.type;
    console.log('   request', i + 1, '| block when it arrives:', stateIn.padEnd(11), '| /verify', f.calls.verify - before.verify, '/settle', f.calls.settle - before.settle, 'broadcast', f.calls.process - before.process, '| block after:', chain.state.padEnd(11), '|', out);
  }
  console.log('   end: block', chain.state + ';', 'deliveries', deliveries + ';', 'handler runs', handlerRuns + ';', chain.state === 'confirmed' ? (deliveries > 1 ? 'PAID ONCE, SERVED ' + deliveries + ' TIMES' : deliveries ? 'paid and served' : 'PAID, NOT SERVED') : (deliveries ? 'SERVED, NOT PAID' : 'not paid, not served'));
}

(async () => {
  const ver = n => JSON.parse(require('fs').readFileSync(require('path').join(__dirname, 'node_modules', n, 'package.json'), 'utf8')).version;
  console.log('@x402/core', ver('@x402/core'), '| @x402nano/exact', ver('@x402nano/exact'), '| flow: authorization in every row | facilitator: a stand-in applying the sixth draft\'s rules | retry bound in the hooks:', TRIES, 'calls');
  console.log('=== stock packages, no hook: where a client sees `settlement_pending` (line 272)');
  await row('X1  the poll runs out; the client presents the same payload again while the block is unconfirmed, and again once it is confirmed', { state: 'absent', poll: 'unconfirmed' }, [null, null, 'confirmed']);
  console.log('=== a server that follows Scenarios 1 to 5, hash for Scenario 5 taken from /settle');
  const s6 = { verify: scenario45Hook, settle: scenario2Hook, record: scenario1Hook, hashFrom: 'settle' };
  await row('X2  the poll runs out; the client presents again; the block confirms while the server is retrying; then a third presentation', { state: 'absent', poll: 'unconfirmed' }, [null, { during: { 2: 'confirmed' } }, null], s6);
  await row('X3  the poll runs out; the block is still unconfirmed when the retry ends; it confirms later; then a fourth presentation', { state: 'absent', poll: 'unconfirmed' }, [null, null, 'confirmed', null], s6);
  await row('X4  the poll runs out; while the server is retrying the block loses to another block with the same previous', { state: 'absent', poll: 'unconfirmed' }, [null, { during: { 2: 'lost' } }, null], s6);
  await row('X5  the poll runs out; while the server is retrying the node stops having the block (frontier back at previous); the second broadcast confirms; then a third presentation', { state: 'absent', poll: 'unconfirmed' }, [null, { during: { 2: 'absent' }, poll: 'confirmed' }, null], s6);
  await row('X6  an ordinary payment that confirms inside the poll, presented again', { state: 'absent', poll: 'confirmed' }, [null, null], s6);
  await row('X7  the poll runs out; the block confirms before the core\'s second /settle call; presented again', { state: 'absent', poll: 'unconfirmed', second: 'confirmed' }, [null, null], s6);
  console.log('=== the same server, hash for Scenario 5 computed from the block (no /settle call inside the hook)');
  const s6b = { verify: scenario45Hook, settle: scenario2Hook, record: scenario1Hook, hashFrom: 'block' };
  await row('X8  as X3', { state: 'absent', poll: 'unconfirmed' }, [null, null, 'confirmed', null], s6b);
  await row('X9  as X6', { state: 'absent', poll: 'confirmed' }, [null, null], s6b);
  console.log('=== Scenario 5 read as delivery on the Verification Response itself, way one: a hook before /settle that answers in its place for a request let through under Scenario 5');
  const skip = { verify: scenario45Hook, beforeSettle: scenario5SkipSettleHook, settle: scenario2Hook, record: scenario1Hook, hashFrom: 'block' };
  await row('X10 as X3', { state: 'absent', poll: 'unconfirmed' }, [null, null, 'confirmed', null], skip);
  await row('X11 as X6', { state: 'absent', poll: 'confirmed' }, [null, null], skip);
  await row('X12 as X7', { state: 'absent', poll: 'unconfirmed', second: 'confirmed' }, [null, null], skip);
  await row('X13 as X5', { state: 'absent', poll: 'unconfirmed' }, [null, { during: { 2: 'absent' }, poll: 'confirmed' }, null], skip);
  console.log('=== the same without the Scenario 2 hook (after a failed /settle)');
  const skipNo2 = { verify: scenario45Hook, beforeSettle: scenario5SkipSettleHook, record: scenario1Hook, hashFrom: 'block' };
  await row('X14 as X3', { state: 'absent', poll: 'unconfirmed' }, [null, null, 'confirmed', null], skipNo2);
  await row('X15 as X7, with a third presentation', { state: 'absent', poll: 'unconfirmed', second: 'confirmed' }, [null, null, null], skipNo2);
  console.log('=== the Scenario 4 and 5 hook and the Scenario 1 hook, with nothing at /settle (no Scenario 2 hook, no hook before /settle)');
  const only5 = { verify: scenario45Hook, record: scenario1Hook, hashFrom: 'block' };
  await row('X16 as X3', { state: 'absent', poll: 'unconfirmed' }, [null, null, 'confirmed', null], only5);
  console.log('=== Scenario 5 read as delivery on the Verification Response itself, way two: an HTTP-layer hook that grants access, with the Scenario 1 hook');
  const grant = { request: scenario5GrantHook, record: scenario1Hook };
  await row('X17 as X3', { state: 'absent', poll: 'unconfirmed' }, [null, null, 'confirmed', null], grant);
  await row('X18 as X6', { state: 'absent', poll: 'confirmed' }, [null, null], grant);
  await row('X19 as X7', { state: 'absent', poll: 'unconfirmed', second: 'confirmed' }, [null, null, null], grant);
})().catch(e => { console.error('FATAL', e); process.exit(1); });
