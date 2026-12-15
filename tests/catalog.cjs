// Integration tests. All HTTP requests stay inside the browser test harness.
// Run with Node and Playwright, e.g. CHROMIUM_PATH=/usr/bin/chromium node tests/catalog.cjs
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const base = path.resolve(__dirname,'..');
const photo = {id:1, city:'Алмалык',district:'Ойдин',cat:'flat',kind:'apartment',rooms:2,
  term:'На месяц',price:4200000,unit:'мес',area:62,status:'free',title:'Тест',desc:'Проверка интерфейса',
  phone:'+998 00 000 00 00',photos:[],features:[]};
function rootUrl(file){return 'https://catalog.invalid/assets/img/'+file+'.jpg'}
const objects=[{...photo,photos:[rootUrl('2ebe49ee'),rootUrl('2bfb3551')]},{...photo,id:2,city:'Ташкент',district:'Чиланзар'},
  {...photo,id:3,city:'Ташкент',district:'Юнусабадский',term:'Продажа',unit:'',price:900000000},
  {...photo,id:4,city:'Алмалык',district:'Радуга',kind:'house',cat:'house',term:'Посуточно',unit:'сутки',price:300000}];
const cacheKey='rent_bot_listings_v1';
const root='https://catalog.invalid/';
const localAssets=process.env.ASSET_DIR;
const captures=process.env.SCREEN_DIR;
const errors=[];
let mode='failure',loads=0,videoRequests=0;
async function session(browser,width=390,height=844,reduced=true){
  const c=await browser.newContext({viewport:{width,height},locale:'ru-RU',timezoneId:'Asia/Tashkent',hasTouch:width<760,isMobile:width<760,reducedMotion:reduced?'reduce':'no-preference'});
  await c.route('**/*',async r=>{
    const u=new URL(r.request().url());
    const file=u.pathname.slice(1)||'index.html';
    const headers={'Access-Control-Allow-Origin':root.slice(0,-1)};
    if(file==='api/ads')return r.fulfill({headers,json:[]});
    if(file==='api/listings'){
      loads++;
      if(mode==='offline')return r.abort();
      if(mode==='failure')return r.fulfill({status:503,body:'Service Suspended'});
      if(mode==='slow')await new Promise(resolve=>setTimeout(resolve,650));
      const json=mode==='invalid'?{error:'down'}:mode==='bad'?[null]:mode==='empty'?[]:mode==='array'?objects:{items:objects};
      return r.fulfill({json,headers});
    }
    if(file.endsWith('.mp4'))videoRequests++;
    if(u.origin===root.slice(0,-1)&&/^(?:index\.html|(?:js|data)\/[\w-]+\.js|css\/style\.css|assets\/[\w./-]+)$/.test(file)){
      const loc=path.resolve(base,file);
      if(loc.startsWith(base+path.sep)&&fs.existsSync(loc))return r.fulfill({path:loc});
    }
    if(localAssets){
      const asset=path.join(localAssets,u.host==='fonts.googleapis.com'?'fonts.css':path.basename(file));
      if(fs.existsSync(asset)&&fs.statSync(asset).isFile())return r.fulfill({path:asset,headers});
    }
    return r.abort();
  });
  const page=await c.newPage();
  page.on('pageerror',e=>errors.push(e.message));
  page.setDefaultTimeout(4500);
  return page;
}
const go=async (p,url='#catalog')=>{
  await p.goto(root+url,{waitUntil:'domcontentloaded'});
  await p.waitForSelector('#gal[data-feed=ready],#gal[data-feed=error]',{state:'attached'});
  await p.evaluate(()=>document.fonts.ready);
};
const reload=async p=>{await p.reload({waitUntil:'domcontentloaded'});await p.waitForSelector('#gal[data-feed=ready],#gal[data-feed=error]',{state:'attached'})};
async function snap(p,name){
  if(!captures)return;
  await p.waitForTimeout(230);
  await p.screenshot({path:path.resolve(captures,name+'.png')});
}
async function city(p,name){
  await p.click('#cb');
  await p.click('#cu [data-c="'+name+'"]');
  await p.waitForTimeout(140);
}
async function first(b){
  const p=await session(b);
  await go(p);
  assert.match(await p.innerText('#feedNotice'),/Не удалось/);
  assert.equal(await p.innerText('#fc'),'');
  assert.doesNotMatch(await p.innerText('#dirs'),/\(0\)/);
  assert(!await p.isVisible('#gal .empty'));
  await snap(p,'error');
  mode='slow';
  const before=loads;
  await p.click('#feedNotice [data-retry]');
  await p.waitForSelector('#gal[aria-busy=true]',{state:'attached'});
  assert(!await p.isVisible('[data-retry]'));
  await p.waitForSelector('.lc');
  assert.equal(loads,before+1);
  assert.equal(await p.locator('.lc').count(),2);
  assert(!await p.isVisible('#feedNotice'));
  for(mode of ['invalid','bad','offline']){
    await reload(p);
    assert.match(await p.innerText('#feedNotice'),/Сохранённая копия/);
    assert.doesNotMatch(await p.innerText('#gal'),/Свободно/);
    assert.equal(await p.locator('.lc').count(),2);
  }
  await snap(p,'cache');
  await p.locator('.lc h3').first().click();
  await p.waitForSelector('#obj .feed-notice');
  assert.match(await p.innerText('#obj .feed-notice'),/Сохранённая/);
  mode='empty';
  await p.click('#obj [data-retry]');
  await p.getByText('Объявление больше недоступно').waitFor();
  await p.click('#obj .bk');
  await p.waitForSelector('#gal .empty');
  assert.match(await p.innerText('#gal'),/объявлений пока нет/);
  assert.equal(await p.locator('.lc').count(),0);
  mode='failure';
  await p.evaluate(key=>{const cache=JSON.parse(localStorage.getItem(key));cache.t=Date.now()-86400001;cache.items=[{id:5,city:'Алмалык'}];localStorage.setItem(key,JSON.stringify(cache))},cacheKey);
  await reload(p);
  assert.equal(await p.locator('.lc').count(),0);
  assert.equal(await p.evaluate(key=>localStorage.getItem(key),cacheKey),null);
  await go(p,'?lang=uz#catalog');
  assert.match(await p.innerText('#feedNotice'),/Qayta urinish/);
  await snap(p,'error-uz');
  mode='array';
  await p.click('[data-retry]');
  await p.waitForSelector('.lc');
  await p.click('#fltToggle');
  await p.fill('[name=q]','no match');
  await p.click('#dtabs button:first-child');
  await p.click('#tabs [data-k=house]');
  await p.click('[data-clear]');
  await p.waitForSelector('#tabs [data-k=all].on');
  assert.equal(await p.locator('#dtabs .on').count(),0);
  assert.equal(await p.locator('.lc').count(),2);
  await p.context().close();
  console.log('PASS 503, retry, loading, invalid responses, network loss, saved cards, expiry, empty result, RU/UZ, reset');
  for(const [w,h] of [[1440,900],[1366,768]]){
    const q=await session(b,w,h,false);
    await go(q,'');
    await q.click('.bt a[href="#catalog"]');
    await q.waitForTimeout(1500);
    for(const label of ['Ташкент','Алмалык']){
      await city(q,label);
      const top=(await q.locator('#catalog').boundingBox()).y;
      assert(Math.abs(top-70)<4,'jump '+top);
      assert.equal(await q.locator('.lc').count(),2);
    }
    await q.context().close();
    console.log('PASS city switch in both directions at '+w);
  }
}
async function second(b){
  mode='ok';
  const p=await session(b);
  await go(p,'?city=Алмалык#catalog');
  await p.click('#bgr');
  await p.click('#cb');
  assert(!await p.isVisible('#lk'));
  await p.click('#cu [data-c=Ташкент]');
  await p.click('#bgr');
  await p.keyboard.press('Escape');
  assert(!await p.isVisible('#lk'));
  await p.click('#fltToggle');
  const field=k=>p.locator('#flt [name="'+k+'"]');
  for(const prefix of ['p','a']){
    await field(prefix+'min').fill('70');
    await field(prefix+'max').fill('30');
    assert(await p.isVisible('#rangeError'));
    assert.equal(await field(prefix+'min').getAttribute('aria-invalid'),'true');
    assert(!await p.isVisible('#gal .empty'));
    await field(prefix+'max').fill('');
    await field(prefix+'min').fill('');
    assert(!await p.isVisible('#rangeError'));
  }
  await field('dist').selectOption('Юнусабад');
  await field('q').fill('Yunusobod');
  await p.click('#tabs [data-k=flat]');
  await p.click('#dtabs [data-d="Приобрести"]');
  assert.equal(await p.locator('.lc').count(),1);
  await Promise.all([p.waitForURL('**/*lang=uz*'),p.click('[data-lang=uz]')]);
  await p.waitForSelector('.lc');
  assert.equal(await field('q').inputValue(),'Yunusobod');
  assert.equal(await field('dist').inputValue(),'Юнусабад');
  assert.equal(await p.innerText('[name=dist] option:checked'),'Yunusobod');
  assert.equal(await p.innerText('#cv'),'Toshkent');
  assert.equal(await p.innerText('#tabs .on'),'Kvartiralar');
  assert.equal(await p.innerText('#dtabs .on'),'Sotib olish');
  await p.click('#flt .show-results');
  assert(!await p.isVisible('#flt'));
  await p.locator('.lc h3 a').focus();
  await p.keyboard.press('Enter');
  await p.waitForSelector('#obj .sd');
  assert(!await p.isVisible('#obj .loc-me'));
  assert(!await p.isVisible('#obj .c3'));
  assert(await p.isVisible('#obj .no-photo'));
  assert(!await p.isVisible('#obj .pl'));
  assert((await p.locator('.sd .pc').boundingBox()).y<844);
  await p.click('#obj [data-f]');
  assert.equal(await p.locator('#obj [data-f]').getAttribute('aria-pressed'),'true');
  await p.click('.bk');
  await p.waitForSelector('.lc');
  assert.equal(await p.locator('.lc [data-f]').getAttribute('aria-pressed'),'true');
  await p.context().close();
  const q=await session(b);
  await go(q);
  await q.locator('.lc h3 a').first().click();
  await q.waitForSelector('#obj .c3');
  assert((await q.locator('.sd .pc').boundingBox()).y<844);
  await snap(q,'detail');
  await q.click('.c3-next');
  assert.equal(await q.innerText('.c3-count'),'2 / 2');
  await q.context().close();
  console.log('PASS menus, validation, district aliases, RU→UZ, keyboard, photos, price, favorites');
}

