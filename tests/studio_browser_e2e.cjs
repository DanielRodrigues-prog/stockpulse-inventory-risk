// Browser E2E for the actual loopback CLI; uses the already-installed Playwright in CI.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const {mkdtempSync, rmSync, existsSync}=require('node:fs');
const {tmpdir}=require('node:os');
const {join}=require('node:path');
const {spawn}=require('node:child_process');

async function run(){
 const temp=mkdtempSync(join(tmpdir(),'stockpulse-browser-'));
 const root=join(temp,'runs');
 const worker=spawn(process.env.PYTHON || 'python',['-m','stockpulse.studio','--port','0','--output-root',root],{stdio:['ignore','pipe','pipe']});
 const stopped=new Promise(resolve=>worker.once('exit',resolve));
 let stdout='',stderr='',browser;
 worker.stderr.on('data',data=>stderr+=String(data));
 try{
  const base=await new Promise((resolve,reject)=>{
   const timer=setTimeout(()=>reject(Error('Studio did not start: '+stderr)),20000);
   worker.on('error',err=>{clearTimeout(timer);reject(err)});
   worker.on('exit',code=>{clearTimeout(timer);reject(Error('Studio exited '+code+' '+stderr))});
   worker.stdout.on('data',chunk=>{stdout+=String(chunk);const match=stdout.match(/StockPulse Studio: (http:\/\/127\.0\.0\.1:\d+\/)/);
    if(match){clearTimeout(timer);resolve(match[1]);}});
  });
  browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE || undefined});
  const context=await browser.newContext({viewport:{width:360,height:844}});
  const page=await context.newPage(),errors=[],external=[];
  context.on('request',r=>{if(/^https?:/.test(r.url())&&!r.url().startsWith(base))external.push(r.url());});
  context.on('page', p=>p.on('pageerror', e=>errors.push(e.message)));
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(base);
  assert.equal(await page.getByRole('heading',{name:'Configure a synthetic inventory experiment'}).count(),1);
  assert.equal(await page.locator('#open').isVisible(),false);
  assert.equal(existsSync(root),false);
  for(const width of [360,390,768,1440]){
   await page.setViewportSize({width,height:844});
   const dims=await page.evaluate(()=>({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth}));
   assert.ok(dims.scroll<=dims.width+1,'Horizontal overflow at '+width+'px');
  }
  const calibration=page.getByLabel('Calibration days');
  await calibration.focus();
  await calibration.fill('62');
  await page.getByRole('button',{name:'Run synthetic scenario'}).click();
  await page.getByText('Leave at least 8 holdout days.',{exact:true}).waitFor();
  assert.equal(existsSync(root),false);
  await calibration.fill('28');
  await page.getByRole('button',{name:'Run synthetic scenario'}).click();
  await page.getByText('Verified local scenario complete · 2/2 paired scenarios').waitFor({timeout:120000});
  const link=page.getByRole('link',{name:'Open checked dashboard'});
  await link.waitFor();
  const [dashboard]=await Promise.all([context.waitForEvent('page'),link.click()]);
  await dashboard.waitForLoadState('domcontentloaded');
  assert.match(await dashboard.locator('h1').innerText(),/Industrial inventory control room/i);
  assert.equal(existsSync(root),true);
  assert.deepEqual(errors,[]);
  assert.deepEqual(external,[]);
  console.log('StockPulse Studio E2E passed: local CLI, responsive form, rejection before output creation, verified result link and dashboard.');
 }finally{
  if(browser)await browser.close();
  if(worker.exitCode===null&&worker.signalCode===null){worker.kill('SIGINT');await Promise.race([stopped,new Promise(resolve=>setTimeout(resolve,10000))]);}
  if(worker.exitCode===null&&worker.signalCode===null){worker.kill('SIGKILL');await stopped;}
  rmSync(temp,{recursive:true,force:true});
 }
}
run().catch(e=>{console.error(e);process.exitCode=1});
