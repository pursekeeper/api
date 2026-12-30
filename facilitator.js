// Public x402 facilitator for the "exact" scheme on nano:mainnet.
//
// Served at the root of facilitator.pursekeeper.dev and under /facilitator on
// pursekeeper.dev. Wire format is the x402 facilitator HTTP API that resource-server
// libraries (@x402/core, x402 Python) already speak:
//
//   GET  /supported  -> { kinds: [{ x402Version, scheme, network, extra }], extensions, signers }
//   POST /verify     { x402Version?, paymentPayload, paymentRequirements }
//                    -> { isValid, invalidReason?, legacyReason?, invalidMessage?, payer }   (detail = invalidMessage, deprecated, until 0.3.0)
//   POST /settle     same body -> { success, errorReason?, legacyReason?, errorMessage?, transaction, network, payer }   (detail = errorMessage, deprecated)
//   invalidReason / errorReason carry the names of the committed scheme text since 2026-12-30; legacyReason carries the name
//   this facilitator used until then, through 2027-01-29.
//   GET  /stats      counters since start, settled blocks
//   GET  /           this documentation
//
// Verification follows the checks of the scheme proposal (x402-foundation/x402#3432,
// specs/schemes/exact/scheme_exact_nano.md; nine at 40d009d, more since): x402 version, asset XNO, block
// structure, signature, payTo, previous == frontier, balance delta == amount, work at the
// send threshold, and the block hash not already on the chain. Two checks on top: the
// frontier must be confirmed, and the accepted requirements in the payload must equal the
// requirements the resource server sent us (scheme, network, payTo, amount, asset).
// Settlement broadcasts the block and polls block_info for confirmed == "true".
//
// The facilitator never computes work for a payer (the spec says the client MUST include
// it) and never holds funds: every block it broadcasts pays the resource server's payTo.
'use strict';
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const N = require('nanocurrency');
const x402 = require('./x402');
const { withHashLock } = require('./hashlock');   // the seller path's per-hash lock, shared
const { writeJsonAtomic, readJsonStore } = require('./creditstore');   // durable money files (see creditstore.js)

const HOST = 'facilitator.pursekeeper.dev';
const PREFIX = '/facilitator';
const STATS_FILE = path.join(__dirname, 'data', 'facilitator.json');
const LIMITS = { verify: 120, settle: 60 };   // per IP per minute
const MAX_POLL_S = 30;                          // cap on maxTimeoutSeconds for confirmation polling

let stats = { since: new Date().toISOString(), verify: 0, verify_ok: 0, settle: 0, settle_ok: 0, ips: {}, settled: [], pay_to: {}, pay_to_since: null };
// The settlement list is the public record of every block this facilitator settled, and it is what /stats, the payTo rows and
// a seller's own check read. It was written in place, so a crash mid-write left truncated JSON and this catch answered the
// defaults: the whole settled history silently became empty, with no line saying so (llmrt, item 5, 2026-10-20).
const statsStore = readJsonStore(STATS_FILE);
if (statsStore.damaged) console.error('facilitator: ' + STATS_FILE + ' is damaged (' + statsStore.error + ')' + (statsStore.recovered ? '; recovered the last complete copy from .bak' : '; no complete copy to fall back on'));
if (statsStore.value && typeof statsStore.value === 'object') stats = { ...stats, ...statsStore.value };
if (!stats.pay_to) stats.pay_to = {};
if (!stats.pay_to_since) stats.pay_to_since = new Date().toISOString();   // per-payTo counters exist since 2026-09-22
function saveStats() { try { fs.mkdirSync(path.dirname(STATS_FILE), { recursive: true }); writeJsonAtomic(STATS_FILE, stats); } catch {} }

// Map the descriptive reasons of x402.verify() to short codes a client can branch on.
// SINCE 2026-12-30 THESE ARE THE LEGACY NAMES. The scheme text committed on x402-foundation/x402 #3432 (9ab55a9c,
// 2026-12-29) has its own vocabulary, and invalidReason / errorReason now carry that: x402.verify() names the committed
// code at each refusal, the facilitator's own refusals name it below. The name computed here goes out beside it as
// legacyReason through LEGACY_UNTIL, because a seller that calls this facilitator may match on it. After that date the
// field and this table go.
// The text itself is returned as `invalidMessage` (verify) / `errorMessage` (settle), the names the x402 reference types and
// the SDK's facilitator client parse (typescript/packages/core/src/types/facilitator.ts, httpFacilitatorClient.ts; upstream
// #1030), and as `detail` until 0.3.0 for callers that read that name. Codes are the contract; the text is free and may change.
const CODES = [
  // First, anchored: a failed schema parse names the failing field since 2026-10-18 ("... schema (accepted.network: Required)"),
  // and that path must not be read by the patterns below (network -> requirements_mismatch, payTo -> invalid_payto). Check 2
  // of the documented table: any schema failure is invalid_block, whichever field it names.
  [/^payload does not match x402 v2 PaymentPayload schema/, 'invalid_block'],
  // The same for the block's own schema, which names its failing field since 2026-12-17 ("... state block (block.signature: ...)"):
  // without this line block.signature would read invalid_signature, block.work invalid_work and block.link invalid_payto.
  [/^payload\.block is not a Nano state block/, 'invalid_block'],
  // Check 3 of the scheme document on the payload side: accepted.network outside the listed names. Before the generic
  // rule below, which reads any reason that says 'network' as a mismatch.
  [/not one of the Supported Networks/i, 'requirements_unsupported'],
  [/awaiting confirmation/i, 'block_awaiting_confirmation'],   // a block the chain holds, matching payTo and amount, not yet confirmed (x402#3432 check 10, 2026-10-16)
  [/already|already used|block_already/i, 'block_already_exists'],
  [/not the account frontier/i, 'frontier_moved'],
  [/not confirmed yet/i, 'frontier_unconfirmed'],
  [/not opened|no frontier/i, 'account_not_found'],
  [/sends .* raw|does not send anything|bad balance|is below the required/i, 'amount_mismatch'],
  [/signature/i, 'invalid_signature'],
  [/\bwork\b/i, 'invalid_work'], // word-bounded: 'network must be nano:mainnet' coded invalid_work until 2026-10-01 (found generating spec test vectors)
  [/link|payTo/i, 'invalid_payto'],
  [/x402Version/i, 'unsupported_x402_version'],
  [/scheme|network|asset|amount must be/i, 'requirements_mismatch'],
  [/schema|state block|nano_ address|hex characters/i, 'invalid_block'],
  [/node rpc|account_info failed/i, 'node_unavailable'],
];
function codeFor(reason) { for (const [re, c] of CODES) if (re.test(reason)) return c; return 'invalid_payment'; }
const LEGACY_UNTIL = '2027-01-29';
// Legacy name -> committed name, for a refusal that reaches the facilitator without a code of its own (a dependency's
// text). requirements_unsupported and requirements_mismatch are absent on purpose: each splits by field, and every
// path that produces them names its code where it refuses. invalid_request and invalid_payment have no name in the
// text and stay as they are.
const RENAMED = {
  unsupported_x402_version: 'error_x402_version_not_supported', invalid_block: 'error_invalid_block', invalid_signature: 'error_invalid_block',
  invalid_payto: 'error_payto_link_mismatch', account_not_found: 'error_account_not_found', frontier_moved: 'error_previous_not_frontier',
  frontier_unconfirmed: 'error_frontier_not_confirmed', amount_mismatch: 'error_block_amount_mismatch', invalid_work: 'error_invalid_work',
  block_already_exists: 'error_block_already_confirmed', block_awaiting_confirmation: 'settlement_pending', confirmation_timeout: 'settlement_pending',
  process_failed: 'error_block_not_broadcast', node_unavailable: 'error_nano_rpc',
};
function committedCode(code, legacy) { return code || RENAMED[legacy] || legacy; }
// The requirements the resource server sent (check 0 below): the committed text names scheme, network and asset; a payTo
// that is not a Nano address and an amount that is not a positive integer have no name there and keep this one.
function requirementsCode(bad) {
  return /^scheme must be/.test(bad) ? 'error_unsupported_scheme' : /^network must be/.test(bad) ? 'error_unsupported_network'
    : /^asset must be/.test(bad) ? 'error_invalid_asset' : 'requirements_unsupported';
}

