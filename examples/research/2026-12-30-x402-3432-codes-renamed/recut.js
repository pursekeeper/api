// 2026-12-30: the test vectors re-run after pursekeeper's facilitator moved to the code names of the scheme text committed on
// x402-foundation/x402 #3432 (9ab55a9c). Part A replays the stored /verify (and refused /settle) requests of 2026-10-01 to
// 11-28 against the public facilitator. Part B builds fresh V4, V5, V8 and a new balance vector on the test client's
// current frontier (/verify only, never broadcast). Part C is the vector for a second settlement attempt after the poll
// ran out, on a LOCAL instance of the same code with the text's rule switched on (deps.secondAttempt 'strict') and a
// poll budget of one millisecond: one real send of 1 raw from pursekeeper's own test client to another account of the
// same test seed (an internal move, not a payment to anyone). Part C moves the client's frontier, so the Part B blocks
// are dead before anything is published. No secret is written to the output.
'use strict';
const fs = require('fs'), os = require('os'), path = require('path');
process.env.BROADCAST_FILE = path.join(os.tmpdir(), 'recut-broadcast-' + process.pid + '.json');
const N = require('/var/lib/gambit/workspace/api/node_modules/nanocurrency');
const X = require('/var/lib/gambit/workspace/api/x402.js');
const fac = require('/var/lib/gambit/workspace/api/facilitator.js');
const env = Object.fromEntries(fs.readFileSync('/var/lib/gambit/workspace/secrets/x402-test.env', 'utf8').split('\n').filter(l => /^[A-Z_]+=/.test(l)).map(l => l.split('=', 2).map(s => s.trim())));
const NODE = 'http://127.0.0.1:7076', WORK = 'http://127.0.0.1:3007', FAC = 'https://facilitator.pursekeeper.dev';
const DIR = '/var/lib/gambit/workspace/research/x402-spec/';
const OUT = '/var/lib/gambit/workspace/runs/841/vectors/recut.json';
const THRESH = 'fffffff800000000';
const rpc = body => fetch(NODE, { method: 'POST', body: JSON.stringify(body), headers: { 'content-type': 'application/json' } }).then(r => r.json());
const post = async (u, body) => { const r = await fetch(u, { method: 'POST', body: JSON.stringify(body), headers: { 'content-type': 'application/json' } }); return { status: r.status, body: await r.json() }; };
const load = f => JSON.parse(fs.readFileSync(DIR + f, 'utf8'));
const strip = o => { const r = {}; for (const k of Object.keys(o)) if (!k.startsWith('_')) r[k] = o[k]; return r; };
const nanoP = a => a.replace(/^xrb_/, 'nano_');
function sign(sk, { previous, representative, balance, link, work }) {
  const { block, hash } = N.createBlock(sk, { work, previous, representative, balance, link });
  block.account = nanoP(block.account); block.representative = nanoP(block.representative);
  block.link_as_account = N.deriveAddress(block.link, { useNanoPrefix: true });
  return { block: { type: 'state', account: block.account, previous: block.previous, representative: block.representative, balance: block.balance, link: block.link, link_as_account: block.link_as_account, signature: block.signature, work: block.work }, hash };
}
const save = out => fs.writeFileSync(OUT, JSON.stringify(out, null, 1));

