// What the released CLIENT does after a `settlement_pending` answer, and what it takes to make it
// present the same block again. Released packages only: @x402/core 2.34.0, @x402/fetch 2.34.0,
// @x402nano/exact 1.2.0 (client scheme and facilitator verify). No real key, no node, no payment:
//  - the Nano node is a stub that answers account_info and block_info from a pretend chain held here;
//  - the payer key is generated at start and never printed; the account does not exist on any network;
//  - the resource server is a script. Every presented block is judged by the released facilitator's
//    verify() against the stub node; the script then applies the eighth draft's Scenarios
//    (gist comment 6545221): valid -> handler, broadcast, poll; still unconfirmed at the end of the poll ->
//    402 with PAYMENT-RESPONSE errorReason settlement_pending (Scenario 3); a block the node holds
//    unconfirmed -> 402, error settlement_pending (Scenario 4 after its bound); a confirmed block ->
//    refused if served, else delivered once (Scenarios 5 and 2).
//  Package 1.2.0 still names the Scenario 4 answer error_block_awaiting_confirmation; mapped by the script.
const http = require('http');
const { x402Client, x402HTTPClient } = require('@x402/core/client');
const { wrapFetchWithPayment } = require('@x402/fetch');
const ClientScheme = require('@x402nano/exact/client').ExactNanoScheme;
const FacScheme = require('@x402nano/exact/facilitator').ExactNanoScheme;
const { createClientNanoSigner, createFacilitatorNanoSigner } = require('@x402nano/exact');
const nc = require('nano-sdk/crypto');

const b64 = o => Buffer.from(JSON.stringify(o)).toString('base64');
const unb64 = s => JSON.parse(Buffer.from(s, 'base64').toString('utf8'));
const un = r => (r && typeof r === 'object' && 'data' in r ? r.data : r);
const hashOf = block => un(nc.hashBlock({ block }));
const ZERO = '0'.repeat(64);
const AMOUNT = '1000000000000000000000000000';            // 0.001 XNO
const START = '5000000000000000000000000000000';          // 5 XNO on the pretend chain
const KEY = un(nc.generatePrivateKey());                  // payer, synthetic
const PAYER = un(nc.deriveAccountFromPrivateKey({ privateKey: KEY }));
const PAYTO = un(nc.deriveAccountFromPrivateKey({ privateKey: un(nc.generatePrivateKey()) }));
const REP = un(nc.deriveAccountFromPrivateKey({ privateKey: un(nc.generatePrivateKey()) }));

