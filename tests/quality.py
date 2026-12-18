import sqlite3, json
from run import read, project
rows=read('comparison.csv')
stats=json.loads((project/'metrics.json').read_text(encoding='utf8'))
codes=('TIME','STAFF','COMFORT','PAY','BAG','INFO')
def tags(field):
    return {(r['id'],k) for r in rows for k in r[field].split('|') if k}
def calc(field):
    gold, predicted = tags('gold'), tags(field)
    for k in (*codes,'micro'):
        filt = lambda data: {(i,t) for i,t in data if k=='micro' or t==k}
        g,p=filt(gold),filt(predicted)
        t,f,n=len(p&g),len(p-g),len(g-p)
        assert stats[field][k] == dict(tp=t,fp=f,fn=n,precision=t/len(p),recall=t/len(g),f1=2*t/(len(g)+len(p)))
    errors=[int(r['id']) for r in rows if set(r[field].split('|'))!=set(r['gold'].split('|'))]
    assert stats[field]['errors']==errors
    assert stats[field]['exact']==len(rows)-len(errors)
    print(field,'OK')
for k in ('baseline','direct','labels'): calc(k)
with sqlite3.connect((project/'results.db').as_uri()+'?mode=ro&immutable=1',uri=True) as db:
    assert {(str(i),c) for i,c in db.execute('select id,code from issues')}==tags('labels')
    assert {(str(i),text) for i,text in db.execute('select id,text from reviews')}=={(r['id'],r['text']) for r in rows}
print('SQLite OK')
prediction=read('predictions.csv')
long=read('long.csv')
assert len(prediction)==len(rows)
assert {(r['id'],c) for r in prediction for c in codes if r[c]=='1'}==tags('labels')
assert {(r['id'],r['category']) for r in long if r['category']!='NONE'}==tags('labels')
assert {r['id'] for r in long if r['category']=='NONE'}=={r['id'] for r in rows if not r['labels']}
print('CSV OK')
manual={r['id'] for r in rows if r['review']=='1'}
errors={r['id'] for r in rows if r['exact']=='0'}
print('manual review',len(manual),'matches',len(manual & errors),'misses',errors-manual)
unjustly_dropped={r['id'] for r in rows if r['gold'] and not r['labels'] and r['direct']}
print('unjustly dropped hits',sorted(unjustly_dropped))
