// Run against a built site, with a controlled API and fictional listings.
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const fs=require('node:fs');
const path=require('node:path');
const {previewRow}=require('../scripts/catalog-preview.cjs');
const root=path.resolve(__dirname,'../public');
const base='https://catalog.invalid',api='https://rentuz.onrender.com';
const mock={id:110001,city:'Алмалык',district:'Ойдин',cat:'flat',kind:'apartment',term:'На месяц',
  deal:'rent',area:62,rooms:2,floor_num:4,price:4000000,unit:'мес',status:'free',
  owner:'Fixture',phone:'+998000000000',tg:'https://t.me/example',desc:'Example only',photos:[api+'/api/photo/9999']};
const minimal=previewRow(mock);
const cacheKey='rent_bot_listings_v1';
for(const key of ['owner','phone','tg','desc','number'])assert(!(key in minimal));
const file=fs.readFileSync(path.join(root,'data/site-assets.web.js'),'utf8');
const [assets,json]=file.split('window.RENT_PREVIEW = ');
const real=JSON.parse(json.trim().replace(/;$/,''));
for(const item of real.items){
  for(const key of ['owner','phone','tg','desc','number'])assert(!(key in item));
  if(item.cover)assert(fs.existsSync(path.join(root,item.cover)));
}
const errors=[];
async function scenario(browser,mode){
  const context=await browser.newContext({viewport:{width:360,height:800},reducedMotion:'reduce',locale:'ru-RU'});
  const page=await context.newPage();
  page.on('pageerror',error=>errors.push(error.message));
  page.setDefaultTimeout(5200);
  let start,requests=0;
  const gate=new Promise(resolve=>{start=resolve});
  await context.route('**/*',async route=>{
    const u=new URL(route.request().url());
    const headers={'Access-Control-Allow-Origin':base};
    if(u.origin===api&&u.pathname==='/api/listings'){
      requests++;
      await gate;
      if(mode==='unavailable'||(mode==='temporary'&&requests===1))return route.fulfill({status:503,headers,body:'Offline'});
      const rows=['removed','gallery'].includes(mode)?[]:[{...mock,price:4900000}];
      return route.fulfill({json:rows,headers});
    }
    if(u.origin===api&&u.pathname==='/api/ads')return route.fulfill({json:[],headers});
    if(u.origin!==base)return route.abort();
    if(u.pathname==='/data/site-assets.web.js'){
      const preview={t:Date.now()-100000,items:[{...minimal,cover:'/assets/catalog/9999.jpg'}]};
      return route.fulfill({contentType:'application/javascript',body:assets+'window.RENT_PREVIEW = '+JSON.stringify(preview)+';'});
    }
    const name=u.pathname==='/assets/catalog/9999.jpg'?'/assets/img/2ebe49ee.jpg':u.pathname;
    const loc=path.join(root,name,name.endsWith('/')?'index.html':'');
    return loc.startsWith(root+path.sep)&&fs.existsSync(loc)?route.fulfill({path:loc}):route.abort();
  });
  try{
    const open=()=>page.goto(base+'/almalyk/kvartiry/#catalog',{waitUntil:'domcontentloaded'});
    await open();
    await page.waitForSelector('.lc');
    assert.equal(await page.locator('#gal').getAttribute('data-feed'),'loading');
    assert.equal(await page.locator('#gal').getAttribute('aria-busy'),'false');
    assert(!await page.isVisible('#feedNotice'));
    assert.equal(await page.locator('#gal [href^="tel:"]').count(),0);
    assert.equal(await page.locator('#gal .pc').first().evaluate(n=>n.innerText.replace(/\D/g,'')),'4000000');
    await page.waitForFunction(()=>document.querySelector('.lc img')?.naturalWidth>0);
    if(mode==='cities'){
      await page.locator('.district-links a').first().click();
      await page.waitForURL(/district=/);
      await page.waitForSelector('.lc');
      assert.equal(await page.inputValue('[name=dist]'),'Ойдин');
      for(const [lang,other,back,city] of [
        ['uz','/uz/toshkent/kvartiralar/','/uz/olmaliq/kvartiralar/','Toshkent'],
        ['ru','/tashkent/kvartiry/','/almalyk/kvartiry/','Ташкент']]){
        await page.click('button[data-lang='+lang+']');
        await page.waitForURL(base+back+'**');
        if(lang==='uz')assert.equal(await page.inputValue('[name=dist]'),'Ойдин');
        await page.click('#cb');
        await page.click('#cu [data-c="Ташкент"]');
        await page.waitForURL(base+other+'**');
        assert.equal(await page.innerText('#cv'),city);
        assert.equal(await page.inputValue('[name=dist]'),'');
        await page.click('#cb');
        await page.click('#cu [data-c="Алмалык"]');
        await page.waitForURL(base+back+'**');
        await page.waitForSelector('.lc');
      }
      start();
      await page.waitForSelector('#gal[data-feed=ready]',{state:'attached'});
      console.log('PASS bilingual city navigation in both directions with the API held');
      return;
    }
    if(mode==='gallery')await page.locator('.lc .ph').click();
    else if(mode!=='unavailable'){
      await page.locator('.lc h3 a').click();
      await page.waitForSelector('#obj .sd');
      assert.equal(await page.locator('#obj .own, #obj [href^="tel:"], #obj [href^="https://t.me/"]').count(),0);
    }
    start();
    await page.waitForSelector(mode==='unavailable'?'#gal[data-feed=error]':'#gal[data-feed=ready]',{state:'attached'});
    if(mode==='removed'||mode==='gallery'){
      assert.equal(await page.locator('#gal .lc').count(),0);
      if(mode==='removed')await page.getByText('Объявление больше недоступно').waitFor();
      if(mode==='gallery')assert(!await page.isVisible('#lb'));
      const records=await page.evaluate(k=>JSON.parse(localStorage.getItem(k)).items,cacheKey);
      assert.equal(records.length,0);
      await page.addInitScript(()=>{window.fetch=()=>new Promise(()=>{})});
      await open();
      assert.equal(await page.locator('#gal .lc').count(),0);
    }else if(mode==='unavailable'){
      assert.equal(await page.locator('#gal .lc').count(),1);
      assert(await page.isVisible('#feedNotice [data-retry]'));
    }else{
      await page.waitForSelector('#obj .own a[href^="tel:"]');
      assert.equal(await page.locator('#obj .pc').evaluate(n=>n.innerText.replace(/\D/g,'')),'4900000');
      const saved=await page.evaluate(k=>JSON.parse(localStorage.getItem(k)).items[0],cacheKey);
      for(const key of ['owner','phone','tg','desc','number'])assert(!(key in saved));
      if(mode==='temporary')assert.equal(requests,2);
      await page.addInitScript(()=>{window.fetch=()=>new Promise(()=>{})});
      await open();
      assert.equal(await page.locator('#gal .pc').first().evaluate(n=>n.innerText.replace(/\D/g,'')),'4900000');
    }
    console.log('PASS',mode);
  }finally{start();await context.close()}
}
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH});
  try{
    for(const mode of ['cities','updated','removed','gallery','temporary','unavailable'])await scenario(browser,mode);
    assert.deepEqual(errors,[]);
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
