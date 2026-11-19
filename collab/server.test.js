import { test } from 'node:test';
import assert from 'node:assert/strict';
import jwt from 'jsonwebtoken';
import WebSocket from 'ws';
import * as Y from 'yjs';
import * as syncProtocol from 'y-protocols/sync';
import * as encoding from 'lib0/encoding';
import * as decoding from 'lib0/decoding';
import { createServer, parseRequest, verifyToken } from './server.js';

const SECRET = 'secreto-de-prueba-0123456789abcdef';
const tok = (room, extra = {}) => jwt.sign({ room, aud: 'cwp-collab', ...extra }, SECRET, { algorithm: 'HS256', expiresIn: 60 });

test('parseRequest admite prefijo /collab', () => {
  assert.deepEqual(parseRequest('/collab/artifact-1?token=x'), { room: 'artifact-1', token: 'x' });
  assert.deepEqual(parseRequest('/artifact-2'), { room: 'artifact-2', token: null });
});

test('verifyToken exige sala, audiencia y firma', () => {
  assert.ok(verifyToken(tok('a'), 'a', SECRET));
  assert.equal(verifyToken(tok('a'), 'b', SECRET), null);
  assert.equal(verifyToken(tok('a'), 'a', 'otro'), null);
  assert.equal(verifyToken(jwt.sign({ room: 'a' }, SECRET), 'a', SECRET), null);
});

function connect(port, room, token) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(`ws://127.0.0.1:${port}/collab/${room}?token=${token}`);
    ws.binaryType = 'arraybuffer';
    ws.once('open', () => resolve(ws));
    ws.once('unexpected-response', (req, res) => {
      req.destroy();
      reject(new Error(String(res.statusCode)));
    });
    ws.once('error', reject);
  });
}

function client(ws) {
  const doc = new Y.Doc();
  ws.on('message', (data) => {
    const dec = decoding.createDecoder(new Uint8Array(data));
    if (decoding.readVarUint(dec) !== 0) return;
    const enc = encoding.createEncoder();
    encoding.writeVarUint(enc, 0);
    syncProtocol.readSyncMessage(dec, enc, doc, 'remote');
    if (encoding.length(enc) > 1) ws.send(encoding.toUint8Array(enc));
  });
  doc.on('update', (u, origin) => {
    if (origin === 'remote') return;
    const enc = encoding.createEncoder();
    encoding.writeVarUint(enc, 0);
    syncProtocol.writeUpdate(enc, u);
    ws.send(encoding.toUint8Array(enc));
  });
  const enc = encoding.createEncoder();
  encoding.writeVarUint(enc, 0);
  syncProtocol.writeSyncStep1(enc, doc);
  ws.send(encoding.toUint8Array(enc));
  return doc;
}

test('dos clientes de la misma sala convergen; sin token se rechaza', async () => {
  const { server } = createServer({ secret: SECRET });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const { port } = server.address();
  await assert.rejects(connect(port, 'artifact-x', 'malo'), /401/);
  const aws = await connect(port, 'artifact-x', tok('artifact-x'));
  const a = client(aws);
  const bws = await connect(port, 'artifact-x', tok('artifact-x'));
  const b = client(bws);
  a.getText('t').insert(0, 'hola');
  await new Promise((r) => setTimeout(r, 150));
  assert.equal(b.getText('t').toString(), 'hola');
  b.getText('t').insert(4, ' mundo');
  await new Promise((r) => setTimeout(r, 150));
  assert.equal(a.getText('t').toString(), 'hola mundo');
  aws.terminate();
  bws.terminate();
  await new Promise((r) => server.close(r));
});
