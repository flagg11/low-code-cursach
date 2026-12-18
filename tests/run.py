import csv, json, os, sys, time, subprocess as sp, socket
from pathlib import Path
import requests
work = Path(__file__).resolve().parent
project = work.parent
base = 'http://127.0.0.1:8058'
def read(name):
    with (project / name).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f, delimiter=';'))
def run():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',8058))
    with open(work / 'server.log','wb') as log:
        proc = sp.Popen([sys.executable,'-B','-u',str(project/'server.py')], cwd=work, stdout=sp.PIPE, stderr=log)
        try:
            assert proc.stdout.readline().strip() == base.encode(), 'not started'
            with requests.Session() as session:
                session.trust_env = False
                r = session.get(base+'/reviews', timeout=15)
                assert r.status_code == 200 and 'application/json' in r.headers['Content-Type']
                assert r.headers.get('Cache-Control') == 'no-store'
                source = r.json()
                assert len(source) == 36 and source == [dict(id=int(e['id']), text=e['text']) for e in read('input.csv')]
                print('GET OK', len(source))
                bad = [
                    ('not-json', {'data':'{','headers':{'Content-Type':'application/json'}}, 400),
                    ('array', {'json':[]}, 400),
                    ('no-id', {'json':{}}, 400),
                    ('bool-id', {'json':{'id':True, 'text':'example'}}, 400),
                    ('negative-id', {'json':{'id':-1, 'text':'example'}}, 400),
                    ('fractional-id', {'json':{'id':1.2, 'text':'example'}}, 400),
                    ('string-id', {'json':{'id':'100', 'text':'example'}}, 400),
                    ('zero-id', {'json':{'id':0, 'text':'example'}}, 400),
                    ('no-text', {'json':{'id':5}}, 400),
                    ('null-text', {'json':{'id':5,'text':None}}, 400),
                    ('object-text', {'json':{'id':5,'text':{}}}, 400),
                    ('blank-text', {'json':{'id':5,'text':'  \n '}}, 400),
                    ('long-text', {'json':{'id':5,'text':'я'*801}}, 400),
                    ('large-json', {'json':{'id':5,'text':'Z'*12001}}, 400),
                    ('wrong-header', {'data':json.dumps(source[0]),'headers':{'Content-Type':'text/plain'}}, 400),
                    ('wrong-origin', {'json':source[0], 'headers':{'Origin':'https://example.org'}}, 403),
                    ('wrong-host', {'json':source[0], 'headers':{'Host':'example.org'}}, 403),
                ]
                for title, opts, expected in bad:
                    resp = session.post(base+'/analyze',timeout=10,**opts)
                    assert resp.status_code == expected, (title, resp.status_code, resp.text)
                    b=resp.json()
                    if expected==400: assert b['status']=='error' and b['labels']==[] and b['error']
                assert session.get(base+'/reviews',headers={'Host':'test'}, timeout=5).status_code==403
                assert session.get(base+'/missing', timeout=5).status_code==404
                assert session.post(base+'/missing', json=source[0], timeout=5).status_code==404
                print('INVALID OK',len(bad)+3)
                start = time.perf_counter()
                results=[]
                for r in source:
                    resp = session.post(base+'/analyze', json=r, timeout=300)
                    assert resp.status_code == 200, (r['id'],resp.status_code,resp.text)
                    out=resp.json()
                    assert out['status']=='ok' and out['id']==r['id'] and out['text']==r['text'] and 'gold' not in out
                    assert type(out['review']) == type(out['complaint']) == bool
                    assert out['labels'] == (out['direct'] if out['complaint'] else [])
                    assert out['review'] == (out['labels']!=out['baseline'] or bool(out['direct'])!=out['complaint'])
                    results.append(out)
                    print(out['id'], out['labels'], round(time.perf_counter()-start,2), flush=True)
                dt=time.perf_counter()-start
                (work/'test.json').write_text(json.dumps(dict(source=source,results=results,seconds=dt),ensure_ascii=False,indent=2),encoding='utf8')
        finally:
            if proc.poll() is None: proc.terminate()
            proc.wait(timeout=10)
            print('Stopped', proc.pid)
def compare():
    d=json.loads((work/'test.json').read_text(encoding='utf8'))
    records=read('comparison.csv')
    assert len(records)==len(d['results'])
    n={k:[] for k in ('id','text','direct','labels','complaint','baseline','review')}
    for r, api in zip(records,d['results']):
        for key in n:
            value = api[key]
            token = '|'.join(value) if type(value) is list else str(int(value)) if type(value) is bool else str(value)
            if token!=r[key]: n[key].append((r['id'],r[key],token))
    print('Discrepancies:',n)
    print('Elapsed analysis:', round(d['seconds'],2))
    assert not any(n.values())
if __name__=='__main__':
    if '--compare' not in sys.argv: run()
    compare()
