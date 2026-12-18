// The fifth draft of the Nano `exact` scheme (gist comment 6541691, 2026-12-18 22:35Z), one paying client followed
// request by request through the RELEASED packages: @x402/core 2.34.0 and @x402nano/exact 1.2.0.
// No key, no node, no payment. The facilitator below is a stand-in: about twenty lines that apply the draft's own
// rules (Previous Confirmation as check 10 of Verification; /settle re-verifies, then broadcasts, then polls; the
// poll running out answers `settlement_pending` with the hash) to a pretend chain whose state each row scripts.
// It is my reading of the text, not anyone's released facilitator. Checks 1 to 9 pass in every row.
// Flow: `authorization` (the default, and the only one package 1.2.0 declares) in every row.
// Run: node fifth.cjs
const { x402ResourceServer, x402HTTPResourceServer } = require('@x402/core/server');
const { ExactNanoScheme } = require('@x402nano/exact/server');

const HASH = '0DF7EC8E0955E2A242E3C68B36CBDD639FBB56914AF63AE87295F17D30D9C9D4';
const PAYER = 'nano_3qgmh14nwztqw4wmcdzy4xpqeejey68chx6nciczwn9abji7ihhum9qtpmdr';
const PAYTO = 'nano_3ah94brzdm3e5nzzpstzcyxgkddt3ydgzi4478jshawrh7gtof5sb8twxqxt';
const b64 = o => Buffer.from(JSON.stringify(o)).toString('base64');
const unb64 = s => JSON.parse(Buffer.from(s, 'base64').toString('utf8'));
const vfail = reason => ({ isValid: false, invalidReason: reason, payer: PAYER });
const vok = () => ({ isValid: true, payer: PAYER });
const sfail = (reason, tx) => ({ success: false, errorReason: reason, payer: PAYER, transaction: tx, network: 'nano:mainnet' });
const sok = () => ({ success: true, payer: PAYER, transaction: HASH, network: 'nano:mainnet' });

// The pretend chain. state: 'absent' (never broadcast) | 'unconfirmed' | 'confirmed' | 'lost' (another block with the
// same `previous` was confirmed, so this one is gone and the account's frontier is the other block).
// poll: what the first poll ends on. second: the state when the core's second /settle call arrives (it comes at once).
function fifthDraftFacilitator(chain) {
  const calls = { verify: 0, settle: 0, process: 0 };
  const verification = () =>
    chain.state === 'confirmed' ? 'error_block_already_confirmed'   // check 10, block found, confirmed
    : chain.state === 'unconfirmed' ? 'settlement_pending'           // check 10, block found, not confirmed
    : chain.state === 'lost' ? 'error_previous_not_frontier'         // check 10 finds nothing; check 12: the frontier is the other block
    : null;                                                          // 'absent': every check passes
  return { calls,
    verify: async () => { calls.verify++; const r = verification(); return r ? vfail(r) : vok(); },
    settle: async () => { calls.settle++;
      if (calls.settle === 2 && chain.second) chain.state = chain.second;
      const r = verification();                                      // Broadcast Step: "re-verify against the full set"
      if (r) return sfail(r, r === 'settlement_pending' || r === 'error_block_already_confirmed' ? HASH : '');
      calls.process++; chain.state = chain.poll;                     // broadcast, then the poll; chain.poll is how it ends
      return chain.state === 'confirmed' ? sok() : sfail('settlement_pending', HASH); // the timeout sentence: no other answer is stated
    },
    getSupported: async () => ({ kinds: [{ x402Version: 2, scheme: 'exact', network: 'nano:mainnet' }], extensions: [], signers: {} }) };
}
const adapter = header => ({ getHeader: n => (/^payment-signature$/i.test(n) ? header : undefined), getMethod: () => 'GET', getPath: () => '/r',
  getUrl: () => 'https://example.com/r', getAcceptHeader: () => 'application/json', getUserAgent: () => 'test' });

// The hook pair of the fourth-draft reading (rows U11 to U13 there), unchanged:
// after a failed /settle, deliver once on `error_block_already_confirmed` by a served record;
// before /verify, ask /verify, and only on `error_block_already_confirmed` ask /settle for the hash and let an unserved one through.
const settleHook = served => async ctx => { const r = ctx && ctx.result;
  if (r && r.errorReason === 'error_block_already_confirmed' && r.transaction && !served.has(r.transaction)) { served.add(r.transaction); return { recovered: true, result: sok() }; } };
