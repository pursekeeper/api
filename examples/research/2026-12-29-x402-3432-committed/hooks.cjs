// Which server-side hooks of the released core run when a facilitator refuses a Nano block the network already holds
// (the committed text's Scenario 5 at /verify, Scenario 2 at /settle), and whether the HTTP status of the refusal matters.
// Released packages only: @x402/core and @x402nano/exact as installed here. No key, no node, no payment: the facilitator
// is a local HTTP stand-in that returns scripted (status, body) answers and counts its calls, reached through the core's
// own HTTPFacilitatorClient; the "handler" is a counter. Every hook that can recover is registered and counts its runs.
const http = require('http');
const { x402ResourceServer, x402HTTPResourceServer, HTTPFacilitatorClient } = require('@x402/core/server');
const { ExactNanoScheme } = require('@x402nano/exact/server');
const HASH = '0DF7EC8E0955E2A242E3C68B36CBDD639FBB56914AF63AE87295F17D30D9C9D4';
const PAYER = 'nano_3qgmh14nwztqw4wmcdzy4xpqeejey68chx6nciczwn9abji7ihhum9qtpmdr';
const PAYTO = 'nano_3ah94brzdm3e5nzzpstzcyxgkddt3ydgzi4478jshawrh7gtof5sb8twxqxt';
class TwoFlows extends ExactNanoScheme { constructor() { super(); this.paymentFlows = { default: { supported: ['authorization', 'upfront'], default: 'authorization' } }; } }
const b64 = o => Buffer.from(JSON.stringify(o)).toString('base64');
const unb64 = s => JSON.parse(Buffer.from(s, 'base64').toString('utf8'));
const V_OK = [200, { isValid: true, payer: PAYER }];
const V_CONFIRMED = st => [st, { isValid: false, invalidReason: 'error_block_already_confirmed', payer: PAYER }];
const S_CONFIRMED = st => [st, { success: false, errorReason: 'error_block_already_confirmed', payer: PAYER, transaction: HASH, network: 'nano:mainnet' }];
const adapter = header => ({ getHeader: n => (/^payment-signature$/i.test(n) ? header : undefined), getMethod: () => 'GET', getPath: () => '/r',
  getUrl: () => 'https://example.com/r', getAcceptHeader: () => 'application/json', getUserAgent: () => 'test' });

function standIn(verifyAnswer, settleAnswer) {
  const calls = { verify: 0, settle: 0 };
  const srv = http.createServer((req, res) => {
    let body = ''; req.on('data', c => body += c); req.on('end', () => {
      const send = (st, o) => { res.writeHead(st, { 'content-type': 'application/json' }); res.end(JSON.stringify(o)); };
      if (req.url.endsWith('/supported')) return send(200, { kinds: [{ x402Version: 2, scheme: 'exact', network: 'nano:mainnet' }], extensions: [], signers: {} });
      if (req.url.endsWith('/verify')) { calls.verify++; return send(...verifyAnswer); }
      if (req.url.endsWith('/settle')) { calls.settle++; return send(...settleAnswer); }
      send(404, {});
    });
  });
  return new Promise(r => srv.listen(0, '127.0.0.1', () => r({ calls, url: 'http://127.0.0.1:' + srv.address().port, close: () => srv.close() })));
}

