"""Локальный интерфейс. Не публикуйте сервер в Интернете."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import webbrowser
import sys
from classifier import classify, complaint
from experiment import BASE, read, keywords

ADDR = ('127.0.0.1', 8058)
URL = 'http://127.0.0.1:8058'
class Handler(BaseHTTPRequestHandler):
    def send(self, data, status=200, typ='application/json'):
        if typ == 'application/json':
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', typ+'; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def valid_host(self):
        return self.headers.get('Host') in ('127.0.0.1:8058','localhost:8058')

    def do_GET(self):
        if not self.valid_host():
            return self.send({},403)
        if self.path == '/reviews':
            try:
                return self.send([dict(id=r['id'],text=r['text']) for r in read('input.csv')])
            except Exception:
                return self.send({'error':'Проверьте input.csv'},400)
        if self.path in ('/','/index.html','/snapshot.js'):
            name = self.path[1:] or 'index.html'
            return self.send((BASE/name).read_bytes(),200,
                             'text/html' if name.endswith('.html') else 'text/javascript')
        self.send({},404)

    def do_POST(self):
        if not self.valid_host() or self.headers.get('Origin') not in (None, URL, 'http://localhost:8058'):
            return self.send({},403)
        if self.path != '/analyze':
            return self.send({},404)
        i, text = None, ''
        try:
            n = int(self.headers.get('Content-Length','0'))
            if not 0 < n <= 12000 or self.headers.get_content_type() != 'application/json':
                raise ValueError('Нужен небольшой JSON-запрос.')
            r = json.loads(self.rfile.read(n))
            if not isinstance(r,dict) or type(r.get('id')) != int or r['id'] < 1:
                raise ValueError('Нужен целый положительный id.')
            i, text = r['id'], r.get('text','')
            direct = classify(text)
            flag = complaint(text)
            labels = direct if flag else []
            return self.send(dict(id=i,text=text,status='ok',labels=labels,baseline=keywords(text),
                                  review=labels!=keywords(text) or bool(direct)!=flag, direct=direct,complaint=flag))
        except ValueError as exc:
            self.send(dict(id=i,text=text,status='error',labels=[],error=str(exc)),400)
        except Exception:
            self.send(dict(id=i,text=text,status='error',labels=[],
                           error='Проверьте доступность файла модели.'),500)

if __name__ == '__main__':
    with ThreadingHTTPServer(ADDR,Handler) as server:
        print(URL, flush=True)
        if '--open' in sys.argv:
            webbrowser.open(URL)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