const verifyHook = (served, f) => async ctx => {
  const v = await f.verify(ctx.paymentPayload, ctx.requirements);
  if (v && v.isValid === false && v.invalidReason === 'error_block_already_confirmed') {
    const r = await f.settle(ctx.paymentPayload, ctx.requirements);
    if (r && r.success === false && r.errorReason === 'error_block_already_confirmed' && r.transaction && !served.has(r.transaction)) return { skip: true, result: vok() };
  }
  return { skip: true, result: v };
};
// The other route of the fourth-draft reading (rows U8 to U10 there), unchanged: a hook before /verify at the HTTP layer
// that grants access on an unserved `error_block_already_confirmed`.
const requestHook = (served, f, core) => async (ctx, routeConfig) => {
  const h = ctx.adapter.getHeader('payment-signature'); if (!h) return;
  let payload; try { payload = unb64(h); } catch (e) { return; }
  const reqs = await core.buildPaymentRequirementsFromOptions([routeConfig.accepts], ctx);
  const match = core.findMatchingRequirements(reqs, payload); if (!match) return;
  const v = await f.verify(payload, match);
  if (!v || v.isValid !== false || v.invalidReason !== 'error_block_already_confirmed') return;
  const r = await f.settle(payload, match);
  if (r && r.success === false && r.errorReason === 'error_block_already_confirmed' && r.transaction && !served.has(r.transaction)) { served.add(r.transaction); return { grantAccess: true }; }
};
// The third hook, missing from what I published on 18 December: after every SUCCESSFUL /settle, record the hash
// (Scenario 1's "MUST record the send block's hash as served at the moment of delivery").
const recordHook = served => async ctx => { const r = ctx && ctx.result; if (r && r.success && r.transaction) served.add(r.transaction); };
// A server that reads Scenario 3's new sentence as leave to deliver: on `settlement_pending` with a hash it delivers and records.
const deliverOnPendingHook = served => async ctx => { const r = ctx && ctx.result;
  if (r && (r.errorReason === 'settlement_pending' || r.errorReason === 'error_block_already_confirmed') && r.transaction && !served.has(r.transaction)) { served.add(r.transaction); return { recovered: true, result: sok() }; } };

// One row = one client, one payload, several requests. `requests` lists the chain state before each LATER request
// (null = leave it as it is).
async function row(label, chain, requests, hooks = {}) {
  const served = new Set(), f = fifthDraftFacilitator(chain);
  const core = new x402ResourceServer(f).register('nano:mainnet', new ExactNanoScheme());
  if (hooks.settle) core.onSettleFailure(hooks.settle(served, f));
  if (hooks.verify) core.onBeforeVerify(hooks.verify(served, f));
  if (hooks.record) core.onAfterSettle(hooks.record(served, f));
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
    if (requests[i]) chain.state = requests[i];
    const before = { ...f.calls }, stateIn = chain.state;
    const res = await http.processHTTPRequest({ adapter: adapter(header), path: '/r', method: 'GET', paymentHeader: header });
    const show = h => { const ps = h && h['PAYMENT-RESPONSE'] ? unb64(h['PAYMENT-RESPONSE']) : null, pr = h && h['PAYMENT-REQUIRED'] ? unb64(h['PAYMENT-REQUIRED']) : null;
      return ps ? 'PAYMENT-RESPONSE errorReason "' + ps.errorReason + '", transaction ' + (ps.transaction ? 'present' : 'absent') : 'PAYMENT-REQUIRED error "' + (pr && pr.error) + '"'; };
    let out;
    if (res.type === 'payment-error') out = res.response.status + ' before the handler; ' + show(res.response.headers);
    else if (res.type === 'no-payment-required') { handlerRuns++; deliveries++; out = '200, access granted by the hook, resource delivered, PAYMENT-RESPONSE header absent'; }
    else if (res.type === 'payment-verified') {
      handlerRuns++;
      const s = await http.processSettlement(res.paymentPayload, res.paymentRequirements, res.declaredExtensions, { request: { adapter: adapter(header), path: '/r', method: 'GET' }, responseBody: Buffer.from('{}') });
      if (s.success) { deliveries++; out = '200, resource delivered, PAYMENT-RESPONSE header ' + (s.headers && s.headers['PAYMENT-RESPONSE'] ? 'present' : 'absent'); }
      else out = (s.response ? s.response.status : '?') + ', the handler ran and its response is withheld; ' + show(s.response && s.response.headers);
    } else out = res.type;
    console.log('   request', i + 1, '| block when it arrives:', stateIn.padEnd(11), '| /verify', f.calls.verify - before.verify, '/settle', f.calls.settle - before.settle, 'broadcast', f.calls.process - before.process, '|', out);
  }
  console.log('   end: block', chain.state + ';', 'deliveries', deliveries + ';', 'handler runs', handlerRuns + ';', chain.state === 'confirmed' ? (deliveries > 1 ? 'PAID ONCE, SERVED ' + deliveries + ' TIMES' : deliveries ? 'paid and served' : 'PAID, NOT SERVED') : (deliveries ? 'SERVED, NOT PAID' : 'not paid, not served'));
}