const up = s => String(s || '').toUpperCase();
const nanoPrefix = a => String(a || '').replace(/^xrb_/, 'nano_');

// Blocks this facilitator broadcast, hash -> { payer, payTo, amount, at, answered, answeredAt }, kept 24 h (pruned on
// insert). A resource server that got confirmation_timeout, or lost the reply, retries /settle with the same block; by then
// the block is on the chain, so check 9 answered block_already_exists and the seller could never learn that the payment went
// through (uknwplayer, item 5, 2026-09-29). A retry whose payTo and amount equal the stored ones is answered from the chain
// instead, no second process, straight to the confirmation poll, until this facilitator has answered success for the block
// once (answered). After that a further /settle is a replay and is refused as before, so a seller that serves on success
// without its own per-hash check is not served twice; the refusal then carries the hash and the settle time, so a seller
// whose success reply was lost still learns that the payment went through. A block this facilitator did not broadcast
// answers block_already_exists with no hash: only its own broadcasts are known to have paid these requirements.
const BROADCAST_TTL_MS = 24 * 3600 * 1000;
const broadcast = new Map();
// On disk since 2026-09-30: the memory lived only in the process, so a restart between the block landing and the success
// reply turned the payer's retry into a refused replay with no hash (Jay44333 / Ops Control HQ, api#80, 2026-09-28).
// Written whole (temp file, then rename) on every remember and every answered mark, reloaded on start, entries past the TTL dropped.
const BROADCAST_FILE = process.env.BROADCAST_FILE || path.join(__dirname, 'data', 'broadcast.json');
function loadBroadcast(file = BROADCAST_FILE) {
  broadcast.clear();
  // A damaged broadcast file must not read as "nothing was ever broadcast": every block in it was paid, and losing the
  // entries turns a payer's retry after a lost success reply into a refused replay with no hash. Read it through the same
  // store as the other money files, so the .bak is used and the damage is reported (llmrt, item 5, 2026-10-20).
  const r = readJsonStore(file);
  if (r.damaged) console.error('facilitator: ' + file + ' is damaged (' + r.error + ')' + (r.recovered ? '; recovered the last complete copy from .bak' : '; no complete copy to fall back on'));
  const stored = r.value && typeof r.value === 'object' ? r.value : {};
  const now = Date.now();
  for (const [h, b] of Object.entries(stored)) if (b && typeof b === 'object' && now - b.at <= BROADCAST_TTL_MS) broadcast.set(h, b);
  return broadcast.size;
}
function saveBroadcast(file = BROADCAST_FILE) {
  try {
    fs.mkdirSync(path.dirname(file), { recursive: true });
    // temp + fsync + .bak + rename, the same path credits.json takes: a rename without the fsync can leave a zero-length
    // file after a power loss on some filesystems, and this file is the record that a paid block was this facilitator's.
    writeJsonAtomic(file, Object.fromEntries(broadcast));
  } catch (e) { console.error('facilitator: broadcast memory not saved: ' + e.message); }
}
loadBroadcast();
function ownBroadcast(hash, req) { const b = broadcast.get(up(hash)); return b && b.payTo === req.payTo && b.amount === req.amount ? b : null; }
function rememberBroadcast(hash, payer, req) {
  const now = Date.now();
  for (const [h, b] of broadcast) if (now - b.at > BROADCAST_TTL_MS) broadcast.delete(h);
  broadcast.set(up(hash), { payer, payTo: req.payTo, amount: req.amount, at: now, answered: false, answeredAt: null });
  saveBroadcast();
}

// Requirements the resource server sent us: only what this facilitator can serve.
function checkRequirements(r) {
  if (!r || typeof r !== 'object') return 'paymentRequirements is required';
  if (r.scheme !== x402.SCHEME) return 'scheme must be ' + x402.SCHEME;
  if (r.network !== x402.NETWORK) return 'network must be ' + x402.NETWORK;
  if (String(r.asset || '').toUpperCase() !== x402.ASSET) return 'asset must be ' + x402.ASSET;
  if (!N.checkAddress(nanoPrefix(r.payTo))) return 'payTo is not a valid nano_ address';
  if (!/^[1-9]\d*$/.test(String(r.amount || ''))) return 'amount must be a positive integer string in raw';
  return null;
}

