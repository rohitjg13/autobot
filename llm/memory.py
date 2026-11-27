"""Robot memory: every command, tool result and sighting, timestamped with pose and place.
SQLite on the Mac (llm/data/memory.db) is the source of truth. Qdrant (on the VPS, via an SSH
tunnel) holds embeddings of the text for "what/where did you ..." search.
If Qdrant or the AI provider is unreachable, events still go to SQLite and are pushed on the next
sync(); recall() falls back to SQLite keyword search."""
import json, os, socket, sqlite3, subprocess, sys, time, urllib.error, urllib.request, uuid

# Both speak OpenAI's HTTP format (Gemini via its OpenAI-compatible endpoint).
#           base URL                                                   key env var       chat model            embedding model
PROVIDERS = {'gemini': ('https://generativelanguage.googleapis.com/v1beta/openai', 'GEMINI_API_KEY', 'gemini-flash-lite-latest', 'gemini-embedding-001'),
             'openai': ('https://api.openai.com/v1', 'OPENAI_API_KEY', 'gpt-5-mini', 'text-embedding-3-small')}


def provider():
    """(name, base_url, api_key, chat_model, embed_model) from AUTOBOT_PROVIDER (default gemini)."""
    name = os.environ.get('AUTOBOT_PROVIDER', 'gemini')
    base, key_env, chat, emb = PROVIDERS[name]
    return (name, base, os.environ.get(key_env, ''), os.environ.get('AUTOBOT_MODEL', chat),
            os.environ.get('AUTOBOT_EMBED_MODEL', emb))


def http(method, url, body=None, headers=None, timeout=30):
    req = urllib.request.Request(url, method=method, headers={'Content-Type': 'application/json', **(headers or {})},
                                 data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b'null')


def api(path, body, timeout=60):
    _, base, key, _, _ = provider()
    if not key:
        raise KeyError('no API key for this provider in llm/.env')
    return http('POST', base + path, body, {'Authorization': f'Bearer {key}'}, timeout)


def embed(texts):
    return [d['embedding'] for d in api('/embeddings', {'model': provider()[4], 'input': texts})['data']]


def open_tunnel(local_port=16333, host='vps'):
    """ssh -L local_port -> VPS localhost:6333, unless something already listens there."""
    with socket.socket() as s:
        if s.connect_ex(('127.0.0.1', local_port)) == 0:
            return True
    # ponytail: background ssh, no auto-reconnect; if the hotspot drops, restart the agent
    r = subprocess.run(['ssh', '-f', '-N', '-o', 'BatchMode=yes', '-o', 'ExitOnForwardFailure=yes',
                        '-o', 'ServerAliveInterval=30', '-L', f'{local_port}:localhost:6333', host],
                       capture_output=True, text=True, timeout=20)
    if r.returncode:
        print(f'[memory] SSH tunnel to {host} failed: {r.stderr.strip()}', file=sys.stderr)
    return r.returncode == 0


class Memory:
    def __init__(self, db_path, qdrant_url=None, qdrant_key=None, collection='autobot_memory'):
        os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
        self.db = sqlite3.connect(db_path, check_same_thread=False)  # dashboard threads; sqlite is serialized
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('''CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY, ts REAL, kind TEXT, text TEXT,
            place TEXT, x REAL, y REAL, synced INTEGER DEFAULT 0)''')
        self.db.commit()
        self.qdrant, self.qkey, self.col = qdrant_url, qdrant_key, collection
        if self.qdrant:
            try:
                self._q('GET', f'/collections/{self.col}')
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise
                # vector size depends on the embedding model: ask it once
                self._q('PUT', f'/collections/{self.col}', {'vectors': {'size': len(embed(['probe'])[0]), 'distance': 'Cosine'}})
                self.db.execute('UPDATE events SET synced=0')  # new collection (e.g. new provider): re-index all
                self.db.commit()
            except (OSError, KeyError) as e:
                print(f'[memory] Qdrant unreachable ({e}); keyword search only this run', file=sys.stderr)
                self.qdrant = None  # unsynced events are pushed on the next run

    def _q(self, method, path, body=None):
        return http(method, self.qdrant + path, body, {'api-key': self.qkey}, timeout=10)

    def log(self, kind, text, place=None, pose=None):
        """kind: user | assistant | tool | sighting. Returns the event id."""
        cur = self.db.execute('INSERT INTO events (ts, kind, text, place, x, y) VALUES (?,?,?,?,?,?)',
                              (time.time(), kind, text, place, pose and pose[0], pose and pose[1]))
        self.db.commit()
        if kind != 'assistant':  # the robot's own replies only repeat what's already logged
            self.sync()
        return cur.lastrowid

    def sync(self):
        """Push un-embedded events to Qdrant. Failures are kept for the next call."""
        if not self.qdrant:
            return
        rows = self.db.execute("SELECT * FROM events WHERE synced=0 AND kind!='assistant' LIMIT 100").fetchall()
        if not rows:
            return
        try:
            vecs = embed([fmt(r) for r in rows])
            self._q('PUT', f'/collections/{self.col}/points?wait=true', {'points': [
                {'id': str(uuid.uuid5(uuid.NAMESPACE_OID, f'autobot-{r["id"]}')), 'vector': v,
                 'payload': {'event_id': r['id'], 'ts': r['ts'], 'kind': r['kind'], 'place': r['place']}}
                for r, v in zip(rows, vecs)]})
        except (OSError, KeyError) as e:
            print(f'[memory] sync postponed: {e}', file=sys.stderr)
            return
        self.db.executemany('UPDATE events SET synced=1 WHERE id=?', [(r['id'],) for r in rows])
        self.db.commit()

    def recall(self, query, k=8):
        """Most relevant past events, newest first, as text lines."""
        ids = []
        if self.qdrant:
            try:
                r = self._q('POST', f'/collections/{self.col}/points/query',
                            {'query': embed([query])[0], 'limit': k, 'with_payload': True})
                ids = [p['payload']['event_id'] for p in r['result']['points']]
            except (OSError, KeyError) as e:
                print(f'[memory] vector search failed ({e}); keyword search', file=sys.stderr)
        if ids:
            rows = self.db.execute(f'SELECT * FROM events WHERE id IN ({",".join("?" * len(ids))})', ids).fetchall()
        else:  # ponytail: LIKE on each word; good enough as a fallback
            words = [w for w in query.lower().split() if len(w) > 2] or [query.lower()]
            rows = self.db.execute(
                f"SELECT * FROM events WHERE kind!='assistant' AND ({' OR '.join(['lower(text) LIKE ?'] * len(words))}) "
                'ORDER BY ts DESC LIMIT ?', [f'%{w}%' for w in words] + [k]).fetchall()
        return [fmt(r) for r in sorted(rows, key=lambda r: -r['ts'])]

    def recent(self, n=20):
        rows = self.db.execute('SELECT * FROM events ORDER BY ts DESC LIMIT ?', (n,)).fetchall()
        return [fmt(r) for r in reversed(rows)]


def fmt(r):
    t = time.strftime('%a %d %b %H:%M', time.localtime(r['ts']))
    where = f" @ {r['place']}" if r['place'] else (f" @ ({r['x']:.1f},{r['y']:.1f})" if r['x'] is not None else '')
    return f"[{t}{where}] {r['kind']}: {r['text']}"
