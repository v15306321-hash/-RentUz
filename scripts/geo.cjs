// Static bilingual city catalogues. Only aggregated prices enter built HTML.
const fs=require('node:fs');
const path=require('node:path');
const {I18N,I18N_CITY_UZ}=require('../js/i18n.js');
const root=path.resolve(__dirname,'../public');
const base='https://rentuz-1.onrender.com';
const routes=[
  {ru:'/',uz:'/uz/'},
  {
    city:'Алмалык',ru:'/almalyk/kvartiry/',uz:'/uz/olmaliq/kvartiralar/',
    districts:[['Ойдин','Oydin'],['Радуга','Raduga'],['ГорГаз','GorGaz'],['5/1','5/1'],['5/2','5/2']],
    region:['Ташкентская область','Toshkent viloyati'],
    text:{
      ru:{
        h1:'Квартиры в Алмалыке',
        title:'Квартиры в Алмалыке — снять или купить | RENT UZBEKISTAN',
        desc:'Снять квартиру в Алмалыке на месяц или найти жильё для покупки. Сравните цены в сумах, районы, число комнат и фотографии. Свяжитесь с владельцем напрямую.',
        lead:'Ташкентская область, Узбекистан',
        heading:'Как снять квартиру в Алмалыке',
        guide:'Для долгосрочной аренды выберите «На месяц» и укажите бюджет в сумах. Сравните однокомнатные и двухкомнатные квартиры в Ойдине, на Радуге или в кварталах 5/1 и 5/2.',
        tip:'До просмотра уточните у владельца размер залога и входят ли коммунальные услуги в цену.'
      },
      uz:{
        h1:'Olmaliqdagi kvartiralar',
        title:'Olmaliqdagi kvartiralar — ijara va sotuv | RENT UZBEKISTAN',
        desc:'Olmaliqda kvartira ijaraga olish yoki sotib olish uchun e’lonlar. Hudud, xonalar soni, rasmlar va so‘mdagi narxlarni solishtiring. Egasi bilan bog‘laning.',
        lead:'Toshkent viloyati, O‘zbekiston',
        heading:'Olmaliqda kvartirani qanday ijaraga olish mumkin?',
        guide:'Uzoq muddatli ijara uchun «Oylik»ni tanlang va budjetingizni so‘mda kiriting. Oydin, Raduga, 5/1 va 5/2 mavzelaridagi bir va ikki xonali kvartiralarni solishtiring.',
        tip:'Ko‘rishga borishdan oldin garov puli qancha ekanini va kommunal to‘lovlar ijara haqiga kirishini aniqlang.'
      }
    }
  },
  {
    city:'Ташкент',ru:'/tashkent/kvartiry/',uz:'/uz/toshkent/kvartiralar/',
    districts:[['Юнусабад','Yunusobod'],['Чиланзар','Chilonzor'],['Мирзо-Улугбек','Mirzo Ulug‘bek'],['Сергели','Sergeli']],
    text:{
      ru:{
        h1:'Квартиры в Ташкенте',
        title:'Квартиры в Ташкенте — купить или снять | RENT UZBEKISTAN',
        desc:'Квартиры в Ташкенте для покупки и аренды. Выберите район, сравните этаж, площадь, цены и фото. Уточните условия напрямую у владельца.',
        lead:'Ташкент, Узбекистан',
        heading:'Как выбрать квартиру в Ташкенте',
        guide:'Сравните объявления в Юнусабаде, Чиланзаре и Мирзо-Улугбекском районе. Даже в одном районе дорога до метро может занимать разное время. Перед просмотром уточните ближайший ориентир и проверьте маршрут.',
        tip:'Для покупки сравнивайте объекты похожей площади и уточняйте этаж. Для аренды на месяц спросите, оплачиваются ли коммунальные услуги отдельно.'
      },
      uz:{
        h1:'Toshkentdagi kvartiralar',
        title:'Toshkentdagi kvartiralar — sotuv va ijara | RENT UZBEKISTAN',
        desc:'Toshkentda kvartira sotib olish yoki ijaraga olish uchun e’lonlar. Tuman, qavat, maydon, narx va rasmlarni solishtiring. Shartlarni egasidan so‘rang.',
        lead:'Toshkent, O‘zbekiston',
        heading:'Toshkentda kvartirani qanday tanlash kerak?',
        guide:'Yunusobod, Chilonzor va Mirzo Ulug‘bek tumanlaridagi e’lonlarni solishtiring. Bir tumanning o‘zida ham metrogacha borish vaqti farq qiladi. Kvartirani ko‘rishga borishdan avval eng yaqin mo‘ljalni so‘rang va yo‘nalishni tekshiring.',
        tip:'Sotib olish uchun maydoni o‘xshash kvartiralarni solishtiring va qavatini aniqlang. Oylik ijarada kommunal xizmatlar uchun alohida haq to‘lanishini so‘rang.'
      }
    }
  }
];
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const alt=(r,lang)=>base+(r[lang]||r.ru);
const label=(r,l)=>r.city?r.text[l].h1:(l==='ru'?'Главная':'Bosh sahifa');
const langs=['ru','uz'];
const links=(r,lang)=>routes.map(other=>`<a href="${other[lang]}"${other.city?' data-city="'+other.city+'"':''}${r===other?' aria-current="page"':''}>${label(other,lang)}</a>`).join('');
function geo(r,lang){
  const uz=lang==='uz';
  const country={'@type':'Country',name:uz?'O‘zbekiston':'Узбекистан',identifier:'UZ'};
  if(!r.city)return country;
  return {'@type':'City',name:uz?I18N_CITY_UZ[r.city]:r.city,alternateName:uz?r.city:I18N_CITY_UZ[r.city],
    containedInPlace:r.region?{'@type':'AdministrativeArea',name:r.region[Number(uz)],containedInPlace:country}:country};
}
function graph(r,lang,info){
  const url=alt(r,lang),site=base+'/#site',org=base+'/#org',name='RENT UZBEKISTAN';
  const page={'@type':'CollectionPage','@id':url+'#page',url,name:info.title,description:info.desc,inLanguage:lang,
    isPartOf:{'@id':site},spatialCoverage:geo(r,lang)};
  const data=[
    {'@type':'WebSite','@id':site,url:base+'/',name,inLanguage:langs,publisher:{'@id':org}},
    {'@type':'Organization','@id':org,name,url:base+'/',areaServed:routes.slice(1).map(city=>geo(city,lang))},
    page
  ];
  if(r.city){
    page.breadcrumb={'@id':url+'#breadcrumb'};
    data.push({'@type':'BreadcrumbList','@id':url+'#breadcrumb',itemListElement:[routes[0],r].map((p,i)=>({
      '@type':'ListItem',position:i+1,name:label(p,lang),item:alt(p,lang)
    }))});
  }
  return `<script type="application/ld+json">${JSON.stringify({'@context':'https://schema.org','@graph':data}).replaceAll('<','\\u003c')}</script>`;
}

