// Regression: fixture text must never become executable markup in the report.
import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const filename=process.argv[2]||'example/dashboard.html';
const html=fs.readFileSync(filename,'utf8');
const body=html.match(/<script>([\s\S]*?)<\/script>/)[1];
const match=body.match(/const DATA = ([\s\S]*?);\s*const fmt/);
assert.ok(match,'embedded report data');
const data=JSON.parse(match[1]);
const payload='</script><img src=x onerror=alert(1)> & "unsafe"';
const risk=data.risk.find(r=>r.policy==='fixed_rop');
assert.ok(risk);
Object.assign(risk,{sku:payload,site_id:payload,family:payload,stock_days:-1});
data.dq.rejection_reasons[payload]=1;
const injected=body.replace(match[1],JSON.stringify(data).replaceAll('<','\\u003c'));
const nodes=new Map();
function element(id){
 if(!nodes.has(id)) {
  const el={value:'',textContent:'',innerHTML:'',children:[],append(child){this.children.push(child)}};
  if(id==='riskPolicy')el.value='fixed_rop';
  if(id==='riskRank')el.value='stock_days';
  nodes.set(id,el);
 }
 return nodes.get(id);
}
vm.runInNewContext(injected,{document:{getElementById:element,createElement:()=>({value:'',textContent:''})}});
for(const id of ['risk','audit']){
 assert.doesNotMatch(element(id).innerHTML,/<img|<\/script>/i);
 assert.match(element(id).innerHTML,/&lt;img/);
 assert.match(element(id).innerHTML,/&amp;/);
 assert.match(element(id).innerHTML,/&quot;unsafe&quot;/);
}
console.log('Dashboard fixture injection safely rendered as escaped text.');
