// Тест без установки n8n. Выполняются только выражение запроса и JavaScript сводки.
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const assert = require('node:assert/strict');
const wf = JSON.parse(fs.readFileSync(path.join(__dirname, 'reviews58.json'), 'utf8'));
const [trigger, get, loop, post, summary] = wf.nodes;
assert.equal(loop.parameters.batchSize, 1);
assert.equal(loop.typeVersion, 3);
assert.equal(post.onError, 'continueRegularOutput');
const targets = from => wf.connections[from.name].main.map(o => o[0].node);
assert.deepEqual(targets(trigger), [get.name]);
assert.deepEqual(targets(get), [loop.name]);
assert.deepEqual(targets(loop), [summary.name, post.name]);
assert.deepEqual(targets(post), [loop.name]);
assert.equal(post.parameters.url, 'http://127.0.0.1:8058/analyze');
assert.equal(get.parameters.url, 'http://127.0.0.1:8058/reviews');
const payload = new Function('$json', 'return ('+post.parameters.jsonBody.slice(3, -2)+');');
const aggregate = new Function('$input', '$', summary.parameters.jsCode);
const mockItems = rows => ({all: () => rows.map(json => ({json}))});
const source = [7,11,26,34,41,52,81,92].map(id => ({
  id, text: 'Отзыв "про автобус"\nсо второй строкой и фигурными скобками {{5}} №' + id, gold:'HIDDEN'
}));
const labels = [['TIME','STAFF','STAFF'],[],[],['PAY','INFO'],['TIME'],['OTHER'],['COMFORT','BAG'],[]];
let active = 0, peak = 0;
const received = [];
const server = http.createServer(async (req, res) => {
  res.setHeader('content-type', 'application/json; charset=utf-8');
  if (req.url === '/reviews' && req.method === 'GET') return res.end(JSON.stringify(source));
  assert.equal(req.method, 'POST');
  assert.equal(req.url, '/analyze');
  active++; peak = Math.max(peak, active);
  let buf = '';
  req.setEncoding('utf8');
  for await (const chunk of req) buf += chunk;
  const {id, text, ...other} = JSON.parse(buf);
  assert.deepEqual(other, {});
  const i = source.findIndex(item => item.id === id);
  assert.equal(source[i].text, text);
  received.push(id);
  await new Promise(resolve => setTimeout(resolve, 5));
  active--;
  if (id === 81) return res.end(JSON.stringify({id, text, labels:labels[i], status:'ok'}));
  if (id === 92) { res.statusCode = 503; return res.end('{"error":"unavailable"}'); }
  if (id === 26) return res.end(JSON.stringify({id, text, labels:[], status:'error', error:'Ошибка LLM'}));
  res.end(JSON.stringify({id, text, labels:labels[i], status:'ok'}));
});
server.listen(0, '127.0.0.1', async () => {
  try {
    const url = node => node.parameters.url.replace(':8058/', ':' + server.address().port + '/');
    const reviews = await (await fetch(url(get))).json();
    const responses = [];
    for (const review of reviews) {
      const req = await fetch(url(post), {method: post.parameters.method, headers: {'Content-Type':'application/json'}, body:payload(review)});
      responses.push(await req.json());
    }
    assert.equal(peak, 1);
    assert.deepEqual(received, source.map(item => item.id));
    const select = name => {assert.equal(name,get.name); return mockItems(reviews);};
    const rows = aggregate(mockItems(responses), select).map(r => r.json);
    console.table(rows);
    assert.equal(rows.length, 8);
    const rowByCode = Object.fromEntries(rows.map(row => [row['Код'], row]));
    for (const [k,v] of Object.entries({TIME:'7, 41',STAFF:'7',COMFORT:'81',BAG:'81',PAY:'34',INFO:'34',NONE:'11',ERROR:'26, 52, 92'})) {
      assert.equal(rowByCode[k]['ID отзывов'],v);
      assert.equal(rowByCode[k]['Отзывов'],v.split(', ').length);
      assert.equal(rowByCode[k]['Доля от всех, %'],v.split(', ').length*12.5);
      assert.equal(rowByCode[k]['Всего'],8);
    }
    assert.throws(() => aggregate(mockItems(responses.slice(1)),select), /один ответ/);
    const duplicated = [reviews[0],...reviews.slice(0,-1)];
    assert.throws(() => aggregate(mockItems(responses), () => mockItems(duplicated)), /уникальный/);
    console.log('OK: local GET + 8 sequential POST, payload, links, summary, errors, duplicate & missing rows');
  } finally {server.close();}
});