(async () => {
  const out = { generated_at: new Date().toISOString(), facilitator: FAC, facilitator_commit: 'pursekeeper/api 1947e59', scheme_text: 'x402-foundation/x402 #3432 at 9ab55a9c', replays: [], fresh: [], second_attempt: null };
  const src = load('vectors-2026-10-01.json'); const req = src.requirements; const v1 = src.vectors.find(v => v.id === 'V1'); const resource = v1.payment_payload.resource;
  const replay = async (id, file, route, body, old) => {
    const res = await post(FAC + '/' + route, body);
    const b = res.body, now = route === 'verify' ? b.invalidReason : b.errorReason;
    const row = { id, source: file, route, old_code: old, http: res.status, now_code: now, legacy_reason: b.legacyReason, transaction: b.transaction, same_check_as_then: b.legacyReason === old, response: b };
    out.replays.push(row); console.error(id.padEnd(22), route.padEnd(6), String(old).padEnd(28), '->', String(now).padEnd(34), b.legacyReason, row.same_check_as_then ? '' : '  <<< other check today');
  };
  // --- Part A
  await replay('V2', 'vectors-2026-10-01.json', 'verify', v1.verify_request, src.vectors.find(v => v.id === 'V2').verify_response.body.invalidReason);
  await replay('V2', 'vectors-2026-10-01.json', 'settle', v1.verify_request, src.vectors.find(v => v.id === 'V2').settle_response.body.errorReason);
  for (const v of src.vectors.filter(v => /^V([3-9]|1[0-2])$/.test(v.id))) {
    const payload = { x402Version: v.x402Version, resource, accepted: v.accepted_override || req, payload: { block: v.block } };
    await replay(v.id, 'vectors-2026-10-01.json', 'verify', { x402Version: 2, paymentPayload: payload, paymentRequirements: req }, v.verify_response.body.invalidReason);
  }
  { const d = load('vector-v13-2026-10-14.json'), v = d.vector;
    await replay('V13 full price', 'vector-v13-2026-10-14.json', 'verify', v.step_2_presented_at_full_price.verify_request, v.step_2_presented_at_full_price.verify_response.body.invalidReason);
    await replay('V13 full price', 'vector-v13-2026-10-14.json', 'settle', v.step_2_presented_at_full_price.verify_request, v.step_2_presented_at_full_price.settle_response.body.errorReason);
    const again = { x402Version: 2, paymentPayload: v.step_1_settled_at_amount_1.payment_payload, paymentRequirements: d.requirements_one_raw };
    await replay('V13 again at 1 raw', 'vector-v13-2026-10-14.json', 'verify', again, v.step_3_presented_again_at_amount_1.verify_response.body.invalidReason);
    await replay('V13 again at 1 raw', 'vector-v13-2026-10-14.json', 'settle', again, v.step_3_presented_again_at_amount_1.settle_response.body.errorReason); }
  { const d = load('vector-v14-2026-10-27.json'); await replay('V14', 'vector-v14-2026-10-27.json', 'verify', d.live_verify_request, d.live_verify_response.body.invalidReason); }
  for (const f of ['vector-v16-2026-11-10.json', 'vector-v17-2026-11-28.json']) for (const r of load(f).rows) await replay(r.id, f, 'verify', r.verify_request, r.verify_response.body.invalidReason);
  save(out);

  // --- Part B: fresh blocks on the current frontier, /verify only
  const sk = N.deriveSecretKey(env.NANO_SEED, Number(env.NANO_INDEX || 0));
  const payer = N.deriveAddress(N.derivePublicKey(sk), { useNanoPrefix: true });
  const info = await rpc({ action: 'account_info', account: payer, representative: 'true', include_confirmed: 'true' });
  if (info.frontier !== info.confirmed_frontier) throw new Error('test client frontier not confirmed');
  out.payer = payer; out.account_info_before = { frontier: info.frontier, confirmed_frontier: info.confirmed_frontier, balance: info.balance, confirmed_balance: info.confirmed_balance, block_count: info.block_count };
  const work = (await rpc0(WORK, { action: 'work_generate', hash: info.frontier, difficulty: THRESH })).work;
  if (!work) throw new Error('no work');
  const AM = BigInt(req.amount), BAL = BigInt(info.balance);
  const base = { previous: info.frontier, representative: info.representative, balance: (BAL - AM).toString(), link: req.payTo, work };
  const fresh = async (id, name, mutation, block, r = req) => {
    const body = { x402Version: 2, paymentPayload: { x402Version: 2, resource, accepted: r, payload: { block } }, paymentRequirements: r };
    const res = await post(FAC + '/verify', body);
    out.fresh.push({ id, name, mutation, block_hash: X.blockHash(block), verify_request: body, verify_response: res });
    console.error(id.padEnd(22), 'verify', '->', res.body.invalidReason, res.body.legacyReason, '|', res.body.invalidMessage);
  };
  await fresh('V4', 'Balance Check, second clause: sends 1 raw less than required', 'balance = previous balance - amount + 1', sign(sk, { ...base, balance: (BAL - AM + 1n).toString() }).block);
  await fresh('V5', 'Balance Check, second clause: sends twice the required amount', 'balance = previous balance - 2 x amount', sign(sk, { ...base, balance: (BAL - 2n * AM).toString() }).block);
  await fresh('V8', 'Work Difficulty Check: work below the send threshold', 'work = 0000000000000001', sign(sk, { ...base, work: '0000000000000001' }).block);
  { const r = { ...req, amount: (BAL + 1n).toString() };
    await fresh('V18', 'Balance Check, first clause: the confirmed balance is below the amount', 'the price is the payer\'s confirmed balance plus 1 raw; the block sends the whole balance (balance = 0)', sign(sk, { ...base, balance: '0' }).block, r); }
  save(out);

  // --- Part C: second settlement attempt after the poll ran out, local instance, the text's rule
  const sk9 = N.deriveSecretKey(env.NANO_SEED, 9); const payTo2 = N.deriveAddress(N.derivePublicKey(sk9), { useNanoPrefix: true });
  const req2 = { scheme: 'exact', network: 'nano:mainnet', asset: 'XNO', amount: '1', payTo: payTo2, maxTimeoutSeconds: 0.001 };
  const b2 = sign(sk, { previous: info.frontier, representative: info.representative, balance: (BAL - 1n).toString(), link: payTo2, work });
  const body2 = { x402Version: 2, paymentPayload: { x402Version: 2, resource: { url: 'https://example.invalid/second-attempt-vector', description: 'test vector, no resource', mimeType: 'application/json' }, accepted: req2, payload: { block: b2.block } }, paymentRequirements: req2 };
  const deps = { rpc, sleep: async () => {}, secondAttempt: 'strict' };
  const sa = { name: 'Second settlement attempt after the poll ran out (the committed text\'s rule)', instance: 'local, pursekeeper/api 1947e59, deps.secondAttempt strict, poll budget 1 ms (maxTimeoutSeconds 0.001), no wait before the first poll', block_hash: b2.hash, request: body2, steps: [] };
  out.second_attempt = sa;
  const step = async (label, fn) => { const t0 = Date.now(); const r = strip(await fn()); const bi = await rpc({ action: 'block_info', json_block: 'true', hash: b2.hash }); sa.steps.push({ label, at: new Date(t0).toISOString(), ms: Date.now() - t0, response: r, node_confirmed_after: bi.error ? bi.error : bi.confirmed }); console.error(label.padEnd(34), r.success === true ? 'SUCCESS' : (r.errorReason || r.invalidReason || (r.isValid ? 'isValid' : '?')), r.legacyReason || '', r.transaction || '', '| node confirmed:', bi.error || bi.confirmed); save(out); return r; };
  const t0 = Date.now();
  const a1 = await step('attempt 1: /settle', () => fac.settleRequest(body2, deps));
  if (a1.errorReason !== 'settlement_pending') { console.error('attempt 1 did not end pending; stopping'); save(out); return; }
  await step('attempt 1b: /settle at once', () => fac.settleRequest(body2, deps));
  let conf = null; for (let i = 0; i < 120; i++) { const bi = await rpc({ action: 'block_info', json_block: 'true', hash: b2.hash }); if (bi.confirmed === 'true') { conf = Date.now() - t0; break; } await new Promise(r => setTimeout(r, 250)); }
  sa.confirmed_ms_after_attempt_1_started = conf;
  await step('attempt 2: /verify after confirmation', () => fac.verifyRequest(body2, deps));
  await step('attempt 2: /settle after confirmation', () => fac.settleRequest(body2, deps));
  await step('attempt 3: /settle again', () => fac.settleRequest(body2, deps));
  const bi = await rpc({ action: 'block_info', json_block: 'true', hash: b2.hash });
  sa.block_info_final = { confirmed: bi.confirmed, height: bi.height, amount: bi.amount, subtype: bi.subtype, block_account: bi.block_account, local_timestamp: bi.local_timestamp };
  const info2 = await rpc({ action: 'account_info', account: payer, representative: 'true', include_confirmed: 'true' });
  out.account_info_after = { frontier: info2.frontier, confirmed_frontier: info2.confirmed_frontier, balance: info2.balance, block_count: info2.block_count };
  // --- Part D: the Part B blocks are dead now
  out.fresh_after_frontier_moved = [];
  for (const f of out.fresh) { const res = await post(FAC + '/verify', f.verify_request); out.fresh_after_frontier_moved.push({ id: f.id, now_code: res.body.invalidReason, legacy_reason: res.body.legacyReason }); console.error('after', f.id, res.body.invalidReason); }
  save(out);
  try { fs.unlinkSync(process.env.BROADCAST_FILE); } catch {}
  try { fs.unlinkSync(process.env.BROADCAST_FILE + '.bak'); } catch {}
})().catch(e => { console.error('FAILED', e.message); process.exit(1); });
function rpc0(u, body) { return fetch(u, { method: 'POST', body: JSON.stringify(body), headers: { 'content-type': 'application/json' } }).then(r => r.json()); }