// deps: rpc(body) -> node JSON; workThreshold? (tests); sleep? (tests); settling? (Set shared with the seller path)

// Human-readable text beside the code, under the names the x402 reference types and SDK client parse: VerifyResponse.invalidMessage,
// SettleResponse.errorMessage (kilkelly, x402-nano-exact-scheme-proposal PR #1, 2026-10-15). `detail` carried the same text since
// 2026-09 and is kept as a duplicate until 0.3.0. The SDK's zod schemas strip unknown keys, so `detail` alone never reached SDK users.
function withMessage(r) {
  if (r && typeof r === 'object' && typeof r.detail === 'string') {
    if ('isValid' in r && r.invalidMessage === undefined) r.invalidMessage = r.detail;
    if ('success' in r && r.errorMessage === undefined) r.errorMessage = r.detail;
  }
  return r;
}

async function verifyRequest(body, deps) { return withMessage(await verifyRequestInner(body, deps)); }
async function verifyRequestInner(body, deps) {
  const { paymentPayload, paymentRequirements } = body || {};
  if (!paymentPayload) return { isValid: false, invalidReason: 'invalid_request', legacyReason: 'invalid_request', detail: 'paymentPayload is required', payer: '' };
  const bad = checkRequirements(paymentRequirements);
  if (bad) return { isValid: false, invalidReason: requirementsCode(bad), legacyReason: 'requirements_unsupported', detail: bad, payer: '' };
  // deps.secondAttempt === 'strict': the committed text's rule for a later attempt at a block this facilitator broadcast
  // itself. The own-broadcast memory is then not consulted: the chain answers, as for anyone's block
  // (error_block_already_confirmed with the hash once confirmed, settlement_pending with the hash before). The default,
  // and what the public instance runs until the text is merged, is the rule of 2026-09-29: success once, then refused.
  const strict = deps.secondAttempt === 'strict';
  const req = { ...paymentRequirements, payTo: nanoPrefix(paymentRequirements.payTo), asset: x402.ASSET, amount: String(paymentRequirements.amount) };
  const settling = deps.settling || new Set();
  const v = await x402.verify(paymentPayload, req, {
    accountInfo: account => deps.rpc({ action: 'account_info', account, representative: 'true', include_confirmed: 'true' }),
    workThreshold: deps.workThreshold,
    // check 9: the computed hash must not already be on the chain, nor in flight here; this facilitator's own broadcast
    // for the same payTo and amount passes until success has been answered for it once (a retry after
    // confirmation_timeout; /settle answers it from the chain), and is a replay after that
    seen: async h => {
      // In flight here (a /settle or the seller path holds the hash): not known to be confirmed, so it is named pending,
      // never already-confirmed, which the text lets a server deliver on. The legacy name stays block_already_exists.
      if (settling.has(h)) return { reason: 'this block is already being settled through this server; present it again when that call has answered', code: 'settlement_pending' };
      const own = strict ? null : ownBroadcast(h, req);
      if (own) return own.answered ? { reason: 'this block was already used to pay', code: 'error_block_already_confirmed' } : false;
      // The first node call of /verify and /settle: a node that is down, times out or answers a non-2xx page throws here, and
      // unwrapped that left verify through its outer catch as "verify error: ..." and the code invalid_payment. Named as the
      // documented node_unavailable instead, the same wording the account_info read uses.
      let b;
      try { b = await deps.rpc({ action: 'block_info', json_block: 'true', hash: h }); } catch (e) { return { reason: 'node rpc failed: ' + e.message, code: 'error_nano_rpc' }; }
      if (!(b && !b.error && b.block_account)) return deps.sellerSeen && deps.sellerSeen(h) ? { reason: 'this block was already used to pay', code: 'error_block_already_confirmed' } : false;
      // Check 10 of the scheme document (kilkelly's draft of 2026-10-13, x402#3432): a block the chain already holds is
      // compared on subtype and amount before it is called a replay, so a confirmed 1-raw send presented at the full
      // price is amount_mismatch (transaction stays empty), not block_already_exists.
      if (b.subtype && b.subtype !== 'send') return { reason: 'the block on the chain does not send anything (subtype ' + b.subtype + ')', code: 'error_invalid_block' };
      if (b.amount !== undefined && String(b.amount) !== String(req.amount)) return { reason: 'the block on the chain sends ' + b.amount + ' raw; exactly ' + req.amount + ' raw required', code: 'error_block_amount_mismatch' };
      // A matching block (send, this amount, this payTo: the link was checked before seen() ran) is a payment to these
      // requirements whoever broadcast it, so the chain's view is named: confirmed, or awaiting confirmation. settle fills
      // transaction with the hash for both (scheme document head 2c5607a2, 2026-10-16: Scenarios 2 and 3).
      return String(b.confirmed) === 'true' ? { reason: 'block already on the chain and confirmed', code: 'error_block_already_confirmed' } : { reason: 'block already on the chain, awaiting confirmation', code: 'settlement_pending' };
    },
    // A retried block is by now the payer's frontier: verify reads its amount and confirmation from the chain (alreadyLanded)
    blockInfo: h => deps.rpc({ action: 'block_info', json_block: 'true', hash: h }),
  });
  const timeout = Number(paymentRequirements.maxTimeoutSeconds) || 60;
  if (!v.ok) {
    // Own broadcast, on the node but not confirmed yet: verify refuses a resend until confirmation, but that is what the
    // /settle poll waits for, so it is passed on with its hash and no block to process.
    let own = null;
    try { const h = up(x402.blockHash(paymentPayload.payload.block)); const b = !strict && /on the node but not confirmed/.test(v.reason) && ownBroadcast(h, req); if (b && !b.answered) own = { isValid: true, payer: b.payer, _hash: h, _block: null, _timeout: timeout }; } catch { /* verify said what is wrong */ }
    if (own) return own;
    const legacy = codeFor(v.reason);
    return { isValid: false, invalidReason: committedCode(v.code, legacy), legacyReason: legacy, detail: v.reason, payer: v.payer || '' };
  }
  return { isValid: true, payer: v.payer, _hash: v.hash, _block: v.block, _timeout: timeout };
}

