// Execute generated browser script in a minimalDOM contract. No real browser required.
import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const filename=process.argv[2]||'example/dashboard.html';
const html=fs.readFileSync(filename,'utf8');
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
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
const document={getElementById:element,createElement:()=>({value:'',textContent:''})};
vm.runInNewContext(script,{document,console});
assert.match(element('cards').innerHTML,/Immediate fill/);
assert.match(element('service').innerHTML,/<polyline/);
assert.match(element('risk').innerHTML,/PT-/);
const full=element('cards').innerHTML;
element('site').value=element('site').children[0].value;
if(element('site').children.length>1) {
  element('site').onchange();
  assert.notEqual(element('cards').innerHTML,full);
  assert.ok(element('risk').innerHTML.includes(element('site').value));
}
element('riskRank').value='coverage_risk';
element('riskRank').onchange();
assert.match(element('risk').innerHTML,/PT-/);
assert.match(element('validation').innerHTML,/Inverse stock days/);
console.log('Dashboard script: KPI, chart, risk table and interactive filter checks passed.');
