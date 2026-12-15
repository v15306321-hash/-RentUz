// Test generated static HTML before Render switches versions. No external services.
const fs=require('node:fs');
const path=require('node:path');
const root=path.resolve(__dirname,'../public');
function check(ok,why){if(!ok)throw new Error(why)}
const base='https://rentuz-1.onrender.com';
const sitemap=fs.readFileSync(path.join(root,'sitemap.xml'),'utf8');
const pages=[...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map(m=>m[1]);
check(pages.length===6&&new Set(pages).size===6,'Expected six routes');
const titles=new Set(),pairs=new Map();
for(const url of pages){
  check(url.startsWith(base+'/')&&!url.includes('?'),'Unexpected route');
  const html=fs.readFileSync(path.join(root,url.slice(base.length),'index.html'),'utf8');
  const lang=url.startsWith(base+'/uz/')?'uz':'ru';
  check(html.includes('<html lang="'+lang+'"'),url+' wrong language');
  check(html.includes('rel="canonical" href="'+url+'"'),url+' canonical');
  check(html.includes('property="og:url" content="'+url+'"'),url+' preview');
  check(html.includes('name="robots" content="index,follow'),url+' robots');
  check((html.match(/<h1[ >]/g)||[]).length===1,url+' h1');
  const data=JSON.parse(html.match(/<script type="application\/ld\+json">(.*?)<\/script>/)[1])['@graph'];
  const page=data.find(x=>x['@type']==='CollectionPage');
  check(page.inLanguage===lang&&page.url===url,url+' schema language');
  check(html.includes('<title>'+page.name+'</title>'),url+' title');
  check(html.includes('name="description" content="'+page.description+'"'),url+' description');
  titles.add(page.name);
  const alternates=Object.fromEntries([...html.matchAll(/<link rel="alternate" hreflang="([^"]+)" href="([^"]+)"/g)].map(m=>[m[1],m[2]]));
  check(alternates[lang]===url&&alternates['x-default']===alternates.ru,url+' hreflang');
  pairs.set(url,alternates[lang==='ru'?'uz':'ru']);
  check((html.match(/<a href="[^"]*" data-city=/g)||[]).length===2,url+' city links');
  if(url.includes('kvartir')){
    check(page.spatialCoverage['@type']==='City',url+' location');
    const sequence=['id="home"','class="district-links"','id="catalog"','id="gal"','id="owner"','class="local-guide"','id="faq"'];
    let last=-1;
    for(const token of sequence){
      const pos=html.indexOf(token);
      check(pos>last,url+' page order '+token);
      last=pos;
    }
    if(html.includes('class="rent-sample"')){
      const pos=html.indexOf('class="rent-sample"');
      check(pos>html.indexOf('class="local-guide"')&&pos<last,url+' price summary location');
    }
  }
  for(const resource of ['/js/app.js','/js/i18n.js','/css/style.css','/data/site-assets.web.js']){
    check(html.includes('="'+resource+'"')&&fs.existsSync(path.join(root,resource)),url+' missing '+resource);
  }
  if(url===base+'/almalyk/kvartiry/')check(html.includes('<h1>Квартиры в Алмалыке</h1>'),'Main heading');
  console.log('Verified',url,html.includes('class="rent-sample"')?'with dated prices':'');
}
check(titles.size===pages.length,'Duplicate title');
for(const [url,other] of pairs)check(pairs.get(other)===url,url+' language pair');