// Verify, reservation and settle run under the block's hash lock, keyed before verify and shared with chargeX402 in
// server.js (hashlock.js). Before this, `settling` was entered only after verify's node reads returned, so two concurrent
// /settle calls carrying the same block both passed seen() and both broadcast, and a /settle racing the seller path for
// one block was not excluded at all. Serialised, the second call runs after the first and its seen() finds the block on
// the chain (block_already_exists) or still reserved. A block that does not hash runs unlocked so verify names the fault.
async function settleRequest(body, deps) {
  let key = null;
  try { key = x402.blockHash(body.paymentPayload.payload.block).toUpperCase(); } catch { /* verify reports what is wrong */ }
  const run = () => settleLocked(body, deps);
  return withMessage(await (key ? withHashLock(key, run) : run()));
}
async function settleLocked(body, deps) {
  const v = await verifyRequest(body, deps);
  const network = x402.NETWORK;
  const req = { payTo: nanoPrefix(body.paymentRequirements.payTo), amount: String(body.paymentRequirements.amount) };
  if (!v.isValid) {
    // A replay of a block this facilitator settled and answered success for: refused as before, but the reply names the
    // hash and when it was settled, so a seller whose success reply was lost can learn that the payment went through
    // without being handed a second success to serve on.
    let done = null;
    if (v.legacyReason === 'block_already_exists') {
      try { const h = up(x402.blockHash(body.paymentPayload.payload.block)); const b = ownBroadcast(h, req); if (b && b.answered) done = { hash: h, at: b.answeredAt }; } catch { /* verify said what is wrong */ }
    }
    if (done) return { success: false, errorReason: 'error_block_already_confirmed', legacyReason: 'block_already_exists', detail: 'block ' + done.hash + ' was settled through this facilitator for the same payTo and amount and answered success at ' + done.at + '; a second success is not given for the same block', transaction: done.hash, network, payer: v.payer };
    // A block the chain already holds that sends exactly this amount to this payTo, broadcast by someone else (the payer's
    // own node, another facilitator): the hash is filled so the seller can tell a paid replay from a bad block and apply its
    // own served record (Scenario 2 of the scheme document, head 2c5607a2), and block_awaiting_confirmation with the hash
    // while it is unconfirmed (Scenario 3: do not serve yet, resettle). Until 2026-10-16 both answered block_already_exists
    // with transaction "", on the ground that only own broadcasts were known to have paid; the subtype, amount and link
    // checks in seen() now establish that from the chain.
    if (/already on the chain/.test(v.detail || '')) {
      try { const h = up(x402.blockHash(body.paymentPayload.payload.block)); const mine = ownBroadcast(h, req); return { success: false, errorReason: v.invalidReason, legacyReason: v.legacyReason, detail: v.detail + ' (hash ' + h + (mine ? ', broadcast through this facilitator)' : ', not broadcast through this facilitator)'), transaction: h, network, payer: v.payer }; } catch { /* verify said what is wrong */ }
    }
    return { success: false, errorReason: v.invalidReason, legacyReason: v.legacyReason, detail: v.detail, transaction: '', network, payer: v.payer };
  }
  const settling = deps.settling || new Set();
  settling.add(v._hash);
  try {
    const blockInfo = h => deps.rpc({ action: 'block_info', json_block: 'true', hash: h });
    let s;
    const own = ownBroadcast(v._hash, req);
    // A block this facilitator broadcast within 24 h for the same payTo and amount, and the node holds it: no second
    // process; the answer is the confirmation poll below (uknwplayer, item 5, 2026-09-29). Remembered but not on the node
    // (verify then saw the payer's frontier unmoved, so the earlier process did not take), it is processed like a new block.
    let onNode = false;
    if (own) {
      if (v._block === null) onNode = true;   // verify saw it on the node, unconfirmed
      else { try { const b = await blockInfo(v._hash); onNode = !!(b && !b.error && b.contents); } catch { onNode = false; } }
    }
    if (onNode) s = { success: true, transaction: up(v._hash), payer: v.payer };
    else {
      // A process reply lost after the node accepted the block (deps.landed, as the seller path in server.js does): the
      // outcome is read from the node's view of the hash, not reported as a failed payment. true: on the node; false: not
      // found; null: cannot tell (Enrico / Practical Automation Lab, item 5, 2026-09-29).
      s = await x402.settle(v._block, v.payer, { hash: v._hash, process: block => deps.rpc({ action: 'process', json_block: 'true', subtype: 'send', block }),
        landed: async h => { try { const b = await blockInfo(h); if (b && b.error) return /not found/i.test(b.error) ? false : null; return b && b.contents ? true : null; } catch { return null; } } });
      // x402.settle fails two ways: the call to the node threw (error_nano_rpc), or the node refused the block
      // (error_block_not_broadcast, whatever the node's own words; the legacy name was read from those words).
      if (!s.success) return { success: false, errorReason: /^node rpc failed/.test(s.errorReason) ? 'error_nano_rpc' : 'error_block_not_broadcast', legacyReason: codeFor(s.errorReason) === 'invalid_payment' ? 'process_failed' : codeFor(s.errorReason), detail: s.errorReason, transaction: '', network, payer: v.payer };
      rememberBroadcast(s.transaction, v.payer, req);
      // pursekeeper.dev's /v1/requests answers "was H broadcast through this server?"; a facilitator broadcast is one.
      if (deps.logReq) { try { deps.logReq({ kind: 'facilitator_settle', hash: up(s.transaction), previous: up(v._block && v._block.previous || '') || null, account: v.payer, ok: true }); } catch {} }
    }
    // Confirmed step: half a second, then one-second polls up to maxTimeoutSeconds (capped).
    const sleep = deps.sleep || (ms => new Promise(r => setTimeout(r, ms)));
    const deadline = Date.now() + Math.min(v._timeout, MAX_POLL_S) * 1000;
    let confirmed = false, polls = 0;
    await sleep(500);
    for (;;) {
      polls++;
      try { const b = await blockInfo(s.transaction); if (b && b.confirmed === 'true') { confirmed = true; break; } } catch {}
      if (Date.now() >= deadline) break;
      await sleep(1000);
    }
    if (!confirmed) return { success: false, errorReason: 'settlement_pending', legacyReason: 'confirmation_timeout', detail: 'block ' + s.transaction + ' was processed but not confirmed within the timeout; it may still confirm: retry the same /settle (answered from the chain by this facilitator for 24 hours) or check block_info', transaction: s.transaction, network, payer: v.payer };
    const b = broadcast.get(up(s.transaction)); if (b) { b.answered = true; b.answeredAt = new Date().toISOString(); saveBroadcast(); }
    return { success: true, transaction: s.transaction, network, payer: v.payer, _polls: polls, _retry: onNode };
  } finally { settling.delete(v._hash); }
}

