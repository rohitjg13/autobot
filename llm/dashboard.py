#!/usr/bin/env python3
"""Web dashboard for the robot: chat, live camera, position, saved places, memory log, Stop.

  scripts/ros_env.sh                         # ROS shell; navigation.launch.py running
  python llm/dashboard.py                    # then open http://localhost:8080
  python llm/dashboard.py --sim --image photo.jpg   # no robot
  python llm/dashboard.py --host 0.0.0.0     # reachable from your phone on the hotspot (no login!)
Stdlib only (http.server). One command runs at a time; Stop cancels the Nav2 goal at any time."""
import argparse, json, os, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agent import add_args, build  # noqa: E402
from memory import provider  # noqa: E402

PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dashboard.html')


class Handler(BaseHTTPRequestHandler):
    agent = None
    busy = threading.Lock()

    def send(self, code, body=b'', ctype='application/json'):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        a = self.agent
        if self.path == '/':
            with open(PAGE, 'rb') as f:
                return self.send(200, f.read(), 'text/html; charset=utf-8')
        if self.path.startswith('/frame.jpg'):
            jpg = a.robot.frame()
            return self.send(200, jpg, 'image/jpeg') if jpg else self.send(204)
        if self.path == '/api/state':
            pose, place = a.here()
            return self.send(200, {
                'pose': pose and [round(v, 2) for v in pose], 'place': place, 'places': a.robot.places(),
                'busy': self.busy.locked(), 'trace': a.trace, 'memory': a.mem.recent(40),
                'model': f'{provider()[0]} / {provider()[3]}', 'sim': type(a.robot).__name__ == 'FakeRobot'})
        self.send(404, {'error': 'not found'})

    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0)
        body = json.loads(self.rfile.read(n) or b'{}') if n else {}
        if self.path == '/api/stop':  # never blocked by a running command
            self.agent.robot.cancel_all()
            return self.send(200, {'ok': True})
        if self.path == '/api/chat':
            text = str(body.get('text', '')).strip()[:500]
            if not text:
                return self.send(400, {'error': 'empty'})
            if not self.busy.acquire(blocking=False):
                return self.send(409, {'error': 'busy with the last command; press Stop or wait'})
            try:
                reply = self.agent.handle(text)
            except OSError as e:
                reply = f'(error talking to the AI provider: {e})'
            finally:
                self.busy.release()
            return self.send(200, {'reply': reply})
        self.send(404, {'error': 'not found'})

    def log_message(self, fmt, *args):  # quiet: the page polls every second
        pass


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_args(p)
    p.add_argument('--host', default='127.0.0.1', help='0.0.0.0 = reachable from other devices (no login)')
    p.add_argument('--port', type=int, default=8080)
    a = p.parse_args()
    Handler.agent = build(a)
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    print(f'dashboard: http://localhost:{a.port}' + ('  (open to the network, no login)' if a.host != '127.0.0.1' else ''))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        Handler.agent.robot.cancel_all()


if __name__ == '__main__':
    main()