async function run(label, flow, verifyAnswer, settleAnswer, opts = {}) {
  const f = await standIn(verifyAnswer, settleAnswer);
  const ran = { beforeVerify: 0, afterVerify: 0, onVerifyFailure: 0, onSettleFailure: 0 };
  const core = new x402ResourceServer(new HTTPFacilitatorClient({ url: f.url })).register('nano:mainnet', new TwoFlows());
  core.onBeforeVerify(async () => { ran.beforeVerify++; if (opts.skipVerify) return { skip: true, result: { isValid: true, payer: PAYER } }; });
  core.onAfterVerify(async () => { ran.afterVerify++; });
  core.onVerifyFailure(async () => { ran.onVerifyFailure++; return { recovered: true, result: { isValid: true, payer: PAYER } }; });
  core.onSettleFailure(async () => { ran.onSettleFailure++; return { recovered: true, result: { success: true, payer: PAYER, transaction: HASH, network: 'nano:mainnet' } }; });
  const accepts = { scheme: 'exact', network: 'nano:mainnet', payTo: PAYTO, price: { amount: '1000000000000000000000000000', asset: 'XNO' }, maxTimeoutSeconds: 120, extra: { paymentFlow: flow } };
  const hs = new x402HTTPResourceServer(core, { 'GET /r': { accepts, description: 'd', mimeType: 'application/json' } });
  await hs.initialize();
  const first = await hs.processHTTPRequest({ adapter: adapter(undefined), path: '/r', method: 'GET' });
  const required = unb64(first.response.headers['PAYMENT-REQUIRED']);
  const header = b64({ x402Version: 2, resource: required.resource, accepted: required.accepts[0], payload: { block: { type: 'state' } } });
  let handlerRuns = 0, out;
  try {
    const res = await hs.processHTTPRequest({ adapter: adapter(header), path: '/r', method: 'GET', paymentHeader: header });
    if (res.type === 'payment-error') {
      const h = res.response.headers; const pr = h['PAYMENT-REQUIRED'] ? unb64(h['PAYMENT-REQUIRED']) : null, ps = h['PAYMENT-RESPONSE'] ? unb64(h['PAYMENT-RESPONSE']) : null;
      out = 'refused before the handler: ' + res.response.status + ', ' + (ps ? 'PAYMENT-RESPONSE errorReason "' + ps.errorReason + '"' : 'PAYMENT-REQUIRED error "' + (pr && pr.error) + '"');
    } else if (res.type === 'payment-verified') {
      handlerRuns++;
      if (res.beforeHandlerSettlement) out = 'settled before the handler; handler ran; 200';
      else {
        const s = await hs.processSettlement(res.paymentPayload, res.paymentRequirements, res.declaredExtensions, { request: { adapter: adapter(header), path: '/r', method: 'GET' }, responseBody: Buffer.from('{}') });
        out = s.success ? 'handler ran; settlement answered as success; 200' : 'handler ran; settlement failed: ' + (s.response ? s.response.status : '?') + ', errorReason "' + s.errorReason + '"';
      }
    } else out = res.type;
  } catch (e) { out = 'threw: ' + String(e.message).slice(0, 90); }
  f.close();
  console.log(label.padEnd(3), '|', flow.padEnd(13), '| /verify', (f.calls.verify ? 'HTTP ' + verifyAnswer[0] + (verifyAnswer[1].isValid ? ' valid' : ' invalid') : 'not called').padEnd(16), '| /settle', (f.calls.settle ? 'HTTP ' + settleAnswer[0] + ' failed' : 'not called').padEnd(15),
    '| hook runs: afterVerify', ran.afterVerify, 'onVerifyFailure', ran.onVerifyFailure, 'onSettleFailure', ran.onSettleFailure, '| handler runs:', handlerRuns, '|', out);
}

(async () => {
  const ver = n => JSON.parse(require('fs').readFileSync(require('path').join(__dirname, 'node_modules', n, 'package.json'), 'utf8')).version;
  console.log('@x402/core', ver('@x402/core'), '| @x402nano/exact', ver('@x402nano/exact'), '| facilitator: a local HTTP stand-in behind the core\'s HTTPFacilitatorClient | every hook that can recover is registered and says "recovered"');
  console.log('--- /verify refuses a block the network holds, confirmed (the text\'s Scenario 5)');
  await run('H1', 'authorization', V_CONFIRMED(200), S_CONFIRMED(200));
  await run('H2', 'authorization', V_CONFIRMED(400), S_CONFIRMED(200));
  console.log('--- /verify passes, /settle refuses the same way (Scenario 2)');
  await run('H3', 'authorization', V_OK, S_CONFIRMED(200));
  await run('H4', 'authorization', V_OK, S_CONFIRMED(400));
  console.log('--- upfront: /settle refuses the same way');
  await run('H5', 'upfront', V_OK, S_CONFIRMED(200));
  await run('H6', 'upfront', V_OK, S_CONFIRMED(400));
  console.log('--- authorization, a hook before /verify answers in its place');
  await run('H7', 'authorization', V_CONFIRMED(200), S_CONFIRMED(200), { skipVerify: true });
})().catch(e => { console.error(e); process.exit(1); });
