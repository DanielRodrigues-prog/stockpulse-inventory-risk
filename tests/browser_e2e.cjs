const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const { resolve } = require('node:path');
const { pathToFileURL } = require('node:url');
const product = 'stockpulse';
const filename = process.argv[2] || 'outputs/ci/dashboard.html';
const get = (page, id) => page.locator('#' + id);
async function run(){
 const browser = await chromium.launch({executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE || undefined});
 try {
  const page = await browser.newPage({viewport:{width:1440,height:900}});
  const errors = [], external = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('request', r => { if (/^https?:/.test(r.url())) external.push(r.url()); });
  await page.goto(pathToFileURL(resolve(filename)).href);
  assert.equal(await page.locator('h1').count(),1);
   assert.match(await get(page,'cards').innerText(),/Immediate fill/i);
   assert.ok(await get(page,'service').locator('polyline').count()>0);
   const before=await get(page,'cards').innerText();
   const options=await get(page,'site').locator('option').evaluateAll(x=>x.map(a=>a.value));
   assert.ok(options.length>1);
   await get(page,'site').selectOption(options[1]);
   assert.notEqual(await get(page,'cards').innerText(),before);
   assert.ok(await get(page,'risk').locator('tr').count()>0);
   assert.equal(await get(page,'risk').locator('tr').evaluateAll((rows,site)=>rows.every(r=>r.cells[1]?.textContent===site),options[1]),true);
   await get(page,'riskPolicy').selectOption('adaptive_fefo');
   await get(page,'riskRank').selectOption('coverage_risk');
   assert.match(await get(page,'risk').innerText(),/PT-/);
   assert.match(await get(page,'riskScope').innerText(),/of .*matches/);
   await get(page,'site').selectOption('');
   assert.equal(await get(page,'cards').innerText(),before);
   await page.getByLabel('Site').focus();
   assert.equal(await page.getByLabel('Site').evaluate(el=>el===document.activeElement),true);
   await page.keyboard.press('ArrowDown');
   assert.notEqual(await get(page,'site').inputValue(),'');
   await get(page,'site').selectOption('');
   await get(page,'site').evaluate(el=>{const o=document.createElement('option');o.value='__empty_test_scope__';o.textContent='Empty fixture';el.append(o)});
   await get(page,'site').selectOption('__empty_test_scope__');
   assert.match(await get(page,'cards').innerText(),/No matching records/i);
   assert.match(await get(page,'risk').innerText(),/No risk records/i);
   await get(page,'site').selectOption('');
   assert.match(await get(page,'validation').innerText(),/Inverse stock days/);
  for (const width of [1440,768,390,360]) {
   await page.setViewportSize({width,height:844});
   const scroll=await page.evaluate(()=>({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth}));
   console.log(product,width,scroll);
   assert.ok(scroll.scroll<=scroll.width+1, 'Page must not cause horizontal overflow at '+width+'px');
  }
  assert.deepEqual(errors,[]);
  assert.deepEqual(external,[]);
  console.log(product+': Chromium E2E passed (render, filters, keyboard, offline, responsive)');
 } finally {await browser.close();}
}
run().catch(e=>{console.error(e);process.exitCode=1;});