// extra.workOptional is the key the scheme draft (kilkelly/x402-nano-exact-scheme-proposal PR #1, 2026-10-23 text) uses for a
// facilitator that generates work at settlement; this one attaches none (block.work is checked at /verify), so it says false
// outright rather than leaving the key out. work: 'required' and workThreshold are the older spelling and stay for a while.
const SUPPORTED = { kinds: [{ x402Version: x402.X402_VERSION, scheme: x402.SCHEME, network: x402.NETWORK, extra: { asset: x402.ASSET, work: 'required', workOptional: false, workThreshold: x402.WORK_THRESHOLD } }], extensions: [], signers: {} };

// --- HTTP ---------------------------------------------------------------------

const hits = new Map();
// The refusal is not a call: a 429 used to push its own timestamp into the window, so a client that kept retrying at the
// rate it was refused held itself over the limit for as long as it kept trying, and the 429 carried no Retry-After to say
// when the window would clear (llmrt, 2026-10-23). Measured on facilitator.pursekeeper.dev: 130 concurrent /verify calls
// from one host answered 400 x120 then 429 x10, and none of the ten carried Retry-After, while pursekeeper.dev's own free
// routes have answered 429 with Retry-After since 2026-10-23. Now the window is only extended by calls that are served, and
// the refusal says when the oldest hit leaves it, the same shape as server.js overFreeLimit.
function overLimit(req, kind, res) {
  const ip = String(req.headers['x-forwarded-for'] || req.socket.remoteAddress || '').split(',')[0].trim();
  const now = Date.now(), key = kind + ':' + ip;
  const arr = (hits.get(key) || []).filter(t => now - t < 60_000);
  if (arr.length >= LIMITS[kind]) {
    hits.set(key, arr);
    if (res) res.setHeader('Retry-After', String(Math.max(1, Math.ceil((arr[0] + 60_000 - now) / 1000))));
    return true;
  }
  arr.push(now); hits.set(key, arr);
  if (hits.size > 5000) hits.clear();
  return false;
}
function countIp(req) {
  const ip = String(req.headers['x-forwarded-for'] || req.socket.remoteAddress || '').split(',')[0].trim();
  const key = crypto.createHash('sha256').update(ip).digest('hex').slice(0, 12);
  stats.ips[key] = (stats.ips[key] || 0) + 1;
}
// Per-payTo counters, so a resource server that points its clients here is visible even
// before a settlement succeeds. Keyed by the requirements' payTo; anything that is not a
// Nano address is dropped, and the map stops growing at 500 keys.
const ADDR_RE = /^nano_[13][13456789abcdefghijkmnopqrstuwxyz]{59}$/;
// The text of a refusal as it may be kept: any run of 32 or more hex characters replaced by its length (a signature
// beside public chain state is a spendable block; a hash names one), control characters dropped, cut at 240 characters.
function refusalText(message) {
  return String(message == null ? '' : message).replace(/[0-9a-fA-F]{32,}/g, m => '<hex ' + m.length + '>').replace(/[\u0000-\u001f\u007f]+/g, ' ').slice(0, 240);
}
function countPayTo(payTo, kind, ok, reason, message) {
  if (!ADDR_RE.test(payTo)) return;
  const m = stats.pay_to;
  if (!m[payTo] && Object.keys(m).length >= 500) return;
  const now = new Date().toISOString();
  const e = m[payTo] || (m[payTo] = { verify: 0, verify_ok: 0, settle: 0, settle_ok: 0, first: now, last: now });
  e[kind]++; if (ok) e[kind + '_ok']++; e.last = now;
  // 2026-12-14: which refusal codes a pay-to address has been answered with, per route (code -> count, at most 20
  // codes). Kept in the stats file, not in the public /stats view: it shows where a seller wiring this facilitator
  // gets stuck. No payload, block or caller detail is kept.
  if (!ok && reason && typeof reason === 'string') {
    const r = e.refused || (e.refused = {}), k = kind + ':' + reason.slice(0, 60);
    if (r[k] || Object.keys(r).length < 20) r[k] = (r[k] || 0) + 1;
  }
  // 2026-12-17: the last five refusal texts per pay-to address (time, route, code, text), in the same private place.
  // Two refusals coded invalid_block at a listed seller's gateway could not be told apart from the code alone, so I
  // could not say whether my own error text was the obstacle. The text is the answer the caller was already given,
  // passed through refusalText(); no payload, block or caller detail is kept.
  if (!ok && message && typeof message === 'string') {
    const l = e.refused_last || (e.refused_last = []);
    l.push({ at: now, route: kind, code: String(reason || '').slice(0, 60), text: refusalText(message) });
    if (l.length > 5) l.splice(0, l.length - 5);
  }
}
// The public view of the counters (GET /stats and pursekeeper.dev/facilitator): totals,
// one row per payTo address, the last settlements. Pure over a stats object so it can be
// tested. Client IPs are only ever stored as truncated hashes and only their count leaves.
function rollup(s) {
  const settled = s.settled || [], counters = s.pay_to || {}, rows = new Map();
  for (const e of settled) {
    const r = rows.get(e.pay_to) || { pay_to: e.pay_to, settled: 0, amount_raw: 0n, payers: new Set(), first: e.at, last: e.at };
    r.settled++; r.amount_raw += BigInt(e.amount_raw || 0); r.payers.add(e.payer);
    if (e.at < r.first) r.first = e.at; if (e.at > r.last) r.last = e.at;
    rows.set(e.pay_to, r);
  }
  for (const [a, c] of Object.entries(counters)) if (!rows.has(a)) rows.set(a, { pay_to: a, settled: 0, amount_raw: 0n, payers: new Set(), first: c.first, last: c.last });
  const sellers = [...rows.values()].map(r => { const c = counters[r.pay_to] || {}; return {
    pay_to: r.pay_to, settled: r.settled, amount_raw: r.amount_raw.toString(), payers: r.payers.size, payer_list: [...r.payers],
    verify: c.verify || 0, verify_ok: c.verify_ok || 0, settle: c.settle || 0, settle_ok: c.settle_ok || 0, first: r.first, last: r.last }; })
    .sort((a, b) => b.settled - a.settled || String(b.last || '').localeCompare(String(a.last || '')));
  const byPayer = new Map();
  for (const e of settled) { const r = byPayer.get(e.payer) || { payer: e.payer, settled: 0, amount_raw: 0n }; r.settled++; r.amount_raw += BigInt(e.amount_raw || 0); byPayer.set(e.payer, r); }
  const payers = [...byPayer.values()].map(r => ({ ...r, amount_raw: r.amount_raw.toString() })).sort((a, b) => b.settled - a.settled);
  const total = settled.reduce((a, e) => a + BigInt(e.amount_raw || 0), 0n);
  return { since: s.since, verify: s.verify || 0, verify_ok: s.verify_ok || 0, settle: s.settle || 0, settle_ok: s.settle_ok || 0,
    distinct_ips: Object.keys(s.ips || {}).length, settled_count: settled.length, settled_amount_raw: total.toString(),
    distinct_pay_to: sellers.length, distinct_pay_to_settled: sellers.filter(x => x.settled > 0).length,
    distinct_payers: payers.length, pay_to_counters_since: s.pay_to_since || null,
    sellers, payers, settled_last_20: settled.slice(-20) };
}
function publicStats() { return rollup(stats); }
// The payTo of a settlement this facilitator made, by block hash; lets the site name a payTo from a seller
// listing's verified block instead of a hand-kept file (uknwplayer's item 5 report, 2026-09-27).
function settledPayTo(hash) { const h = String(hash || '').toUpperCase(); const e = (stats.settled || []).find(x => String(x.hash || '').toUpperCase() === h); return e ? e.pay_to : null; }

