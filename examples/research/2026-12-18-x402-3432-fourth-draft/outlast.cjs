// "A payment that outlasts the poll under `authorization`": what the paying client gets, row by row.
// Released packages only: @x402/core 2.34.0 and @x402nano/exact 1.2.0. No key, no node, no payment:
// the facilitator is a stand-in that returns scripted answers and counts its calls; the "handler" is a counter.
// Every row is the default flow (`authorization`: /verify, handler, /settle). Rows U1 to U4 are the request in
// which the block is first presented and the facilitator's poll runs out. Rows U5 to U8 are a LATER request in
// which the client presents the same payload again, the block having confirmed in between.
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

function facilitator(verifyScript, settleScript) {
  const calls = { verify: 0, settle: 0 };
  return { calls,
    verify: async () => { const a = verifyScript[Math.min(calls.verify, verifyScript.length - 1)]; calls.verify++; return a; },
    settle: async () => { const a = settleScript[Math.min(calls.settle, settleScript.length - 1)]; calls.settle++; return a; },
    getSupported: async () => ({ kinds: [{ x402Version: 2, scheme: 'exact', network: 'nano:mainnet' }], extensions: [], signers: {} }) };
}
const adapter = header => ({ getHeader: n => (/^payment-signature$/i.test(n) ? header : undefined), getMethod: () => 'GET', getPath: () => '/r',
  getUrl: () => 'https://example.com/r', getAcceptHeader: () => 'application/json', getUserAgent: () => 'test' });

// opts.settleHook(served): an onSettleFailure hook (runs after /settle has failed)
// opts.requestHook(served, f, core): an onProtectedRequest hook (runs before /verify)
async function run(label, verifyScript, settleScript, opts = {}, served = new Set()) {
  const f = facilitator(verifyScript, settleScript);
  const core = new x402ResourceServer(f).register('nano:mainnet', new ExactNanoScheme());
  if (opts.settleHook) core.onSettleFailure(opts.settleHook(served, f));
  if (opts.verifyHook) core.onBeforeVerify(opts.verifyHook(served, f));
  const accepts = { scheme: 'exact', network: 'nano:mainnet', payTo: PAYTO, price: { amount: '1000000000000000000000000000', asset: 'XNO' }, maxTimeoutSeconds: 120 };
  const http = new x402HTTPResourceServer(core, { 'GET /r': { accepts, description: 'd', mimeType: 'application/json' } });
  if (opts.requestHook) http.onProtectedRequest(opts.requestHook(served, f, core));
  await http.initialize();
  const first = await http.processHTTPRequest({ adapter: adapter(undefined), path: '/r', method: 'GET' });
  const required = unb64(first.response.headers['PAYMENT-REQUIRED']);
  const payload = { x402Version: 2, resource: required.resource, accepted: required.accepts[0], payload: { block: { type: 'state' } } };
  const header = b64(payload);
  const res = await http.processHTTPRequest({ adapter: adapter(header), path: '/r', method: 'GET', paymentHeader: header });
  let handlerRuns = 0, out;
  const show = h => { const ps = h && h['PAYMENT-RESPONSE'] ? unb64(h['PAYMENT-RESPONSE']) : null, pr = h && h['PAYMENT-REQUIRED'] ? unb64(h['PAYMENT-REQUIRED']) : null;
    return ps ? 'PAYMENT-RESPONSE errorReason "' + ps.errorReason + '", transaction ' + (ps.transaction ? 'present' : 'absent') : 'PAYMENT-REQUIRED error "' + (pr && pr.error) + '"'; };
  if (res.type === 'payment-error') out = 'client gets ' + res.response.status + ' before the handler; ' + show(res.response.headers);
  else if (res.type === 'no-payment-required') { handlerRuns++; out = 'access granted by the hook; handler ran; client gets 200, PAYMENT-RESPONSE header absent (the core treats it as a request that needed no payment)'; }
  else if (res.type === 'payment-verified') {
    handlerRuns++;
    const s = await http.processSettlement(res.paymentPayload, res.paymentRequirements, res.declaredExtensions, { request: { adapter: adapter(header), path: '/r', method: 'GET' }, responseBody: Buffer.from('{}') });
    out = s.success ? 'handler ran; client gets 200, PAYMENT-RESPONSE header ' + (s.headers && s.headers['PAYMENT-RESPONSE'] ? 'present' : 'absent') : 'handler ran, its response is withheld; client gets ' + (s.response ? s.response.status : '?') + '; ' + show(s.response && s.response.headers);
  } else out = res.type;
  console.log(label.padEnd(4), '| /verify calls:', f.calls.verify, '| /settle calls:', f.calls.settle, '| handler runs:', handlerRuns, '|', out);
}

// A hook after a failed /settle: deliver once on the Scenario 2 answer, by a served record.
const settleHook = served => async ctx => { const r = ctx && (ctx.result || (ctx.error && { errorReason: ctx.error.errorReason, transaction: ctx.error.transaction }));
  if (r && r.errorReason === 'error_block_already_confirmed' && r.transaction && !served.has(r.transaction)) { served.add(r.transaction); return { recovered: true, result: sok() }; } };
