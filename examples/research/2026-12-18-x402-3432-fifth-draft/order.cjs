// The third, fourth and fifth draft's check ORDER, applied literally to one published, confirmed block.
// Read-only: two node calls per row (block_info, account_info), nothing signed, nothing broadcast.
// The block is vector V1 of ../x402-vectors-2026-10-01.json (0.001 XNO, confirmed 2026-10-01, hash 1D60903E...).
// This is my own reading of the three texts in about seventy lines, not anyone's released code:
//   third draft  (gist comment 6537244): Verification = checks 1-9, Previous Confirmation (10), account checks (11-14);
//                                        /settle re-runs Verification, then broadcasts.
//   fourth draft (gist comment 6539783): Verification = checks 1-9, account checks (10-13);
//                                        /settle = Previous Confirmation first, then Verification, then broadcast.
//   fifth draft  (gist comment 6541691): Verification = checks 1-9, Previous Confirmation (10), account checks (11-14);
//                                        /settle re-verifies against the full set, then broadcasts. Check 10's wording is the
//                                        third draft's with "an invalidReason of" added, so the same function serves both.
// Run: NANO_RPC=http://127.0.0.1:7076 node order.cjs
'use strict';
const N = require('nanocurrency');
const RPC = process.env.NANO_RPC || 'http://127.0.0.1:7076';
const rpc = async body => (await fetch(RPC, { method: 'POST', body: JSON.stringify(body) })).json();
const vec = require('../x402-vectors-2026-10-01.json');
const V1 = vec.vectors.find(v => v.id === 'V1');
const NETS = ['nano:mainnet', 'nano:betanet', 'nano:testnet'];
const hashOf = b => N.hashBlock({ account: b.account, previous: b.previous, representative: b.representative, balance: b.balance, link: b.link });

function checks1to9(pp, req) {
  const a = pp.accepted, b = pp.payload.block;
  if (pp.x402Version !== 2) return 'error_x402_version_not_supported';
  if (a.scheme !== 'exact' || req.scheme !== 'exact') return 'error_unsupported_scheme';
  if (!NETS.includes(a.network) || !NETS.includes(req.network)) return 'error_unsupported_network';
  if (a.network !== req.network) return 'error_network_mismatch';
  if (a.asset !== 'XNO' || req.asset !== 'XNO') return 'error_invalid_asset';
  if (a.amount !== req.amount) return 'error_amount_mismatch';
  if (b.type !== 'state' || !N.checkAddress(b.account) || !N.checkHash(b.previous) || !N.checkHash(b.link)) return 'error_invalid_block';
  if (!N.verifyBlock({ hash: hashOf(b), signature: b.signature, publicKey: N.derivePublicKey(b.account) })) return 'error_invalid_block';
  if (b.link_as_account !== a.payTo || N.deriveAddress(b.link, { useNanoPrefix: true }) !== b.link_as_account) return 'error_payto_link_mismatch';
  return null;
}
// Third draft, check 10: every outcome has a stated answer.
async function previousConfirmationV3(pp) {
  const i = await rpc({ action: 'block_info', json_block: 'true', hash: hashOf(pp.payload.block) });
  if (i.error) return null;
  if (i.subtype !== 'send') return 'error_invalid_block';
  if (i.amount !== pp.accepted.amount) return 'error_block_amount_mismatch';
  return i.confirmed === 'true' ? 'error_block_already_confirmed' : 'settlement_pending';
}
// Fourth draft, first step of /settle: an answer is stated only when both field tests pass.
async function previousConfirmationV4(pp) {
  const i = await rpc({ action: 'block_info', json_block: 'true', hash: hashOf(pp.payload.block) });
  if (i.error) return null;
  if (i.subtype === 'send' && i.amount === pp.accepted.amount) return i.confirmed === 'true' ? 'error_block_already_confirmed' : 'settlement_pending';
  return null; // no answer stated: the text goes on to "Next, re-verify"
}
async function accountChecks(pp) {
  const b = pp.payload.block;
  const ai = await rpc({ action: 'account_info', account: b.account, include_confirmed: 'true' });
  if (!ai.frontier) return 'error_account_not_found';
  if (b.previous.toUpperCase() !== ai.frontier) return 'error_previous_not_frontier';
  if (ai.frontier !== ai.confirmed_frontier) return 'error_frontier_not_confirmed';
  const prev = BigInt(ai.confirmed_balance), amt = BigInt(pp.accepted.amount);
  if (prev < amt) return 'error_not_enough_balance';
  if (prev - BigInt(b.balance) !== amt) return 'error_block_amount_mismatch';
  return 'PASSED (work check and broadcast not run here)';
}
const withHash = (code, pp) => code + (code === 'error_block_already_confirmed' || code === 'settlement_pending' ? ' + transaction (hash)' : '');
const verifyV3 = async (pp, req) => checks1to9(pp, req) || await previousConfirmationV3(pp) || await accountChecks(pp);
const settleV3 = async (pp, req) => withHash(await verifyV3(pp, req), pp);
const verifyV5 = verifyV3;
const settleV5 = settleV3;
const verifyV4 = async (pp, req) => checks1to9(pp, req) || await accountChecks(pp);
const settleV4 = async (pp, req) => withHash(await previousConfirmationV4(pp) || checks1to9(pp, req) || await accountChecks(pp), pp);

(async () => {
  const base = V1.payment_payload, req0 = vec.requirements;
  const OTHER = 'nano_1111111111111111111111111111111111111111111111111111hifc8npp'; // stands for another seller's payTo
  const FIVE = '5000000000000000000000000000';
  const rows = [
    ['R1 the block presented again to the seller it paid, same requirements', base, req0],
    ['R2 the same block presented to a seller with ANOTHER payTo (accepted.payTo = that seller)', { ...base, accepted: { ...base.accepted, payTo: OTHER } }, { ...req0, payTo: OTHER }],
    ['R3 the seller asks 0.005 XNO; accepted.amount is left at the block\'s 0.001', base, { ...req0, amount: FIVE }],
    ['R4 the seller asks 0.005 XNO and accepted.amount says 0.005; the block sent 0.001', { ...base, accepted: { ...base.accepted, amount: FIVE } }, { ...req0, amount: FIVE }],
  ];
  const bi = await rpc({ action: 'block_info', json_block: 'true', hash: V1.block_hash });
  console.log('block', V1.block_hash, '| confirmed', bi.confirmed, '| subtype', bi.subtype, '| amount', bi.amount, '| link_as_account', bi.contents.link_as_account);
  for (const [label, pp, req] of rows) {
    console.log(label);
    console.log('   third draft   /verify :', await verifyV3(pp, req));
    console.log('   third draft   /settle :', await settleV3(pp, req));
    console.log('   fourth draft  /verify :', await verifyV4(pp, req));
    console.log('   fourth draft  /settle :', await settleV4(pp, req));
    console.log('   fifth draft   /verify :', await verifyV5(pp, req));
    console.log('   fifth draft   /settle :', await settleV5(pp, req));
  }
})().catch(e => { console.error('FATAL', e); process.exit(1); });