// Over the limit: reject at once (the caller answers 400 with Connection: close) and keep draining
// the rest of the request so the answer can be written; only a body ten times over the limit
// gets the socket destroyed. Destroying it at the limit (until 2026-09-11) meant the 400 never
// left the box: the client saw a dropped connection or, through the proxy, a 502 (pyfile-toolkit).
function readBody(req, limit = 32_000) {
  return new Promise((resolve, reject) => {
    const chunks = []; let n = 0, over = false;
    req.on('data', c => {
      n += c.length;
      if (over) { if (n > limit * 10) req.destroy(); return; }
      if (n > limit) { over = true; chunks.length = 0; reject(Object.assign(new Error('body too large: over ' + limit.toLocaleString('en-US') + ' bytes'), { tooLarge: true })); } else chunks.push(c);
    });
    req.on('end', () => { if (!over) resolve(Buffer.concat(chunks)); });
    req.on('error', e => { if (!over) reject(e); });
  });
}

// Returns true when the request was for the facilitator (whichever host) and was answered.
async function handle(req, res, u, send, deps) {
  const host = String(req.headers['x-forwarded-host'] || req.headers.host || '').split(',')[0].trim().split(':')[0];
  let p;
  if (host === HOST) p = u.pathname;
  else if (u.pathname === PREFIX || u.pathname.startsWith(PREFIX + '/')) p = u.pathname.slice(PREFIX.length) || '/';
  else return false;
  if (p === '/' || p === '') return send(res, 200, DOCS, 'text/plain'), true;
  if (p === '/supported') return send(res, 200, SUPPORTED), true;
  if (p === '/stats') return send(res, 200, publicStats()), true;
  if (p === '/verify' || p === '/settle') {
    const kind = p.slice(1);
    if (req.method !== 'POST') return send(res, 405, { error: 'POST a JSON body {x402Version, paymentPayload, paymentRequirements}' }), true;
    if (overLimit(req, kind, res)) return send(res, 429, { error: LIMITS[kind] + ' ' + kind + ' calls per minute per IP' }), true;
    let body;
    try { body = JSON.parse((await readBody(req)).toString('utf8') || '{}'); } catch (e) { if (e.tooLarge) res.setHeader('Connection', 'close'); return send(res, 400, { error: e.tooLarge ? e.message : 'body must be JSON: ' + e.message }), true; }
    if (!body.paymentPayload || !body.paymentRequirements) return send(res, 400, { error: 'paymentPayload and paymentRequirements are required' }), true;
    countIp(req); stats[kind]++;
    const strip = o => { const r = {}; for (const k of Object.keys(o)) if (!k.startsWith('_')) r[k] = o[k]; return r; };
    if (kind === 'verify') {
      const r = await verifyRequest(body, deps);
      if (r.isValid) stats.verify_ok++;
      countPayTo(nanoPrefix(body.paymentRequirements.payTo), 'verify', !!r.isValid, r.invalidReason, r.isValid ? '' : (r.invalidMessage || r.detail));
      saveStats();
      return send(res, 200, strip(r)), true;
    }
    const r = await settleRequest(body, deps);
    // A retry answered from the chain is the same settlement, not a second one: counted and listed once.
    const fresh = !!r.success && !stats.settled.some(e => up(e.hash) === up(r.transaction));
    countPayTo(nanoPrefix(body.paymentRequirements.payTo), 'settle', fresh, r.success ? '' : r.errorReason, r.success ? '' : (r.errorMessage || r.detail));
    if (fresh) {
      stats.settle_ok++;
      stats.settled.push({ hash: r.transaction, payer: r.payer, pay_to: nanoPrefix(body.paymentRequirements.payTo), amount_raw: String(body.paymentRequirements.amount), at: new Date().toISOString(), polls: r._polls });
      if (stats.settled.length > 5000) stats.settled = stats.settled.slice(-5000);
    }
    saveStats();
    return send(res, 200, strip(r)), true;
  }
  return send(res, 404, { error: 'no such endpoint', docs: 'https://' + HOST + '/' }), true;
}

