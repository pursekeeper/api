// What a stock x402 resource server does, over HTTP, when a Nano block is presented a second time.
// Released packages only: @x402/core 2.34.0 and @x402nano/exact 1.2.0. No key, no node, no payment:
// the facilitator is a stand-in that returns scripted answers and counts its calls; the "handler" is a counter.
// The scripted answers are the ones the fourth draft (gist comment 6539783) gives for that block; which answer
// the text gives is shown against a node in order.cjs.
const { x402ResourceServer, x402HTTPResourceServer } = require('@x402/core/server');
const { ExactNanoScheme } = require('@x402nano/exact/server');

const HASH = '0DF7EC8E0955E2A242E3C68B36CBDD639FBB56914AF63AE87295F17D30D9C9D4';
const PAYER = 'nano_3qgmh14nwztqw4wmcdzy4xpqeejey68chx6nciczwn9abji7ihhum9qtpmdr';
const PAYTO = 'nano_3ah94brzdm3e5nzzpstzcyxgkddt3ydgzi4478jshawrh7gtof5sb8twxqxt';
// Package 1.2.0 declares the authorization flow only; a route that names `upfront` is refused at start-up
// ("does not support paymentFlow upfront"). The draft's two flows are declared here in a subclass, nothing else changed.
class TwoFlows extends ExactNanoScheme { constructor() { super(); this.paymentFlows = { default: { supported: ['authorization', 'upfront'], default: 'authorization' } }; } }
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

async function run(label, flow, verifyScript, settleScript, hook) {
  const f = facilitator(verifyScript, settleScript);
  const core = new x402ResourceServer(f).register('nano:mainnet', flow ? new TwoFlows() : new ExactNanoScheme());
  if (hook) core.onSettleFailure(hook);
  const accepts = { scheme: 'exact', network: 'nano:mainnet', payTo: PAYTO, price: { amount: '1000000000000000000000000000', asset: 'XNO' },
    maxTimeoutSeconds: 120, ...(flow ? { extra: { paymentFlow: flow } } : {}) };
  const http = new x402HTTPResourceServer(core, { 'GET /r': { accepts, description: 'd', mimeType: 'application/json' } });
  await http.initialize();
  // 1. unpaid request: read the requirements the server prints
  const first = await http.processHTTPRequest({ adapter: adapter(undefined), path: '/r', method: 'GET' });
  const required = unb64(first.response.headers['PAYMENT-REQUIRED']);
  const accepted = required.accepts[0];
  // 2. the same request with a payment for exactly those requirements
  const payload = { x402Version: 2, resource: required.resource, accepted, payload: { block: { type: 'state' } } };
  const header = b64(payload);
  const res = await http.processHTTPRequest({ adapter: adapter(header), path: '/r', method: 'GET', paymentHeader: header });
  let handlerRuns = 0, out;
  if (res.type === 'payment-error') {
    const h = res.response.headers;
    const pr = h['PAYMENT-REQUIRED'] ? unb64(h['PAYMENT-REQUIRED']) : null, ps = h['PAYMENT-RESPONSE'] ? unb64(h['PAYMENT-RESPONSE']) : null;
    out = 'before the handler: ' + res.response.status + ', ' + (ps ? 'PAYMENT-RESPONSE errorReason "' + ps.errorReason + '"' : 'PAYMENT-REQUIRED error "' + (pr && pr.error) + '"');
  } else if (res.type === 'payment-verified') {
    handlerRuns++;
    if (res.beforeHandlerSettlement) out = 'settled before the handler; handler ran; 200';
    else {
      const s = await http.processSettlement(res.paymentPayload, res.paymentRequirements, res.declaredExtensions, { request: { adapter: adapter(header), path: '/r', method: 'GET' }, responseBody: Buffer.from('{}') });
      out = s.success ? 'handler ran; settled after; 200' : 'handler ran; settlement failed: ' + (s.response ? s.response.status : '?') + ', errorReason "' + s.errorReason + '"';
    }
  } else out = res.type;
  console.log(label.padEnd(4), '| flow on the 402:', String(accepted.extra && accepted.extra.paymentFlow).padEnd(13), '| /verify calls:', f.calls.verify, '| /settle calls:', f.calls.settle, '| handler runs:', handlerRuns, '|', out);
}

(async () => {
  const ver = n => JSON.parse(require('fs').readFileSync(require('path').join(__dirname, 'node_modules', n, 'package.json'), 'utf8')).version;
  console.log('@x402/core', ver('@x402/core'), '| @x402nano/exact', ver('@x402nano/exact'));
  console.log('--- authorization (the default): a block the network already holds, presented again');
  await run('Q1', undefined, [vfail('error_previous_not_frontier')], [sfail('error_block_already_confirmed', HASH)]);       // fourth draft: /verify has no existence check
  await run('Q2', undefined, [vfail('error_block_already_confirmed')], [sfail('error_block_already_confirmed', HASH)]);     // third draft: check 10 at /verify
  console.log('--- authorization: first presentation, the poll runs out, the block confirms or not before the automatic second call');
  await run('Q3', undefined, [vok()], [sfail('settlement_pending', HASH), sfail('settlement_pending', HASH)]);
  await run('Q4', undefined, [vok()], [sfail('settlement_pending', HASH), sfail('error_block_already_confirmed', HASH)]);
  console.log('--- upfront: the same two, and a block presented again');
  await run('Q5', 'upfront', [vok()], [sfail('settlement_pending', HASH), sfail('settlement_pending', HASH)]);
  await run('Q6', 'upfront', [vok()], [sfail('settlement_pending', HASH), sfail('error_block_already_confirmed', HASH)]);
  await run('Q7', 'upfront', [vok()], [sfail('error_block_already_confirmed', HASH)]);
  await run('Q8', 'upfront', [vok()], [sok()]);
  console.log('--- upfront with a server-side hook that reads a served record (not in package 1.2.0)');
  const served = new Set();
  const hook = async ctx => { const r = ctx && (ctx.result || (ctx.error && { errorReason: ctx.error.errorReason, transaction: ctx.error.transaction }));
    if (r && r.errorReason === 'error_block_already_confirmed' && r.transaction && !served.has(r.transaction)) { served.add(r.transaction); return { recovered: true, result: sok() }; } };
  await run('Q9', 'upfront', [vok()], [sfail('error_block_already_confirmed', HASH)], hook);
  await run('Q10', 'upfront', [vok()], [sfail('error_block_already_confirmed', HASH)], hook);
  console.log('--- package 1.2.0 as released, a route that names upfront');
  try { const core = new x402ResourceServer(facilitator([vok()], [sok()])).register('nano:mainnet', new ExactNanoScheme());
    new x402HTTPResourceServer(core, { 'GET /r': { accepts: { scheme: 'exact', network: 'nano:mainnet', payTo: PAYTO, price: { amount: '1', asset: 'XNO' }, maxTimeoutSeconds: 120, extra: { paymentFlow: 'upfront' } }, description: 'd', mimeType: 'application/json' } });
    console.log('Q11 | constructed (unexpected)'); } catch (e) { console.log('Q11 | refused at start-up:', String(e.errors && e.errors[0] && e.errors[0].message || e.message)); }
})().catch(e => { console.error('FATAL', e); process.exit(1); });
