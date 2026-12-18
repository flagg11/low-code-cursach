"""Пакетный опыт и выгрузка данных для Loginom."""
import csv
import json
import sqlite3
import time
from pathlib import Path
from initial import NAMES, classify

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

def run():
    rows = read('development.csv')
    for r in rows:
        r['gold'] = r['gold'].split('|') if r['gold'] else []
        if set(r['gold']).difference(NAMES):
            raise ValueError('Неизвестный класс в эталоне')
    start = time.perf_counter()
    for r in rows:
        r['baseline'] = keywords(r['text'])
        r['labels'] = classify(r['text'])
        print(r['id'], r['labels'], flush=True)
    elapsed = time.perf_counter()-start
    stats = {k:scores(rows,k) for k in ('baseline','labels')}
    stats.update(seconds=round(elapsed,3), n=len(rows))
    write('history/initial_comparison.csv','id gold baseline labels exact text',
          ((r['id'],*['|'.join(r[k]) for k in ('gold','baseline','labels')],
            int(set(r['labels'])==set(r['gold'])),r['text']) for r in rows))
    (BASE/'history/initial_metrics.json').write_text(json.dumps(stats,indent=2),encoding='utf-8')
    print(stats)

if __name__ == '__main__':
    run()