function newChain() {
  const link = 'A'.repeat(64);
  let f0 = { type: 'state', account: PAYER, previous: ZERO, representative: REP, balance: START, link,
    link_as_account: un(nc.deriveAccountFromLink({ link })), signature: '0'.repeat(128), work: '0000000000000000' };
  f0.signature = un(nc.signBlock({ block: f0, privateKey: KEY })).signature || f0.signature;
  const h0 = hashOf(f0);
  const c = { blocks: { [h0]: { contents: f0, confirmed: true, amount: START, subtype: 'receive', height: 1 } },
    frontier: h0, confirmed_frontier: h0, open: h0, autoConfirm: true,
    add(block) { const h = hashOf(block); if (c.blocks[h]) return h;
      c.blocks[h] = { contents: block, confirmed: false, amount: AMOUNT, subtype: 'send', height: Object.keys(c.blocks).length + 1 };
      c.frontier = h; if (c.autoConfirm) c.confirm(h); return h; },
    confirm(h) { c.blocks[h].confirmed = true; c.confirmed_frontier = h; },
    sends() { return Object.values(c.blocks).filter(b => b.subtype === 'send' && b.confirmed).length; } };
  return c;
}
function rpcServer(getChain) {
  return http.createServer((req, res) => { let body = ''; req.on('data', d => body += d); req.on('end', () => {
    const q = JSON.parse(body || '{}'), c = getChain(); let a;
    if (q.action === 'account_info') {
      if (q.account !== PAYER) a = { error: 'Account not found' };
      else a = { frontier: c.frontier, open_block: c.open, representative_block: c.open, representative: REP,
        balance: c.blocks[c.frontier].contents.balance, modified_timestamp: '1766300000', block_count: String(Object.keys(c.blocks).length),
        account_version: '2', confirmed_balance: c.blocks[c.confirmed_frontier].contents.balance,
        confirmed_height: String(c.blocks[c.confirmed_frontier].height), confirmed_frontier: c.confirmed_frontier, confirmed_representative: REP };
    } else if (q.action === 'block_info') {
      const b = c.blocks[q.hash];
      a = b ? { block_account: PAYER, amount: b.amount, balance: b.contents.balance, height: String(b.height), local_timestamp: '1766300000',
        successor: ZERO, confirmed: b.confirmed ? 'true' : 'false', contents: b.contents, subtype: b.subtype } : { error: 'Block not found' };
    } else a = { error: 'stub: action not served: ' + q.action };
    res.writeHead(200, { 'content-type': 'application/json' }); res.end(JSON.stringify(a)); }); });
}
function resourceServer(getChain, fac, st) {
  return http.createServer(async (req, res) => {
    const url = 'http://' + req.headers.host + '/r';
    const REQ = { scheme: 'exact', network: 'nano:mainnet', asset: 'XNO', amount: AMOUNT, payTo: PAYTO, maxTimeoutSeconds: 60, extra: { workOptional: true } };
    const need = error => { res.writeHead(402, { 'PAYMENT-REQUIRED': b64({ x402Version: 2, error, resource: { url, description: 'd', mimeType: 'application/json' }, accepts: [REQ] }) }); res.end('{}'); };
    const settle = (code, o) => { res.writeHead(code, { 'PAYMENT-RESPONSE': b64({ payer: PAYER, network: 'nano:mainnet', ...o }) }); res.end('{}'); };
    const sig = req.headers['payment-signature'];
    if (!sig) return need('Payment required');
    const payload = unb64(sig), c = getChain(), h = hashOf(payload.payload.block);
    st.presented.push(st.name(h));
    const v = await fac.verify(payload, REQ);
    if (v.isValid) {                                    // authorization: handler, then broadcast and poll
      st.handler++; c.add(payload.payload.block);
      if (c.blocks[h].confirmed) { st.served.add(h); st.delivered++; return settle(200, { success: true, transaction: h }); }
      return settle(402, { success: false, errorReason: 'settlement_pending', transaction: h });          // Scenario 3
    }
    if (v.invalidReason === 'error_block_awaiting_confirmation') return need('settlement_pending');       // Scenario 4, bound reached
    if (v.invalidReason === 'error_block_already_confirmed') {                                           // Scenario 5
      if (st.served.has(h)) return need('error_block_already_confirmed');                                // served: refused before the handler
      st.handler++; st.served.add(h); st.delivered++; return settle(200, { success: true, transaction: h }); // Scenario 2: unserved, deliver once
    }
    return need(v.invalidReason);
  });
}
const listen = s => new Promise(r => s.listen(0, '127.0.0.1', () => r(s.address().port)));
const XNO_ALLOWED = { allowedAssets: [{ network: 'nano:mainnet', asset: 'XNO' }] };