async function third(b){
  for (const w of [320,390,1041,1440]){
    const p=await session(b,w,w>760?850:700,true);
    const firstVideo=videoRequests;
    await go(p,'');
    assert.equal(await p.locator('#heroScrub').isVisible(),false);
    assert.equal(await p.locator('#adv').isVisible(),false);
    assert.equal(firstVideo,videoRequests);
    assert(await p.evaluate(()=>document.documentElement.scrollWidth===innerWidth));
    await p.selectOption('#quickDeal','Посуточно');
    await p.selectOption('#quickKind','house');
    await p.click('.bt a');
    assert.equal(await p.locator('.lc').count(),1);
    assert.equal(await p.innerText('#tabs .on'),'Дома и дачи');
    assert.equal(await p.innerText('#dtabs .on'),'Посуточно');
    if(w<760)await p.click('#fltToggle');
    await p.click('#flt button[type=reset]');
    await p.waitForSelector('#tabs [data-k=all].on');
    assert.equal(await p.inputValue('#quickKind'),'all');
    assert.equal(await p.inputValue('#quickDeal'),'');
    assert.equal(await p.locator('.lc').count(),2);
    await p.context().close();
  }
  console.log('PASS quick search, reduced motion, empty ads, layout at 320 / 390 / 1041 / 1440');
}

(async()=>{
  const b=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||undefined});
  try{
    await first(b);
    await second(b);
    await third(b);
    assert.deepEqual(errors,[]);
  }finally{await b.close()}
})().catch(e=>{console.error(e,errors);process.exitCode=1});
