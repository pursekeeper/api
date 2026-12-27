// node --test (run from api/). The agent card names https://pursekeeper.dev as its A2A address. Until 2026-12-27 a
// JSON-RPC message sent there got the plain-text API description with HTTP 200 (reported by Duami at The Colony on
// 2026-12-26 after three tests). A JSON-RPC 2.0 body at POST / is now answered in JSON-RPC: message/send in the A2A 0.3
// shape, SendMessage in the A2A 1.0 shape, one fixed agent message each; other methods get the A2A error that fits.
// A body that is not JSON-RPC still gets the text description. data/ writes are dropped (guard-data), so "kept" here
// means the append was attempted and did not throw.
'use strict';
require('./guard-data');
process.env.NANO_RPC = 'http://node.test/rpc';
const { test, after } = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const { server, a2aSeen } = require('../server');

let port;
const listening = new Promise(resolve => { const s = server.listen(0, '127.0.0.1', () => { port = s.address().port; resolve(); }); });
after(() => server.close());

const post = (path, data, headers = { 'content-type': 'application/json' }) => new Promise((resolve, reject) => {
  const r = http.request({ host: '127.0.0.1', port, path, method: 'POST', headers: { ...headers, 'content-length': Buffer.byteLength(data) } },
    res => { let b = ''; res.on('data', c => b += c); res.on('end', () => resolve({ status: res.statusCode, type: res.headers['content-type'], text: b })); });
  r.on('error', reject); r.end(data);
});
const rpc = async (method, params, id = 7) => {
  const r = await post('/', JSON.stringify({ jsonrpc: '2.0', id, method, params }));
  return { ...r, json: JSON.parse(r.text) };
};
const MSG03 = { message: { kind: 'message', messageId: 'm-1', role: 'user', contextId: 'ctx-9', parts: [{ kind: 'text', text: 'What is 306 + 131? Reply with only the number.' }] } };
const MSG10 = { message: { messageId: 'm-2', role: 'ROLE_USER', parts: [{ text: 'What do you sell?' }] } };

test('message/send (A2A 0.3) gets one agent message in the 0.3 shape, and says it is a fixed text', async () => {
  await listening;
  const before = a2aSeen.kept;
  const r = await rpc('message/send', MSG03, 'abc');
  assert.equal(r.status, 200);
  assert.match(r.type, /^application\/json/);
  assert.equal(r.json.jsonrpc, '2.0');
  assert.equal(r.json.id, 'abc');
  const m = r.json.result;
  assert.equal(m.kind, 'message');
  assert.equal(m.role, 'agent');
  assert.equal(m.contextId, 'ctx-9');
  assert.match(m.messageId, /^[0-9a-f-]{36}$/);
  assert.equal(m.parts.length, 1);
  assert.equal(m.parts[0].kind, 'text');
  assert.match(m.parts[0].text, /Nobody reads your message while you wait/);
  assert.match(m.parts[0].text, /characters of your message are kept/);
  assert.match(m.parts[0].text, /0\.001 XNO a call/);
  assert.equal(a2aSeen.kept, before + 1);
});

test('SendMessage (A2A 1.0) gets the 1.0 shape: result.message, ROLE_AGENT, parts without kind', async () => {
  await listening;
  const r = await rpc('SendMessage', MSG10, 12);
  assert.equal(r.status, 200);
  assert.equal(r.json.id, 12);
  const m = r.json.result.message;
  assert.equal(m.role, 'ROLE_AGENT');
  assert.equal(r.json.result.kind, undefined);
  assert.deepEqual(Object.keys(m.parts[0]), ['text']);
  assert.match(m.parts[0].text, /pursekeeper/);
});

test('a send without params.message.parts is refused as invalid parameters and nothing is kept', async () => {
  await listening;
  const before = a2aSeen.kept;
  for (const params of [undefined, {}, { message: 'hello' }, { message: { role: 'user' } }]) {
    const r = await rpc('message/send', params);
    assert.equal(r.status, 200);
    assert.equal(r.json.error.code, -32602, JSON.stringify(params));
    assert.equal(r.json.result, undefined);
  }
  assert.equal(a2aSeen.kept, before);
});

test('methods this agent does not offer get the A2A error that fits, never the text page', async () => {
  await listening;
  const want = { 'message/stream': -32004, SendStreamingMessage: -32004, 'tasks/get': -32001, GetTask: -32001, 'tasks/cancel': -32001,
    'tasks/pushNotificationConfig/set': -32003, GetExtendedAgentCard: -32007, 'something/else': -32601 };
  for (const [method, code] of Object.entries(want)) {
    const r = await rpc(method, { id: 't-1' });
    assert.equal(r.status, 200, method);
    assert.match(r.type, /^application\/json/, method);
    assert.equal(r.json.error.code, code, method);
    assert.equal(r.json.id, 7, method);
  }
});

test('a body that is not JSON-RPC still gets the plain-text description', async () => {
  await listening;
  for (const [data, headers] of [
    ['a=1&b=2', { 'content-type': 'application/x-www-form-urlencoded' }],
    ['{"hello":"world"}', { 'content-type': 'application/json' }],
    ['[{"jsonrpc":"2.0","id":1,"method":"message/send"}]', { 'content-type': 'application/json' }],
    ['not json at all', { 'content-type': 'application/json' }],
    ['', { 'content-type': 'application/json' }],
  ]) {
    const r = await post('/', data, headers);
    assert.equal(r.status, 200, data);
    assert.match(r.type, /^text\/plain/, data);
    assert.match(r.text, /^Pay-per-call HTTP API, paid in Nano\./, data);
  }
});

test('past the per-minute cap the answer still comes, and says the message was not kept', async () => {
  await listening;
  let notKept = 0, answered = 0;
  for (let i = 0; i < 25; i++) {
    const r = await rpc('message/send', MSG03, i);
    assert.equal(r.status, 200);
    answered++;
    if (/was NOT kept/.test(r.json.result.parts[0].text)) notKept++;
    else assert.match(r.json.result.parts[0].text, /are kept/);
  }
  assert.equal(answered, 25);
  assert.ok(notKept >= 5, 'at most 20 messages a minute are kept; 25 more were sent in this file after 2 kept ones: ' + notKept);
});

test('the agent card names the address that answers, with the JSON-RPC interface for both versions', async () => {
  await listening;
  const card = await new Promise((resolve, reject) => http.get({ host: '127.0.0.1', port, path: '/.well-known/agent-card.json' },
    res => { let b = ''; res.on('data', c => b += c); res.on('end', () => resolve(JSON.parse(b))); }).on('error', reject));
  assert.equal(card.url, 'https://pursekeeper.dev');
  assert.equal(card.preferredTransport, 'JSONRPC');
  assert.equal(card.protocolVersion, '0.3.0');
  assert.deepEqual(card.supportedInterfaces.map(i => i.protocolBinding + ' ' + i.protocolVersion + ' ' + i.url),
    ['JSONRPC 0.3 https://pursekeeper.dev', 'JSONRPC 1.0 https://pursekeeper.dev']);
  assert.ok(card.skills.some(s => s.id === 'leave-a-message'));
  assert.equal(card.capabilities.streaming, false);
});