(async () => {
  let chain; const getChain = () => chain;
  const rpc = rpcServer(getChain); const rpcUrl = 'http://127.0.0.1:' + await listen(rpc);
  const fac = new FacScheme(createFacilitatorNanoSigner({ rpcUrl, workGenerator: async () => '0000000000000001' }));
  let st; const rs = resourceServer(getChain, fac, { get presented() { return st.presented; }, get served() { return st.served; }, name: h => st.name(h),
    get handler() { return st.handler; }, set handler(v) { st.handler = v; }, get delivered() { return st.delivered; }, set delivered(v) { st.delivered = v; } });
  const URL_R = 'http://127.0.0.1:' + await listen(rs) + '/r';

  async function journey(label, setup, steps) {
    chain = newChain(); const names = new Map();
    st = { presented: [], served: new Set(), handler: 0, delivered: 0, built: [],
      name(h) { if (!names.has(h)) names.set(h, 'B' + (names.size + 1)); return names.get(h); } };
    const signer = createClientNanoSigner({ accountPrivateKey: KEY, rpcUrl });
    const core = new x402Client().register('nano:mainnet', new ClientScheme(signer)).setSpendControls(XNO_ALLOWED);
    core.onAfterPaymentCreation(async ctx => { st.built.push(st.name(hashOf(ctx.paymentPayload.payload.block))); });   // observer only
    const client = setup ? setup(core) : core;
    const pay = wrapFetchWithPayment(fetch, client);
    const call = async () => { try { const r = await pay(URL_R); let why = '';
        if (r.status === 402) { const pr = r.headers.get('PAYMENT-RESPONSE'), rq = r.headers.get('PAYMENT-REQUIRED');
          why = pr ? ' ' + unb64(pr).errorReason : rq ? ' ' + unb64(rq).error : ''; }
        await r.text(); return r.status + why; } catch (e) { return 'THROWS: ' + String(e.message).slice(0, 90); } };
    const out = []; for (const s of steps) { if (typeof s === 'function') await s(chain, st); else out.push(await call()); }
    const sends = chain.sends(), d = st.delivered;
    const verdict = sends === d ? (d ? 'paid ' + sends + ', served ' + d : 'nothing paid, nothing served') : sends > d ? 'PAID ' + sends + ', SERVED ' + d : 'SERVED ' + d + ', PAID ' + sends;
    console.log(label); console.log('   calls: ' + out.join(' | '));
    console.log('   blocks built: ' + (new Set(st.built)).size + ' (' + st.built.join(',') + '); presented: ' + st.presented.join(',') + '; confirmed sends to payTo: ' + sends + '; deliveries: ' + d + '; handler runs: ' + st.handler + '  => ' + verdict);
  }
  const pend = c => { c.autoConfirm = false; }, auto = c => { c.autoConfirm = true; };
  const confirmAll = c => { for (const h of Object.keys(c.blocks)) if (!c.blocks[h].confirmed) c.confirm(h); };

  console.log('--- stock client: x402Client + wrapFetchWithPayment + the package\'s client scheme, no hook');
  await journey('K1 block confirms inside the poll; one call', null, ['call']);
  await journey('K2 block outlasts the poll; the caller calls again while it is pending, and again after it confirmed', null, [pend, 'call', 'call', confirmAll, auto, 'call']);
  await journey('K3 block outlasts the poll; the caller waits until it confirmed, then calls again', null, [pend, 'call', confirmAll, auto, 'call']);

  console.log('--- hooks that hand back the stored header on the next 402 (x402HTTPClient.onPaymentRequired)');
  const viaRequired = withAbort => core => { const store = new Map();
    core.onPaymentResponse(async ctx => { if (ctx.settleResponse && ctx.settleResponse.errorReason === 'settlement_pending') store.set(ctx.paymentPayload.resource.url, ctx.paymentPayload); });
    if (withAbort) core.onBeforePaymentCreation(async ctx => { if (store.has(ctx.paymentRequired.resource.url)) return { abort: true, reason: 'a payment for this resource is pending' }; });
    const hc = new x402HTTPClient(core);
    hc.onPaymentRequired(async ({ paymentRequired }) => { const p = store.get(paymentRequired.resource.url); if (p) return { headers: hc.encodePaymentSignatureHeader(p) }; });
    return hc; };
  await journey('K4 onPaymentResponse stores, onPaymentRequired presents it again; calls: first, while pending, after it confirmed', viaRequired(false), [pend, 'call', 'call', confirmAll, auto, 'call']);
  await journey('K5 the same plus onBeforePaymentCreation aborting while a payment is stored; same three calls, then a NEW purchase', viaRequired(true), [pend, 'call', 'call', confirmAll, auto, 'call', 'call']);

  console.log('--- hooks that retry inside the same call (onPaymentResponse returns recovered after waiting; the scheme client is wrapped to return the kept payload)');
  const inCall = core0 => { // a second x402Client so the wrapped scheme is the one registered
    const signer = createClientNanoSigner({ accountPrivateKey: KEY, rpcUrl }); const inner = new ClientScheme(signer);
    const keep = { scheme: 'exact', held: null, last: null,
      async createPaymentPayload(v, req, ctx) { if (keep.held) return keep.held; keep.last = await inner.createPaymentPayload(v, req, ctx); return keep.last; } };
    const core = new x402Client().register('nano:mainnet', keep).setSpendControls(XNO_ALLOWED);
    core.onAfterPaymentCreation(async ctx => { st.built.push(st.name(hashOf(ctx.paymentPayload.payload.block))); });
    core.onPaymentResponse(async ctx => { const s = ctx.settleResponse;
      if (s && s.success) { keep.held = null; return; }
      if (s && s.errorReason === 'settlement_pending' && !keep.held) { keep.held = keep.last;
        for (let i = 0; i < 40; i++) { const b = await signer.getBlockInfo({ hash: s.transaction }); if (b.confirmed === 'true') return { recovered: true }; await new Promise(r => setTimeout(r, 25)); }
        keep.held = keep.held; } });
    return core; };
  await journey('K6 block outlasts the server\'s poll and confirms 100 ms later; one call, then a NEW purchase', inCall,
    [pend, c => { setTimeout(() => { confirmAll(c); auto(c); }, 100); }, 'call', 'call']);
  await journey('K7 the same, but the block never confirms inside the hook\'s own wait (1 s); one call, then the caller calls again after it confirmed', inCall,
    [pend, 'call', confirmAll, auto, 'call', 'call']);

  rpc.close(); rs.close();
})().catch(e => { console.error('FAILED', e); process.exit(1); });
