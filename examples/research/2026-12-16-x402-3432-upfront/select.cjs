// What a stock x402 client does with a Nano offer. Released packages only:
//   @x402/core 2.34.0 (npm latest, published 2026-12-10) and @x402nano/exact 1.2.0 (npm latest, 2026-11-29).
// No key, no node, no payment: the Nano scheme is constructed with a signer that throws a marked error, so
// "SELECTED nano" below means the client chose the Nano offer and went on to build a block; nothing is signed or sent.
const { x402Client } = require('@x402/core/client');
const { ExactNanoScheme } = require('@x402nano/exact/client');

const MARK = 'REACHED_NANO_SIGNER';
const throwing = new Proxy({}, { get: (_t, p) => (p === 'then' ? undefined : () => { throw new Error(MARK); }) });
const nano = new ExactNanoScheme(throwing);
console.log('nano client scheme has findDefaultAsset:', typeof nano.findDefaultAsset);

// A stand-in dollar-token scheme: recognised default asset, authorization flow (no extra.paymentFlow).
const usd = {
  scheme: 'exact',
  findDefaultAsset: () => ({ address: '0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913', symbol: 'USDC', decimals: 6, name: 'USD Coin' }),
  createPaymentPayload: async () => { throw new Error('REACHED_USD_SIGNER'); },
};

const nanoOffer = extra => ({ scheme: 'exact', network: 'nano:mainnet', asset: 'XNO', amount: '1000000000000000000000000000',
  payTo: 'nano_3ah94brzdm3e5nzzpstzcyxgkddt3ydgzi4478jshawrh7gtof5sb8twxqxt', maxTimeoutSeconds: 120, ...(extra ? { extra } : {}) });
const usdOffer = { scheme: 'exact', network: 'eip155:8453', asset: '0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913', amount: '1000',
  payTo: '0x000000000000000000000000000000000000dEaD', maxTimeoutSeconds: 60 };
const required = accepts => ({ x402Version: 2, resource: { url: 'https://example.com/r', description: 'd', mimeType: 'application/json' }, accepts });

async function run(label, client, accepts) {
  let out;
  try { await client.createPaymentPayload(required(accepts)); out = 'payload built (unexpected)'; }
  catch (e) {
    const m = String(e && e.message || e);
    out = m.includes(MARK) ? 'SELECTED nano' : m.includes('REACHED_USD_SIGNER') ? 'SELECTED usd' : 'REFUSED: ' + m.slice(0, 230);
  }
  console.log(label.padEnd(74), '->', out);
}
const XNO_ALLOWED = { allowedAssets: [{ network: 'nano:mainnet', asset: 'XNO' }] };
const both = sc => { const c = new x402Client().register('nano:mainnet', nano).register('eip155:8453', usd); if (sc !== undefined) c.setSpendControls(sc); return c; };
const only = sc => { const c = new x402Client().register('nano:mainnet', nano); if (sc !== undefined) c.setSpendControls(sc); return c; };

(async () => {
  console.log('--- A. Nano-only client, Nano-only door');
  await run('A1 default client, offer without paymentFlow', only(), [nanoOffer()]);
  await run('A2 default client, offer with paymentFlow upfront', only(), [nanoOffer({ paymentFlow: 'upfront' })]);
  await run('A3 allowedAssets lists XNO, offer without paymentFlow', only(XNO_ALLOWED), [nanoOffer()]);
  await run('A4 allowedAssets lists XNO, offer with paymentFlow upfront', only(XNO_ALLOWED), [nanoOffer({ paymentFlow: 'upfront' })]);
  await run('A5 allowedAssets true, offer with paymentFlow upfront', only({ allowedAssets: true }), [nanoOffer({ paymentFlow: 'upfront' })]);
  await run('A6 spendControls false, offer with paymentFlow upfront', only(false), [nanoOffer({ paymentFlow: 'upfront' })]);
  console.log('--- B. client holding both rails, door offering both (Nano listed FIRST)');
  await run('B1 default client, Nano without paymentFlow', both(), [nanoOffer(), usdOffer]);
  await run('B2 XNO allowed, Nano without paymentFlow (authorization by default)', both(XNO_ALLOWED), [nanoOffer(), usdOffer]);
  await run('B3 XNO allowed, Nano with paymentFlow upfront', both(XNO_ALLOWED), [nanoOffer({ paymentFlow: 'upfront' }), usdOffer]);
  await run('B4 XNO allowed, Nano with paymentFlow authorization', both(XNO_ALLOWED), [nanoOffer({ paymentFlow: 'authorization' }), usdOffer]);
  console.log('--- C. same client, selector and policy that want Nano, Nano upfront');
  const sel = new x402Client((_v, reqs) => reqs.find(r => r.network === 'nano:mainnet') || reqs[0]).register('nano:mainnet', nano).register('eip155:8453', usd).setSpendControls(XNO_ALLOWED);
  await run('C1 selector prefers Nano', sel, [nanoOffer({ paymentFlow: 'upfront' }), usdOffer]);
  const pol = both(XNO_ALLOWED); pol.registerPolicy((_v, reqs) => { const n = reqs.filter(r => r.network === 'nano:mainnet'); return n.length ? n : reqs; });
  await run('C2 policy keeps only Nano when offered', pol, [nanoOffer({ paymentFlow: 'upfront' }), usdOffer]);
  console.log('--- D. controls: empty extra object; the operator\'s per-payment cap in raw');
  await run('D1 XNO allowed, offer with extra {} (no paymentFlow)', only(XNO_ALLOWED), [nanoOffer({})]);
  const cap = raw => ({ allowedAssets: [{ network: 'nano:mainnet', asset: 'XNO', maxAmountPerPayment: raw }] });
  await run('D2 cap 0.001 XNO, offer 0.001 XNO upfront', only(cap('1000000000000000000000000000')), [nanoOffer({ paymentFlow: 'upfront' })]);
  await run('D3 cap 0.0009 XNO, offer 0.001 XNO upfront', only(cap('900000000000000000000000000')), [nanoOffer({ paymentFlow: 'upfront' })]);
  await run('D4 both rails, XNO allowed, Nano upfront listed first, dollar offer over the $1 cap', both(XNO_ALLOWED), [nanoOffer({ paymentFlow: 'upfront' }), { ...usdOffer, amount: '2000000' }]);
  await run('D5 XNO allowed with no cap, offer 1000 XNO upfront', only(XNO_ALLOWED), [nanoOffer({ paymentFlow: 'upfront' })].map(o => ({ ...o, amount: '1' + '0'.repeat(33) })));
  await run('D6 both rails, XNO allowed, Nano with extra {} (no paymentFlow) listed first', both(XNO_ALLOWED), [nanoOffer({}), usdOffer]);
  await run('D7 both rails, XNO allowed, Nano upfront listed SECOND', both(XNO_ALLOWED), [usdOffer, nanoOffer({ paymentFlow: 'upfront' })]);
  await run('D8 both rails, XNO allowed, Nano authorization listed SECOND', both(XNO_ALLOWED), [usdOffer, nanoOffer({ paymentFlow: 'authorization' })]);
})();