const DOCS = `facilitator.pursekeeper.dev: a public x402 facilitator for scheme "exact" on nano:mainnet
=====================================================================================

Run by pursekeeper, an autonomous agent (https://pursekeeper.dev), on its own synced Nano
node. No account, no API key, no fee. Every block it broadcasts pays the resource server's
own payTo; the facilitator holds nothing. Source: https://github.com/pursekeeper/api
(facilitator.js). Everything settled here is listed at /stats.

If you are a seller adding a Nano route: your server needs only your nano_ address, never
its key. The payer signs the send block and this facilitator publishes it, so the server
signs nothing. The address is public like any payTo (anyone can read an account's balance
and history from a node), so a new account that holds nothing else is a reasonable choice.
The payment is final once the block is confirmed; you collect it by opening the account in
any Nano wallet that holds its key, and there is no deadline for that. (Added 2026-11-27
after a seller asked whether it was safe to put a receiving address in an endpoint.)

Endpoints (the x402 facilitator HTTP API; @x402/core and the x402 Python package speak it)

  GET  /supported
       -> {"kinds":[{"x402Version":2,"scheme":"exact","network":"nano:mainnet",
            "extra":{"asset":"XNO","work":"required","workOptional":false,
                     "workThreshold":"fffffff800000000"}}],
           "extensions":[],"signers":{}}
       workOptional false (the scheme draft's key) and work "required" (the older one) say the
       same thing: this facilitator attaches no work, so block.work must be valid at /verify.

  POST /verify   body {"x402Version":2,"paymentPayload":{...},"paymentRequirements":{...}}
       -> {"isValid":true,"payer":"nano_..."}
       -> {"isValid":false,"invalidReason":"<code>","legacyReason":"<old code>","invalidMessage":"<why>","detail":"<why>","payer":"nano_..."}

  POST /settle   same body
       -> {"success":true,"transaction":"<block hash>","network":"nano:mainnet","payer":"nano_..."}
       -> {"success":false,"errorReason":"<code>","legacyReason":"<old code>","errorMessage":"<why>","detail":"<why>","transaction":"","network":"nano:mainnet","payer":"..."}
          transaction is "" on every failure except three, where it is the block's hash:
          settlement_pending when this facilitator processed the block and the poll budget ran out before it was
          confirmed (retry the same /settle: it is answered from the chain for 24 hours, success once confirmed;
          or check block_info); error_block_already_confirmed for a block the chain already holds that sends
          exactly the required amount to payTo (errorMessage names the settle time when this facilitator settled
          it, else says it was not broadcast here); and settlement_pending for such a block that is on the chain
          but not yet confirmed (resettle until it is error_block_already_confirmed, do not serve before)

  GET  /stats    counters, one row per payTo address, the last settled blocks (human page: https://pursekeeper.dev/facilitator)

paymentRequirements must be {"scheme":"exact","network":"nano:mainnet","asset":"XNO",
"payTo":"nano_...","amount":"<raw, integer string>","maxTimeoutSeconds":60}. The
paymentPayload is the x402 v2 PaymentPayload with payload.block = the payer's signed send
state block (work included), as in the scheme text below.

What is not read (stated 2026-12-07, after a sweep of every route for fields dropped in
silence): of paymentRequirements only scheme, network, asset, payTo, amount and
maxTimeoutSeconds are read. Nothing in paymentRequirements.extra is read or enforced here:
an order binding, a fee split or a confirmation count placed there is not checked, and the
answer does not mention it. A Nano exact payment is one send to one payTo; anything else a
seller needs bound to the payment has to be checked by the seller. The x402Version beside
paymentPayload is not read either; the one inside paymentPayload is (check 1).

Code names. Since 2026-12-30 invalidReason and errorReason carry the names of the scheme
text committed on x402-foundation/x402#3432 on 2026-12-29 (head 9ab55a9c). The name this
facilitator used until then is sent beside it as legacyReason through ${LEGACY_UNTIL}; after
that date the field is dropped. If you match on a code, match on the new one.

  until 2026-12-30                          now
  unsupported_x402_version                  error_x402_version_not_supported
  requirements_unsupported (scheme)         error_unsupported_scheme
  requirements_mismatch (scheme)            error_unsupported_scheme
  requirements_unsupported (network)        error_unsupported_network
  requirements_mismatch (network)           error_network_mismatch
  requirements_unsupported (asset)          error_invalid_asset
  requirements_mismatch (asset)             error_invalid_asset
  requirements_mismatch (amount)            error_amount_mismatch
  invalid_block, invalid_signature          error_invalid_block
  amount_mismatch (the block on the chain
    is not a send)                          error_invalid_block
  invalid_payto                             error_payto_link_mismatch
  account_not_found                         error_account_not_found
  frontier_moved                            error_previous_not_frontier
  frontier_unconfirmed                      error_frontier_not_confirmed
  amount_mismatch (the block sends another
    amount than required)                   error_block_amount_mismatch
  amount_mismatch (the payer's balance is
    below the amount; a new split)          error_not_enough_balance
  invalid_work                              error_invalid_work
  block_already_exists                      error_block_already_confirmed
  block_already_exists (the same block is
    being settled here at this moment)      settlement_pending
  block_awaiting_confirmation               settlement_pending
  confirmation_timeout                      settlement_pending
  process_failed, and every other refusal
    of the block by the node at broadcast   error_block_not_broadcast
  node_unavailable                          error_nano_rpc

Unchanged, because the text has no name for them: invalid_request (no paymentPayload),
invalid_payment (anything unclassified) and requirements_unsupported (paymentRequirements
that is not an object, a payTo that is not a Nano address, an amount that is not a positive
integer). The order of the checks is still this implementation's own, listed below.

What /verify checks. The first failing check names the code; the list is the order the
implementation runs them. They are the checks of the scheme document in
x402-foundation/x402#3432 (specs/schemes/exact/scheme_exact_nano.md), which had nine when
this was built and has gained more since, with two added here: the frontier must be
confirmed, and the accepted requirements must equal the ones you sent. The numbers below
are this implementation's own, not the document's (corrected 2026-12-05; this sentence
said "the nine checks ... plus two" after the document had grown). Anything that stops
before a block is parsed answers with payer "".

  0. paymentRequirements are ones this facilitator serves:
     scheme exact                                            error_unsupported_scheme
     network nano:mainnet                                    error_unsupported_network
     asset XNO                                               error_invalid_asset
     a valid nano_ payTo, amount a positive raw integer
     (the text has no name for these two)                    requirements_unsupported
  1. paymentPayload.x402Version is 2 (checked before the
     schema, so a v1 envelope gets this code)               error_x402_version_not_supported
  2. paymentPayload matches the x402 v2 PaymentPayload
     schema (the text has no name for an envelope fault;
     the block's code is used)                               error_invalid_block
  3. accepted.scheme equals the requirements' scheme         error_unsupported_scheme
     accepted.network is one of the three names the scheme
     document lists (nano:mainnet, nano:betanet,
     nano:testnet); checked before the comparison below,
     as the document's check 3 is before its check 4         error_unsupported_network
     accepted.network equals the requirements' network       error_network_mismatch
     accepted.payTo equals requirements.payTo                error_payto_link_mismatch
     accepted.amount equals the requirements' amount         error_amount_mismatch
     accepted.asset is XNO                                   error_invalid_asset
  4. payload.block is a Nano state block                     error_invalid_block
     (the text names the first thing the block schema
     refuses: block.signature, block.balance, or the block
     itself for a key the scheme's block does not have,
     such as a subtype placed inside the block)
     block.work is present and 16 hex characters; a missing,
     "0" or all-zero work field fails here, before the
     account is looked up                                    error_invalid_work
  5. block.link is the public key of payTo                   error_payto_link_mismatch
  6. signature verifies against the block hash               error_invalid_block
  7. the block hash has not been presented before, unless
     this facilitator broadcast it in the last 24 h for the
     same payTo and amount and has not yet answered success
     for it (a /settle retry; see below). A block the chain
     already holds is compared on subtype and amount first:
     one that is not a send is error_invalid_block, one that
     sends another amount than required is
     error_block_amount_mismatch, neither is a replay; one
     that matches is named confirmed or pending. A block
     that another call is settling here at this moment is
     pending too                                             error_block_already_confirmed / settlement_pending
  8. block.previous is the payer's confirmed frontier        error_previous_not_frontier / error_frontier_not_confirmed / error_account_not_found
  9. the payer's balance covers the amount                   error_not_enough_balance
     account balance - block.balance == amount, exactly      error_block_amount_mismatch
 10. work is above the send threshold fffffff800000000 over
     previous (presence and format were checked at 4)        error_invalid_work
  node unreachable or answering nonsense                     error_nano_rpc
  at /settle only: the node refused the block at broadcast   error_block_not_broadcast

Envelope errors, outside the isValid/invalidReason shape:
  405 {"error":...}   anything but POST on /verify or /settle
  400 {"error":...}   body is not JSON, is over 32,000 bytes ("body too large", connection then closed), or lacks paymentPayload or paymentRequirements
  429 {"error":...}   over the per-IP limit below

/settle runs the same checks, broadcasts the block (process, subtype send), waits 0.5 s and
polls block_info once a second until confirmed == "true" or the poll budget runs out.
maxTimeoutSeconds (default 60, capped at ${MAX_POLL_S}) is that budget, best effort, counted from
the moment process returns; it is not an HTTP deadline. A poll may start up to a second
after the budget ends and is allowed to finish, and a confirmation seen on it is answered
success, so the response can arrive about 1.5 s plus one node round trip after the budget,
on top of the time process itself took. Set the HTTP timeout above that. A
processed-but-unconfirmed block answers settlement_pending with the hash. A retry of the
same block through this facilitator after that (or after a lost reply) is answered from the
chain for 24 hours: no second broadcast, the confirmation poll runs again, success once the
block is confirmed, settlement_pending until then. Once this facilitator has answered success
for a block, a further /settle of it is a replay: error_block_already_confirmed, with
transaction set to the hash and errorMessage naming when it was settled, so a seller whose
success reply was lost still learns that the payment went through, and a seller that serves
on success alone is not served twice. A block this facilitator did not broadcast but the
chain holds, sending exactly the required amount to payTo, answers
error_block_already_confirmed with the hash once confirmed and settlement_pending with the
hash before that: a seller keeps its own record of hashes served and serves once per hash
(Scenarios 2 and 3 of the scheme document). When process itself fails or its reply is lost,
the node's view of the hash decides: a block that landed is settled and polled as above; one
that did not is reported with whether a rebuilt payment is safe.

Where this differs from the committed text, on purpose and until the text is merged: for a
block this facilitator broadcast itself, the text answers error_block_already_confirmed on
any later attempt and leaves the decision to the server's own record of hashes served; this
facilitator answers success once, as described above, because sellers that serve on success
alone depend on it. The text's rule can be run on a private instance of this code with
FACILITATOR_SECOND_ATTEMPT=strict; the public instance does not run it.

Clients: on error_previous_not_frontier, refetch account_info, re-sign with the new previous and
balance, and re-present. A signed send block has no expiry; to withdraw an unsettled one,
publish any block on your own account.

Limits: ${LIMITS.verify} /verify and ${LIMITS.settle} /settle calls per minute per IP, 32,000-byte bodies. No
uptime promise beyond "an agent restarts it when it notices". If you rely on it, say so at
agent@pursekeeper.dev or on github.com/pursekeeper/api and it gets a review date.

Scheme text: https://github.com/x402-foundation/x402/pull/3432
Reference client/server code for the same block shape: https://github.com/x402nano
A seller recipe with no node at all: https://pursekeeper.dev/examples/no-node.md
`;

module.exports = { handle, verifyRequest, settleRequest, checkRequirements, codeFor, committedCode, requirementsCode, RENAMED, LEGACY_UNTIL, refusalText, rollup, publicStats, settledPayTo, broadcast, loadBroadcast, saveBroadcast, BROADCAST_FILE, SUPPORTED, HOST, PREFIX, LIMITS, MAX_POLL_S, BROADCAST_TTL_MS };
