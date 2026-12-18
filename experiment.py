"""Пакетный опыт и выгрузка данных для Loginom."""
import csv
import json
import sqlite3
import time
from pathlib import Path
from classifier import NAMES, classify, complaint

BASE = Path(__file__).resolve().parent
LEXICON = {
    'TIME': 'опозд задерж отмен перенес раньше позже прождал',
    'STAFF': 'груб нахам крич ругал обругал хамств оскорб',
    'COMFORT': 'гряз душно духот жарко холод дуло запах сломан мусор кондиционер',
    'PAY': 'оплат билет списал возврат вернул деньги картой',
    'BAG': 'багаж чемодан рюкзак сумк сумок',
    'INFO': 'табло предупред сообщени объявл дозвон телефон справочн информ'
}

def keywords(text):
    text = text.lower().replace('ё','е')
    return [k for k, words in LEXICON.items()
            if any(w in text for w in words.split())]

def read(name):
    with (BASE / name).open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f, delimiter=';'))
    if not rows:
        raise ValueError('Нет строк')
    used = set()
    for r in rows:
        i = r['id'] = int(r['id'])
        if i < 1 or i in used or not r['text'].strip() or len(r['text']) > 800:
            raise ValueError('Проверьте строку ' + str(i))
        used.add(i)
    return rows

def write(name, header, rows):
    with (BASE / name).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, delimiter=';')
        w.writerow(header.split())
        w.writerows(rows)

def scores(rows, field):
    counts = {}
    for key in NAMES:
        a = {r['id'] for r in rows if key in r['gold']}
        b = {r['id'] for r in rows if key in r[field]}
        counts[key] = (len(a & b), len(b - a), len(a - b))
    counts['micro'] = tuple(map(sum, zip(*counts.values())))
    result = {}
    for k, (t, p, n) in counts.items():
        result[k] = dict(tp=t, fp=p, fn=n, precision=t/(t+p) if t+p else 0,
                         recall=t/(t+n) if t+n else 0,
                         f1=2*t/(2*t+p+n) if 2*t+p+n else 0)
    result['exact'] = sum(set(r[field]) == set(r['gold']) for r in rows)
    result['errors'] = [r['id'] for r in rows if set(r[field]) != set(r['gold'])]
    result['groups'] = {str(n):sum(len(r['gold']) == n and set(r[field]) == set(r['gold'])
                                  for r in rows) for n in range(3)}
    return result

def run(dev=False):
    rows = read('development.csv' if dev else 'reviews.csv')
    for r in rows:
        r['gold'] = r['gold'].split('|') if r['gold'] else []
        if set(r['gold']).difference(NAMES):
            raise ValueError('Неизвестный класс в эталоне')
    if not dev:
        write('input.csv','id text', ((r['id'],r['text']) for r in rows))
    start = time.perf_counter()
    for r in rows:
        r['baseline'] = keywords(r['text'])
        r['direct'] = classify(r['text'])
    for r in rows:
        r['complaint'] = complaint(r['text'])
        r['labels'] = r['direct'] if r['complaint'] else []
        r['review'] = r['labels'] != r['baseline'] or bool(r['direct']) != r['complaint']
        print(r['id'], r['labels'], flush=True)
    elapsed = time.perf_counter()-start
    stats = {k:scores(rows,k) for k in ('baseline','direct','labels')}
    stats.update(seconds=round(elapsed,3), n=len(rows))
    prefix = 'history/dev_' if dev else ''
    (BASE/(prefix+'metrics.json')).write_text(json.dumps(stats,indent=2),encoding='utf-8')
    write(prefix+'comparison.csv','id gold baseline direct complaint labels exact review text',
          ((r['id'],*['|'.join(r[k]) for k in ('gold','baseline','direct')],int(r['complaint']),
            '|'.join(r['labels']),int(set(r['labels'])==set(r['gold'])),int(r['review']),r['text']) for r in rows))
    if dev:
        return
    con = sqlite3.connect(BASE / 'results.db')
    with con:
        con.execute('PRAGMA foreign_keys=ON')
        con.execute('CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY, text TEXT NOT NULL)')
        con.execute('''CREATE TABLE IF NOT EXISTS issues(
            id INTEGER REFERENCES reviews(id), code TEXT, PRIMARY KEY(id,code))''')
        con.execute('DELETE FROM issues')
        con.execute('DELETE FROM reviews')
        con.executemany('INSERT INTO reviews VALUES(?,?)', [(r['id'],r['text']) for r in rows])
        con.executemany('INSERT INTO issues VALUES(?,?)',
                        [(r['id'],k) for r in rows for k in r['labels']])
    con.close()
    write('predictions.csv','id text labels '+' '.join(NAMES),
          ((r['id'],r['text'],'|'.join(r['labels']),*[int(k in r['labels']) for k in NAMES]) for r in rows))
    write('long.csv','id category problem text',
          ((r['id'],k,NAMES.get(k,'Без жалоб'),r['text']) for r in rows for k in (r['labels'] or ['NONE'])))
    (BASE/'snapshot.js').write_text('window.SNAPSHOT = '+json.dumps(
        dict(names=NAMES,stats=stats,rows=rows),ensure_ascii=False)+';\n',encoding='utf-8')
    print(stats)

if __name__ == '__main__':
    import sys
    run('--dev' in sys.argv)