(async () => {
  const ver = n => JSON.parse(require('fs').readFileSync(require('path').join(__dirname, 'node_modules', n, 'package.json'), 'utf8')).version;
  console.log('@x402/core', ver('@x402/core'), '| @x402nano/exact', ver('@x402nano/exact'), '| flow: authorization in every row | facilitator: a stand-in applying the fifth draft\'s rules');
  console.log('=== stock packages, no hook');
  await row('W1  confirms inside the poll', { state: 'absent', poll: 'confirmed' }, [null]);
  await row('W2  the poll runs out; the block confirms later; the client presents the same payload twice more', { state: 'absent', poll: 'unconfirmed' }, [null, null, 'confirmed']);
  await row('W3  the poll runs out; the block confirms before the core\'s second /settle call; the client presents again', { state: 'absent', poll: 'unconfirmed', second: 'confirmed' }, [null, null]);
  await row('W4  the poll runs out because the block lost to another block with the same previous', { state: 'absent', poll: 'lost' }, [null, null]);
  console.log('=== the hook pair exactly as I published it on 18 December (before /verify, after a failed /settle)');
  const pair = { settle: settleHook, verify: verifyHook };
  await row('W5  as W1, and the client presents the same payload again', { state: 'absent', poll: 'confirmed' }, [null, null], pair);
  console.log('=== the pair plus a third hook that records the hash after every successful /settle');
  const three = { settle: settleHook, verify: verifyHook, record: recordHook };
  await row('W6  as W5', { state: 'absent', poll: 'confirmed' }, [null, null], three);
  await row('W7  as W2, and a fourth presentation after delivery', { state: 'absent', poll: 'unconfirmed' }, [null, null, 'confirmed', null], three);
  await row('W8  as W3', { state: 'absent', poll: 'unconfirmed', second: 'confirmed' }, [null, null], three);
  await row('W9  as W4', { state: 'absent', poll: 'lost' }, [null, null], three);
  console.log('=== the other route I published on 18 December (one hook before /verify at the HTTP layer), alone and with the record hook');
  await row('W10 as W5, the request hook alone', { state: 'absent', poll: 'confirmed' }, [null, null], { request: requestHook });
  await row('W11 as W5, the request hook and the record hook', { state: 'absent', poll: 'confirmed' }, [null, null], { request: requestHook, record: recordHook });
  console.log('=== a server that takes Scenario 3\'s new sentence as leave to deliver on settlement_pending (it records the hash, and has the three hooks)');
  const onPending = { settle: deliverOnPendingHook, verify: verifyHook, record: recordHook };
  await row('W12 the poll runs out; the block confirms later; the client presents again', { state: 'absent', poll: 'unconfirmed' }, [null, 'confirmed'], onPending);
  await row('W13 the poll runs out with the block still unconfirmed at the second call; it then loses to another block', { state: 'absent', poll: 'unconfirmed' }, [null, 'lost'], onPending);
  await row('W14 the poll runs out because the block has already lost', { state: 'absent', poll: 'lost' }, [null], onPending);
})().catch(e => { console.error('FATAL', e); process.exit(1); });
