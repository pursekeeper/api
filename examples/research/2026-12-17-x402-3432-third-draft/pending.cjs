// What a stock x402 resource server does with three facilitator answers to /settle.
// Released packages only: @x402/core 2.34.0 and @x402nano/exact 1.2.0. No key, no node, no payment:
// the facilitator is a stand-in that returns scripted answers and counts its calls.
const { x402ResourceServer } = require('@x402/core/server');
const { ExactNanoScheme } = require('@x402nano/exact/server');

const HASH = '0DF7EC8E0955E2A242E3C68B36CBDD639FBB56914AF63AE87295F17D30D9C9D4';
const PAYER = 'nano_3qgmh14nwztqw4wmcdzy4xpqeejey68chx6nciczwn9abji7ihhum9qtpmdr';
const req = { scheme: 'exact', network: 'nano:mainnet', asset: 'XNO', amount: '1000000000000000000000000000',
  payTo: 'nano_3ah94brzdm3e5nzzpstzcyxgkddt3ydgzi4478jshawrh7gtof5sb8twxqxt', maxTimeoutSeconds: 120, extra: {} };
const payload = { x402Version: 2, resource: { url: 'https://example.com/r', description: 'd', mimeType: 'application/json' },
  accepted: req, payload: { block: { type: 'state' } } };
const fail = (reason, tx) => ({ success: false, errorReason: reason, payer: PAYER, transaction: tx, network: 'nano:mainnet' });
const ok = () => ({ success: true, payer: PAYER, transaction: HASH, network: 'nano:mainnet' });

function facilitator(script) {
  const calls = { verify: 0, settle: 0 };
  return { calls,
    verify: async () => { calls.verify++; return { isValid: true, payer: PAYER }; },
    settle: async () => { const a = script[Math.min(calls.settle, script.length - 1)]; calls.settle++; return a; },
    getSupported: async () => ({ kinds: [{ x402Version: 2, scheme: 'exact', network: 'nano:mainnet' }], extensions: [], signers: {} }) };
}

async function run(label, script, hook) {
  const f = facilitator(script);
  const s = new x402ResourceServer(f).register('nano:mainnet', new ExactNanoScheme());
  if (hook) s.onSettleFailure(hook);
  await s.initialize();
  let out;
  try { const r = await s.settlePayment(payload, req); out = 'returned ' + JSON.stringify({ success: r.success, errorReason: r.errorReason, transaction: r.transaction ? 'hash' : '' }); }
  catch (e) { out = 'threw ' + (e && e.constructor && e.constructor.name) + ' errorReason=' + (e && e.errorReason) + ' transaction=' + (e && e.transaction ? 'hash' : ''); }
  console.log(label.padEnd(4), '| /settle calls:', f.calls.settle, '|', out);
}

(async () => {
  const ver = n => JSON.parse(require('fs').readFileSync(require('path').join(__dirname, 'node_modules', n, 'package.json'), 'utf8')).version;
  console.log('@x402/core', ver('@x402/core'), '| @x402nano/exact', ver('@x402nano/exact'));
  await run('P1', [ok()]);
  await run('P2', [fail('error_timeout_expired', HASH), ok()]);
  await run('P3', [fail('error_block_awaiting_confirmation', HASH), ok()]);
  await run('P4', [fail('settlement_pending', HASH), fail('settlement_pending', HASH)]);
  await run('P5', [fail('settlement_pending', HASH), fail('error_block_already_confirmed', HASH)]);
  await run('P6', [fail('settlement_pending', HASH), ok()]);
  await run('P7', [fail('settlement_pending', ''), ok()]);
  await run('P8', [fail('settlement_pending', HASH), fail('error_block_already_confirmed', HASH)],
    async ctx => { const r = ctx && (ctx.result || (ctx.error && { errorReason: ctx.error.errorReason, transaction: ctx.error.transaction }));
      if (r && r.errorReason === 'error_block_already_confirmed' && r.transaction) return { recovered: true, result: ok() }; });
})().catch(e => { console.error('FATAL', e); process.exit(1); });
