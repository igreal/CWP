// CWP10 · Coedición en tiempo real de artefactos (protocolo y-websocket: sync + awareness).
//
// Cada sala es un artefacto. Solo entra quien trae un token HS256 emitido por el backend de CWP
// para esa sala (claim `room`), con caducidad corta. El servidor no interpreta el documento:
// el snapshot (markdown/html) lo guarda en CWP el cliente, con versión y autoría.
import http from 'node:http';
import jwt from 'jsonwebtoken';
import { WebSocketServer } from 'ws';
import * as Y from 'yjs';
import * as syncProtocol from 'y-protocols/sync';
import * as awarenessProtocol from 'y-protocols/awareness';
import * as encoding from 'lib0/encoding';
import * as decoding from 'lib0/decoding';

const MSG_SYNC = 0;
const MSG_AWARENESS = 1;
const GC_IDLE_MS = Number(process.env.COLLAB_IDLE_MS || 10 * 60 * 1000);
const MAX_ROOM_CLIENTS = Number(process.env.COLLAB_MAX_CLIENTS || 50);

export function collabSecret(env = process.env) {
  return env.COLLAB_SECRET || env.JWT_SECRET || '';
}

/** Valida el token y devuelve sus claims, o null. La sala de la URL debe coincidir con `room`. */
export function verifyToken(token, room, secret) {
  if (!token || !secret) return null;
  try {
    const claims = jwt.verify(token, secret, { algorithms: ['HS256'], audience: 'cwp-collab' });
    return claims.room === room ? claims : null;
  } catch {
    return null;
  }
}

export function parseRequest(url) {
  const u = new URL(url, 'http://collab');
  const room = decodeURIComponent(u.pathname.replace(/^\/(collab\/)?/, ''));
  return { room, token: u.searchParams.get('token') };
}

class Room {
  constructor(name, onEmpty) {
    this.name = name;
    this.doc = new Y.Doc();
    this.awareness = new awarenessProtocol.Awareness(this.doc);
    this.awareness.setLocalState(null);
    this.conns = new Map(); // ws → Set(clientIDs de awareness)
    this.onEmpty = onEmpty;
    this.idleTimer = null;
    this.doc.on('update', (update, origin) => {
      const enc = encoding.createEncoder();
      encoding.writeVarUint(enc, MSG_SYNC);
      syncProtocol.writeUpdate(enc, update);
      this.broadcast(encoding.toUint8Array(enc), origin);
    });
    this.awareness.on('update', ({ added, updated, removed }, origin) => {
      const changed = added.concat(updated, removed);
      const ids = this.conns.get(origin);
      if (ids) {
        added.forEach((id) => ids.add(id));
        removed.forEach((id) => ids.delete(id));
      }
      const enc = encoding.createEncoder();
      encoding.writeVarUint(enc, MSG_AWARENESS);
      encoding.writeVarUint8Array(enc, awarenessProtocol.encodeAwarenessUpdate(this.awareness, changed));
      this.broadcast(encoding.toUint8Array(enc));
    });
  }

  destroy() {
    clearTimeout(this.idleTimer);
    this.awareness.destroy(); // para su setInterval interno
    this.doc.destroy();
  }

  broadcast(message, except) {
    for (const ws of this.conns.keys()) if (ws !== except) send(ws, message);
  }

  join(ws) {
    clearTimeout(this.idleTimer);
    this.conns.set(ws, new Set());
    const enc = encoding.createEncoder();
    encoding.writeVarUint(enc, MSG_SYNC);
    syncProtocol.writeSyncStep1(enc, this.doc);
    send(ws, encoding.toUint8Array(enc));
    const states = this.awareness.getStates();
    if (states.size > 0) {
      const aw = encoding.createEncoder();
      encoding.writeVarUint(aw, MSG_AWARENESS);
      encoding.writeVarUint8Array(aw, awarenessProtocol.encodeAwarenessUpdate(this.awareness, [...states.keys()]));
      send(ws, encoding.toUint8Array(aw));
    }
  }

  receive(ws, data) {
    const dec = decoding.createDecoder(new Uint8Array(data));
    const enc = encoding.createEncoder();
    const type = decoding.readVarUint(dec);
    if (type === MSG_SYNC) {
      encoding.writeVarUint(enc, MSG_SYNC);
      syncProtocol.readSyncMessage(dec, enc, this.doc, ws);
      if (encoding.length(enc) > 1) send(ws, encoding.toUint8Array(enc));
    } else if (type === MSG_AWARENESS) {
      awarenessProtocol.applyAwarenessUpdate(this.awareness, decoding.readVarUint8Array(dec), ws);
    }
  }

  leave(ws) {
    const ids = this.conns.get(ws);
    this.conns.delete(ws);
    if (ids?.size) awarenessProtocol.removeAwarenessStates(this.awareness, [...ids], null);
    if (this.conns.size === 0) {
      // Se conserva un rato: una recarga o un corte breve no pierde lo no guardado.
      this.idleTimer = setTimeout(() => this.onEmpty(this), GC_IDLE_MS);
      this.idleTimer.unref?.();
    }
  }
}

function send(ws, message) {
  if (ws.readyState !== 1) return;
  try {
    ws.send(message);
  } catch {
    ws.close();
  }
}

export function createServer({ secret = collabSecret() } = {}) {
  const rooms = new Map();
  const getRoom = (name) => {
    let r = rooms.get(name);
    if (!r) {
      r = new Room(name, (room) => {
        room.destroy();
        rooms.delete(room.name);
      });
      rooms.set(name, r);
    }
    return r;
  };

  const server = http.createServer((req, res) => {
    res.writeHead(req.url === '/health' ? 200 : 404, { 'Content-Type': 'text/plain' });
    res.end(req.url === '/health' ? 'ok' : 'not found');
  });
  const wss = new WebSocketServer({ noServer: true, maxPayload: 16 * 1024 * 1024 });

  server.on('upgrade', (req, socket, head) => {
    const { room, token } = parseRequest(req.url || '/');
    const claims = room ? verifyToken(token, room, secret) : null;
    const current = rooms.get(room);
    if (!claims || (current && current.conns.size >= MAX_ROOM_CLIENTS)) {
      socket.write(`HTTP/1.1 ${claims ? '429 Too Many Requests' : '401 Unauthorized'}\r\n\r\n`);
      socket.destroy();
      return;
    }
    wss.handleUpgrade(req, socket, head, (ws) => {
      const r = getRoom(room);
      ws.binaryType = 'arraybuffer';
      ws.on('message', (data) => {
        try {
          r.receive(ws, data);
        } catch (err) {
          console.warn('collab: mensaje inválido', room, err?.message);
        }
      });
      ws.on('close', () => r.leave(ws));
      // Caducidad del token: la conexión no sobrevive a la sesión que la autorizó.
      const ttl = claims.exp ? claims.exp * 1000 - Date.now() : 0;
      if (ttl > 0) setTimeout(() => ws.close(4001, 'token caducado'), ttl).unref();
      r.join(ws);
    });
  });
  server.on('close', () => {
    rooms.forEach((r) => r.destroy());
    rooms.clear();
  });
  return { server, rooms };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  if (!collabSecret()) {
    console.error('collab: define COLLAB_SECRET o JWT_SECRET');
    process.exit(1);
  }
  const port = Number(process.env.PORT || 1234);
  const host = process.env.HOST || '0.0.0.0';
  createServer().server.listen(port, host, () => console.log(`collab escuchando en ${host}:${port}`));
}