async function readStats(){
  if(process.env.GEO_OFFLINE==='1')return [];
  try{
    const resp=await fetch('https://rentuz.onrender.com/api/listings',{signal:AbortSignal.timeout(12000)});
    if(!resp.ok)throw new Error('API '+resp.status);
    const feed=await resp.json();
    return feed.filter(x=>x?.kind==='apartment'&&x.status==='free'&&x.deal==='rent'&&x.unit==='мес'
      &&Number.isSafeInteger(x.price)&&x.price>0).map(({city,price})=>({city,price}));
  }catch{
    console.warn('No price sample available. Generating local guides without prices.');
    return [];
  }
}
function sample(prices,lang){
  if(prices.length<3)return '';
  const uz=lang==='uz';
  const day=new Intl.DateTimeFormat('ru-RU',{timeZone:'Asia/Tashkent'}).format(new Date());
  const money=n=>n.toLocaleString('ru-RU');
  const lo=money(Math.min(...prices)),hi=money(Math.max(...prices));
  const price=lo===hi?lo:lo+' – '+hi;
  const title=uz?'Oylik ijara narxlari':'Цены на аренду в месяц';
  const note=uz?`${day} kuni katalogdagi ${prices.length} ta e’lon bo‘yicha. Hozirgi narxni kartochkada tekshiring.`:
    `По данным каталога на ${day}. Объявлений в выборке — ${prices.length}. Актуальную цену смотрите в карточке.`;
  return `<aside class="rent-sample"><h3>${title}</h3><strong>${price} ${uz?'so‘m':'сум'}</strong><p>${note}</p></aside>`;
}
function districts(r,lang){
  const uz=lang==='uz';
  const filters=r.districts.map(([key,name])=>`<a href="${r[lang]}?district=${encodeURIComponent(key)}#catalog">${uz?name:key}</a>`).join('');
  return `<nav class="district-links" aria-label="${uz?'Hududlar':'Поиск по району'}">${filters}</nav>`;
}
function guide(r,lang,prices){
  const uz=lang==='uz',info=r.text[lang];
  return `<section class="local-guide">
    <nav class="crumb" aria-label="${uz?'Sahifa manzili':'Путь к странице'}"><a href="${routes[0][lang]}">${label(routes[0],lang)}</a><span aria-hidden="true">/</span>${info.h1}</nav>
    <div class="local-columns"><div><h2>${info.heading}</h2><p>${info.guide}</p><p>${info.tip}</p></div>${sample(prices,lang)}</div>
  </section>`;
}
// The template and translation strings belong to this repository.
function localize(html,lang){
  const dict=I18N[lang];
  const get=k=>{if(!Object.hasOwn(dict,k))throw Error('Missing translation '+lang+' '+k);return dict[k]};
  html=html.replace(/<(\w+)([^>]* data-i18n(-html)?="([^"]+)"[^>]*)>[\s\S]*?<\/\1>/g,
    (_,tag,attrs,raw,k)=>`<${tag}${attrs}>${raw?get(k):esc(get(k))}</${tag}>`);
  for(const [key,attr] of [['aria','aria-label'],['alt','alt'],['ph','placeholder']]){
    html=html.replace(new RegExp('<[^>]+ data-i18n-'+key+'="([^"]+)"[^>]*>','g'),
      (node,k)=>node.replace(new RegExp(' '+attr+'="[^"]*"'),' '+attr+'="'+esc(get(k))+'"'));
  }
  return html;
}
function render(template,r,lang,stats){
  const uz=lang==='uz',home=routes[0],dict=I18N[lang];
  const city=r.city||'Алмалык',localCity=uz?I18N_CITY_UZ[city]:city;
  const info=r.text?.[lang]||{title:dict.page_title,desc:dict.page_desc};
  const prices=stats.filter(x=>x.city===city).map(x=>x.price);
  const url=alt(r,lang);
  const locales=['ru_UZ','uz_UZ'];
  const head=`<link rel="canonical" href="${url}" id="canon">`+
    [...langs,'x-default'].map(l=>`<link rel="alternate" hreflang="${l}" href="${alt(r,l)}">`).join('')+
    `<meta name="geo.region" content="${r.city?(r.region?'UZ-TO':'UZ-TK'):'UZ'}"><meta name="geo.placename" content="${geo(r,lang).name}">`;
  let html=localize(template,lang)
    .replace('<html lang="ru">',`<html lang="${lang}" data-localized="true"${r.city?' data-city="'+city+'"':''}>`)
    .replace(/<title>.*?<\/title>/,`<title>${esc(info.title)}</title>`)
    .replace(/<link rel="canonical".*/,head)
    .replace(/<meta name="description".*?>/,`<meta name="description" content="${esc(info.desc)}">`)
    .replace(/<meta property="og:type".*/,`<meta property="og:type" content="website"><meta property="og:locale" content="${locales[+uz]}"><meta property="og:locale:alternate" content="${locales[+!uz]}"><meta property="og:title" content="${esc(info.title)}"><meta property="og:description" content="${esc(info.desc)}">`)
    .replace(/<meta property="og:url".*?>/,`<meta property="og:url" content="${url}">`)
    .replace('<!-- structured-data -->',graph(r,lang,info))
    .replace(/(src|href)="((?:js|data|css|assets)\/)/g,'$1="/$2')
    .replace(/<span id="cv">.*?<\/span>/,`<span id="cv">${localCity}</span>`)
    .replace(/<span class="cl">.*?<\/span>/g,`<span class="cl">${uz?localCity+'da':r.region||!r.city?'в Алмалыке':'в Ташкенте'}</span>`)
    .replace(/<span class="cn">.*?<\/span>/g,`<span class="cn">${localCity}</span>`)
    .replace(/<li><button [^>]*data-c="([^"]+)"[^>]*>.*?<\/button><\/li>/g,
      (node,c)=>routes.some(k=>k.city===c)?node.replace('>'+c+'<','>'+(uz?I18N_CITY_UZ[c]:c)+'<'):'')
    .replace('<!-- city-navigation -->',`<nav class="city-links" aria-label="${uz?'Shaharlar bo‘yicha kvartiralar':'Квартиры по городам'}">${links(r,lang)}<a class="other-lang" hreflang="${uz?'ru':'uz'}" href="${uz?r.ru:r.uz}">${uz?'На русском':'O‘zbek tilida'}</a></nav>`)
    .replace('<!-- quick-districts -->',r.city?districts(r,lang):'')
    .replace('<!-- local-guide -->',r.city?guide(r,lang,prices):'');
  if(r.city){
    const directions=html.match(/<section class="s" id="directions">[\s\S]*?<\/section>/)[0];
    html=html.replace(directions,'').replace('<section class="s" id="owner">',directions+'\n<section class="s" id="owner">')
      .replace('<a class="wordmark" href="#home"',`<a class="wordmark" href="${home[lang]}"`)
      .replace(/<h1[^>]*>.*?<\/h1>/,`<h1>${info.h1}</h1>`)
      .replace(/<p data-i18n-html="hero_text">.*?<\/p>/,`<p>${info.lead}</p>`);
  }
  const folder=path.join(root,r[lang]);
  fs.mkdirSync(folder,{recursive:true});
  fs.writeFileSync(path.join(folder,'index.html'),html);
}
async function main(){
  const template=fs.readFileSync(path.join(root,'index.html'),'utf8');
  const stats=await readStats();
  const urls=[];
  for(const r of routes)for(const lang of langs){
    render(template,r,lang,stats);
    urls.push(`  <url><loc>${alt(r,lang)}</loc></url>`);
  }
  fs.writeFileSync(path.join(root,'sitemap.xml'),`<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${urls.join('\n')}
</urlset>
`);
  console.log('Bilingual catalogues built:',urls.length,'routes');
}
main().catch(err=>{console.error(err);process.exitCode=1});
