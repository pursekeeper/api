// The seventh draft of the Nano `exact` scheme (gist comment 6544207, 2026-12-20 22:30Z), one paying client followed
// request by request through the RELEASED packages: @x402/core 2.34.0 and @x402nano/exact 1.2.0.
// No key, no node, no payment. Same stand-in facilitator and same row() as sixth.cjs (the seventh draft does not change
// the facilitator's rules). The chain is pretend and each row scripts its state. Flow: `authorization` in every row.
// What is new here: Scenario 5 now reads "MUST proceed to Settlement and let Scenario 2 decide", and Scenario 4's retry
// is bounded. Under `authorization` the core runs the resource handler BETWEEN /verify and /settle, so the rows count
// handler runs as well as deliveries, and every served payment is presented again more than once.
// Run: node seventh.cjs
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

// ---- The sixth draft's server (kept for the rows that look at the record before the handler), in three hooks of the released core.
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


// ---- The seventh draft to the letter. Before /verify. Scenario 4: on `settlement_pending` from /verify, verify again
// (at most TRIES calls), then act on the answer it has. Scenario 5: on `error_block_already_confirmed` from /verify, go
// on to Settlement; the hook does NOT look at the served record, because the text leaves that to Scenario 2.
const scenario45HookSeventh = (served, f) => async ctx => {
  let v, n = 0;
  do { v = await f.verify(ctx.paymentPayload, ctx.requirements); n++; }
  while (v && v.isValid === false && v.invalidReason === 'settlement_pending' && n < TRIES);
  if (v && v.isValid === false && v.invalidReason === 'error_block_already_confirmed') return { skip: true, result: vok() };
  return { skip: true, result: v };
};

(async () => {
  const ver = n => JSON.parse(require('fs').readFileSync(require('path').join(__dirname, 'node_modules', n, 'package.json'), 'utf8')).version;
  console.log('@x402/core', ver('@x402/core'), '| @x402nano/exact', ver('@x402nano/exact'), '| flow: authorization in every row | facilitator: a stand-in applying the seventh draft\'s rules | retry bound in the hooks:', TRIES, 'calls');
  console.log('=== the seventh draft to the letter: Scenario 4 retries (bounded), Scenario 5 goes on to Settlement without a look at the record, Scenario 2 decides');
  const s7 = { verify: scenario45HookSeventh, settle: scenario2Hook, record: scenario1Hook };
  await row('Y1  the poll runs out; the client presents again; the block confirms while the server is retrying; then two more presentations', { state: 'absent', poll: 'unconfirmed' }, [null, { during: { 2: 'confirmed' } }, null, null], s7);
  await row('Y2  the poll runs out; the block is still unconfirmed when the retry ends; it confirms later; then two more presentations', { state: 'absent', poll: 'unconfirmed' }, [null, null, 'confirmed', null, null], s7);
  await row('Y3  an ordinary payment that confirms inside the poll, presented again three times', { state: 'absent', poll: 'confirmed' }, [null, null, null, null], s7);
  await row('Y4  the poll runs out; while the server is retrying the block loses to another block with the same previous; presented once more', { state: 'absent', poll: 'unconfirmed' }, [null, { during: { 2: 'lost' } }, null], s7);
  await row('Y5  the poll runs out; while the server is retrying the node stops having the block; the second broadcast confirms; then two more presentations', { state: 'absent', poll: 'unconfirmed' }, [null, { during: { 2: 'absent' }, poll: 'confirmed' }, null, null], s7);
  await row('Y6  the poll runs out; the block confirms before the core\'s second /settle call; presented again twice', { state: 'absent', poll: 'unconfirmed', second: 'confirmed' }, [null, null, null], s7);
  console.log('=== the same server with one addition: before a Scenario 5 request goes on, the hook looks at the served record (hash computed from the block) and refuses a served hash there');
  const s7r = { verify: scenario45Hook, settle: scenario2Hook, record: scenario1Hook, hashFrom: 'block' };
  await row('Y7  as Y3', { state: 'absent', poll: 'confirmed' }, [null, null, null, null], s7r);
  await row('Y8  as Y2', { state: 'absent', poll: 'unconfirmed' }, [null, null, 'confirmed', null, null], s7r);
  await row('Y9  as Y1', { state: 'absent', poll: 'unconfirmed' }, [null, { during: { 2: 'confirmed' } }, null, null], s7r);
  console.log('=== stock packages, no hook, for comparison');
  await row('Y10 as Y3', { state: 'absent', poll: 'confirmed' }, [null, null, null, null]);
})().catch(e => { console.error('FATAL', e); process.exit(1); });
