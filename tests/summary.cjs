const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const wf = require('../n8n/reviews58.json');
const {source, results} = require('./test.json');
const [, get, loop, post, sum] = wf.nodes;
const body = new Function('$json', 'return ('+post.parameters.jsonBody.slice(3,-2)+');');
for (const row of source) assert.deepEqual(JSON.parse(body(row)), row);
const aggregate = new Function('$input','$',sum.parameters.jsCode);
const items = arr => ({all: () => arr.map(json => ({json}))});
const rows = aggregate(items(results),name => {assert.equal(name,get.name); return items(source)}).map(v=>v.json);
assert.equal(rows.length,8);
assert.equal(new Set(rows.map(r => r['Код'])).size,8);
console.table(rows);
for(const row of rows) {
   const key = row['Код'];
   const hits = results.filter(r => key==='ERROR' ? r.status!=='ok' : key==='NONE' ? r.labels.length===0 : r.labels.includes(key));
   assert.equal(hits.length,row['Отзывов']);
   assert.equal(hits.map(r=>r.id).join(', '),row['ID отзывов']);
   assert.equal(row['Всего'],results.length);
   assert.equal(row['Доля от всех, %'],+(100*hits.length/results.length).toFixed(2));
}
assert.equal(rows.filter(r=>r['Код']==='ERROR')[0]['Отзывов'],0);
fs.writeFileSync(path.join(__dirname,'summary.json'),JSON.stringify(rows,null,2));