// The same hook, which also does Scenario 3's "resettle up to a bound of the Resource Server's choosing": while the
// answer is settlement_pending it waits and calls /settle again (here at most 5 times, 20 ms apart).
const waitingSettleHook = (served, f) => async ctx => { let r = ctx && ctx.result;
  for (let i = 0; i < 5 && r && r.errorReason === 'settlement_pending' && r.transaction; i++) { await new Promise(ok => setTimeout(ok, 20)); r = await f.settle(ctx.paymentPayload, ctx.requirements); }
  if (r && r.errorReason === 'error_block_already_confirmed' && r.transaction && !served.has(r.transaction)) { served.add(r.transaction); return { recovered: true, result: sok() }; } };
// A hook at the core's own "before verify" point (onBeforeVerify may answer in /verify's place). It asks /verify
// itself; ONLY on `error_block_already_confirmed` it asks /settle for the hash, and if that hash is not in the
// served record it answers "valid" in /verify's place. The handler then runs, the core calls /settle, gets the
// Scenario 2 answer, and the hook after /settle (above) records the hash and delivers. Otherwise it hands on
// whatever /verify said, so the facilitator is asked once, not twice.
const verifyHook = (served, f) => async ctx => {
  const v = await f.verify(ctx.paymentPayload, ctx.requirements);
  if (v && v.isValid === false && v.invalidReason === 'error_block_already_confirmed') {
    const r = await f.settle(ctx.paymentPayload, ctx.requirements);
    if (r && r.success === false && r.errorReason === 'error_block_already_confirmed' && r.transaction && !served.has(r.transaction)) return { skip: true, result: vok() };
  }
  return { skip: true, result: v };
};
// A hook before /verify. It asks the facilitator's /verify first, which is read-only. ONLY when that answers
// `error_block_already_confirmed` does it call /settle, which for a confirmed block broadcasts nothing and gives
// the Scenario 2 answer with the hash; a hash not yet in the served record is recorded and the request let through.
// (Asking /settle first would be a fault: on a first presentation /settle broadcasts the block, before the handler.)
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

(async () => {
  const served2 = new Set();
  const ver = n => JSON.parse(require('fs').readFileSync(require('path').join(__dirname, 'node_modules', n, 'package.json'), 'utf8')).version;
  console.log('@x402/core', ver('@x402/core'), '| @x402nano/exact', ver('@x402nano/exact'), '| flow: authorization (the default) in every row');
  console.log('--- the request in which the poll runs out (first /settle answers settlement_pending + hash; the core calls /settle once more, at once)');
  await run('U1', [vok()], [sfail('settlement_pending', HASH), sfail('settlement_pending', HASH)]);                       // still unconfirmed at the second call
  await run('U2', [vok()], [sfail('settlement_pending', HASH), sfail('error_block_already_confirmed', HASH)]);            // confirmed between the two calls; fourth draft's answer
  await run('U3', [vok()], [sfail('settlement_pending', HASH), sfail('error_block_already_confirmed', HASH)], { settleHook }); // the same, server has a hook after /settle
  await run('U3b', [vok()], [sfail('settlement_pending', HASH), sfail('settlement_pending', HASH), sfail('settlement_pending', HASH), sfail('error_block_already_confirmed', HASH)], { settleHook: waitingSettleHook }); // confirms two waits later; the hook resettles
  await run('U4', [vok()], [sfail('settlement_pending', HASH), sok()]);                                                   // the same, facilitator answers success once on the second call
  console.log('--- a later request: the client presents the same payload again; the block has confirmed in between');
  await run('U5', [vfail('error_previous_not_frontier')], [sfail('error_block_already_confirmed', HASH)]);                // fourth draft's /verify
  await run('U6', [vfail('error_block_already_confirmed')], [sfail('error_block_already_confirmed', HASH)]);              // third draft's /verify
  await run('U7', [vfail('error_block_already_confirmed')], [sfail('error_block_already_confirmed', HASH)], { settleHook }); // a hook after /settle is never reached
  const served = new Set();
  await run('U8', [vfail('error_block_already_confirmed')], [sfail('error_block_already_confirmed', HASH)], { requestHook }, served); // a hook before /verify, first time
  await run('U9', [vfail('error_block_already_confirmed')], [sfail('error_block_already_confirmed', HASH)], { requestHook }, served); // the same hash a second time
  console.log('--- the same hook on an ordinary first payment that confirms inside the poll');
  await run('U10', [vok()], [sok()], { requestHook }, served);
  console.log('--- a later request again, with a hook at the core\'s before-verify point and the hook after /settle');
  await run('U11', [vfail('error_block_already_confirmed')], [sfail('error_block_already_confirmed', HASH)], { verifyHook, settleHook }, served2);  // first time
  await run('U12', [vfail('error_block_already_confirmed')], [sfail('error_block_already_confirmed', HASH)], { verifyHook, settleHook }, served2);  // the same hash a second time
  await run('U13', [vok()], [sok()], { verifyHook, settleHook }, served2);                                                                          // an ordinary first payment
})().catch(e => { console.error('FATAL', e); process.exit(1); });
