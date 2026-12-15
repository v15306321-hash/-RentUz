const TG='https://t.me/Arenda_UZB_bot'; /* Связь с сайтом — только через бота (там есть техподдержка) */
const OWNER_BOT='https://t.me/Arenda_UZB_bot'; /* Бот для автоматического добавления недвижимости */
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const bind=r=>r.querySelectorAll('[data-tg]').forEach(a=>{a.href=TG;a.target='_blank';a.rel='noopener'});bind(document);
/* ↓ Категории: p — кадр обложки из фото */
const CAT=[
{k:'flat',t:'Квартиры',d:'Студии и квартиры в новостройках — на сутки и на длительный срок.',s:['Студии и 1–3 комнаты','С мебелью и без','Посуточно и надолго'],p:'88% 26%'},
{k:'house',t:'Дома и дачи',d:'Частные дома с двором и дачи для семьи или отдыха.',s:['Дома с участком','Дачи с садом','Сезонно и круглый год'],p:'4% 75%'},
{k:'office',t:'Офисы',d:'Кабинеты и open space в бизнес-центрах и новых зданиях.',s:['От 20 м²','Open space','С парковкой'],p:'65% 40%'},
{k:'shop',t:'Магазины и склады',d:'Торговые помещения на первой линии, под кафе и склады.',s:['Первая линия','Под кафе и услуги','Склады с пандусом'],p:'54% 100%'}];
if(window.LANG==='uz')CAT.forEach(c=>Object.assign(c,I18N_CAT_UZ[c.k]));
const T0=document.title;
const ASSET_DEFAULTS={
  home_desktop:'assets/img/7a7fc5e5.jpg',home_mobile:'assets/img/6416a0d7.jpg',
  category_flat:'assets/img/2ebe49ee.jpg',category_house:'assets/img/2bfb3551.jpg',
  category_office:'assets/img/749b4895.jpg',category_shop:'assets/img/9e927aa2.jpg',
  city_tashkent_desktop:'assets/img/city-tashkent-desktop.jpg',city_tashkent_mobile:'assets/img/city-tashkent-mobile.jpg',
  city_samarkand_desktop:'assets/img/city-samarkand-desktop.jpg',city_samarkand_mobile:'assets/img/city-samarkand-mobile.jpg',
  city_andijan_desktop:'assets/img/city-andijan-desktop.jpg',city_andijan_mobile:'assets/img/city-andijan-mobile.jpg',
  city_namangan_desktop:'assets/img/city-namangan-desktop.jpg',city_namangan_mobile:'assets/img/city-namangan-mobile.jpg',
  city_nukus_desktop:'assets/img/city-nukus-desktop.jpg',city_nukus_mobile:'assets/img/city-nukus-mobile.jpg',
  social_preview:'assets/img/2ebe49ee.jpg'
};
let SITE_ASSETS={...ASSET_DEFAULTS,...(window.RENT_SITE_ASSETS||{})};
try{SITE_ASSETS={...SITE_ASSETS,...JSON.parse(localStorage.getItem('rent_site_assets_v1')||'{}')}}catch(_){}
/* Абсолютный адрес: относительный путь внутри CSS-переменной браузер считает от папки css/ — из-за этого не грузились фото обложки и направлений. */
const cityPage=document.documentElement.dataset.city;
const assetBase=document.documentElement.dataset.localized?location.origin+'/':document.baseURI;
const absUrl=u=>{if(!u)return'';try{return new URL(u,assetBase).href}catch(_){return u}};
const siteAsset=k=>absUrl(SITE_ASSETS[k]||ASSET_DEFAULTS[k]||'');
function applyAdBanner(){
  const banner=$('#adBanner'),image=$('#adImage'),placeholder=$('#adPlaceholder');
  if(!banner||!image||!placeholder)return;
  const source=siteAsset('ad_image');
  const slot=$('#adv');
  slot.hidden=!source;
  image.onerror=()=>{slot.hidden=true};
  if(source){
    image.src=new URL(source,assetBase).href;
    image.hidden=false;
    placeholder.hidden=true;
    banner.classList.add('has-image');
  }else{
    image.hidden=true;
    image.removeAttribute('src');
    placeholder.hidden=false;
    banner.classList.remove('has-image');
  }
  // Активное объявление без своей ссылки ведёт в раздел рекламы бота.
  let href=OWNER_BOT+'?start=ad';
  const configured=source?String(SITE_ASSETS.ad_link||'').trim():'';
  if(configured){
    try{
      const parsed=new URL(configured,document.baseURI);
      if(parsed.protocol==='http:'||parsed.protocol==='https:')href=parsed.href;
    }catch(_){/* Use the default Telegram contact if the configured URL is invalid. */}
  }
  banner.href=href;
  banner.target='_blank';
  banner.rel='noopener noreferrer';
}
applyAdBanner();
function setFallback(){
  document.documentElement.style.setProperty('--ph',`url("${siteAsset('home_desktop')}")`);
  document.documentElement.style.setProperty('--phm',`url("${siteAsset('home_mobile')}")`);
}
const IMG={flat:siteAsset('category_flat'),house:siteAsset('category_house'),office:siteAsset('category_office'),shop:siteAsset('category_shop')};
const HERO_CONFIG={
  'Алмалык':['city_almalyk_desktop','city_almalyk_mobile'],
  'Ташкент':['city_tashkent_desktop','city_tashkent_mobile'],
  'Самарканд':['city_samarkand_desktop','city_samarkand_mobile'],
  'Андижан':['city_andijan_desktop','city_andijan_mobile'],
  'Наманган':['city_namangan_desktop','city_namangan_mobile'],
  'Нукус':['city_nukus_desktop','city_nukus_mobile'],
  'Фергана':['city_fergana_desktop','city_fergana_mobile'],
  'Карши':['city_karshi_desktop','city_karshi_mobile'],
  'Бухара':['city_bukhara_desktop','city_bukhara_mobile'],
  'Коканд':['city_kokand_desktop','city_kokand_mobile']
};
const HERO=Object.fromEntries(Object.entries(HERO_CONFIG).map(([city,keys])=>[city,keys.map(siteAsset)]));
const API_ENABLED=window.RENT_API_ENABLED===true;
const API_BASE=String(window.RENT_API_BASE||'').replace(/\/+$/,'');
const cityHero=$('#cityHero'),cityHeroMobile=$('#cityHeroMobile'),cityHeroImage=$('#cityHeroImage');
cityHeroImage.onerror=()=>{cityHero.hidden=true;setFallback()};
/* ↓ Города: p — "в городе", f — коэффициент цен, d — районы/микрорайоны (замените на свои) */
const CT={'Алмалык':{p:'в Алмалыке',f:1,d:['Радуга','Ойдин','Телеграф','ГорГаз','5/1','5/2','5/3','Нижняя Терраса','67-квартал','Чехово','Гагарино','Старый базар','Космос','Шанхай','Навруз','Намуна (Депо)','Интернат','ДСК','Хим.городок']},
'Ташкент':{p:'в Ташкенте',f:1.8,d:['Юнусабад','Мирзо-Улугбек','Чиланзар','Яккасарай','Шайхантахур','Сергели','Мирабад','Яшнабад','Учтепа','Алмазар','Бектемир','Янгихаят']},
'Самарканд':{p:'в Самарканде',f:1,d:['Центр','Сиаб','Дагбит','Регистан','Университетский бульвар','Западный']},
'Андижан':{p:'в Андижане',f:.8,d:[]},
'Наманган':{p:'в Намангане',f:.8,d:[]},
'Нукус':{p:'в Нукусе',f:.7,d:[]},
'Фергана':{p:'в Фергане',f:1,d:[]},
'Карши':{p:'в Карши',f:1,d:[]},
'Бухара':{p:'в Бухаре',f:1,d:['Сайфиддин Бохарзий','Кўкалдош','Жўйбор','Дилкушо','Шергирон','Чорбоқхосса','Шайхул Олам','Турки Жанди','Гулчорбоғ','Ҳавзинав','Ширбудин','Отбозор']},
'Коканд':{p:'в Коканде',f:1,d:['Гиштли Масжид','Вакф Чорсу','Тугонбоши','Янги Чорсу','Каландархона','Ёр Бозори','Чархини Куприги','Исфара Гузари','Каймокли Гузар','Мисгарлик','Дегрезлик','Нонвойлик Гузари','Шайхон','Гишткуприк','Галчасой','Темирйули','Чорчинор','Исломабад','Кушчинор','Алишер Навои','Ок Олтин','Нурафшон','Навбахор','Истиклол','Навруз','Дустлик','Бунёдкор','Олтин Водий','Мукимий']}};
/* ↓ Контакты владельца по умолчанию; для отдельного объекта можно добавить 13-й элемент {n:'Имя',ph:'+998…',tg:'https://t.me/…'} */
const OWN={n:'Владелец объекта',ph:''};
/* ===== v2: данные, поиск, избранное, статусы, галерея ===== */
const ST={free:t('st_free'),rented:t('st_rented')},stl=o=>isSaved(o)?t('feed_asof',{date:shortSnapshotDate()}):(ST[o.status]||ST.free);
/* Объявления: data/listings.js + Telegram-бот (API). Черновики из админки видны только в браузере администратора. */
const LS='arenda_listings_v1';let A=null;try{A=JSON.parse(localStorage.getItem(LS))}catch(_){}
if(!Array.isArray(A))A=window.LISTINGS||[];
/* Normalize legacy/unknown statuses: only free and rented are supported. */
let statusMigration=false;A=A.map(o=>{const status=o.status==='rented'?'rented':'free';if(status!==o.status)statusMigration=true;return status===o.status?o:{...o,status}});
if(statusMigration){try{localStorage.setItem(LS,JSON.stringify(A))}catch(_){}}
let FAV=[];try{FAV=JSON.parse(localStorage.getItem('fav'))||[]}catch(_){}
const saveFav=()=>{try{localStorage.setItem('fav',JSON.stringify(FAV))}catch(_){}};
const fmt=n=>Number(n||0).toLocaleString('ru-RU'),cat=k=>CAT.find(c=>c.k===k),tel=p=>p?'tel:'+String(p).replace(/[^+\d]/g,''):'';
/* Перевод полей объявления для показа: тип сделки, единица цены, этаж, название объявлений из бота */
const TERM_KEY={'Посуточно':'term_daily','На месяц':'term_month','Продажа':'term_sale'},UNIT_KEY={'мес':'unit_month','сутки':'unit_day'};
const termOf=o=>TERM_KEY[o.term]?t(TERM_KEY[o.term]):o.term;
const unitOf=o=>o.unit?(UNIT_KEY[o.unit]?t(UNIT_KEY[o.unit]):o.unit):'';
const priceUnit=o=>`${t('sum')}${unitOf(o)?' / '+unitOf(o):''}`;
const floorOf=o=>o.floor_num!=null&&o.floor_num!==''?t('floor_n',{n:o.floor_num}):(o.floor||'—');
const titleOf=o=>{if(o.source!=='telegram_bot'||!o.kind)return o.title;const n=+o.rooms||0;
  if(o.kind==='apartment')return n?t('t_apartment_n',{n}):t('t_apartment');if(o.kind==='house')return n?t('t_house_n',{n}):t('t_house');
  return t('t_'+o.kind)||o.title};
const F0=()=>({q:'',dist:'',pmin:'',pmax:'',amin:'',amax:'',rooms:'',st:'',sort:'',fav:false});
let city='Алмалык',cur='all',dl='',sy=null,F=F0();
// Ошибка или ожидание ответа не означают, что в городе нет объектов.
let feedState=API_ENABLED?'loading':'ready',savedAt=0,slow=false;
const isSaved=o=>o.source==='telegram_bot' && savedAt>0;
function shortSnapshotDate(){
  const timeZone='Asia/Tashkent',date=new Date(savedAt);
  const year=new Intl.DateTimeFormat('en',{year:'numeric',timeZone});
  return date.toLocaleDateString('ru-RU',{day:'2-digit',month:'2-digit',
    year:year.format(date)===year.format(new Date())?undefined:'numeric',timeZone});
}
function feedNotice(saved,partial=false){
  if(feedState==='ready')return '';
  const busy=feedState==='loading';
  const date=saved?new Date(savedAt).toLocaleString('ru-RU',{
    timeZone:'Asia/Tashkent',day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit'
  }):'';
  if(saved&&busy)return `<div role="status">${t('feed_contacts',{date})}</div>`;
  const message=saved?t('feed_saved',{date}):partial?t('feed_partial'):busy?'':t('feed_help');
  return `<div role="status"><strong>${t(busy?(slow?'loading_listings':'feed_wait'):saved?'feed_refresh_error':'feed_error')}</strong>${message?`<p>${message}</p>`:''}</div>
    ${busy?'':`<button type="button" class="btn" data-retry>${t('feed_retry')}</button>`}`;
}
const dirPhotos=new IntersectionObserver(entries=>{
  for(const {target,isIntersecting} of entries){
    if(!isIntersecting)continue;
    target.style.setProperty('--im',`url("${IMG[target.dataset.go]}")`);
    dirPhotos.unobserve(target);
  }
},{rootMargin:'240px'});
function drawDirs(){
  if(!$('#dirs').children.length){
    $('#dirs').innerHTML=CAT.map(c=>`<div class="dc" data-go="${c.k}" tabindex="0" role="button">
      <h3>${c.t}</h3><p>${c.d}</p><ul>${c.s.map(x=>`<li>${x}</li>`).join('')}</ul><span></span></div>`).join('');
    $$('#dirs .dc').forEach(el=>dirPhotos.observe(el));
  }
  for(const el of $$('#dirs .dc')){
    const n=A.filter(x=>x.cat===el.dataset.go&&x.city===city).length;
    el.querySelector('span').textContent=feedState==='ready'||n?t('view_objects',{n}):t('feed_browse');
  }
}
const DL=['Посуточно','На месяц','Приобрести'],DLK={'Посуточно':'tab_daily','На месяц':'tab_month','Приобрести':'tab_sale'},DM={'Посуточно':'Посуточно','На месяц':'На месяц','Приобрести':'Продажа'};
// Названия из RentUz/bot/data/locations.json и короткие названия из старых объявлений.
const districtAliases=new Map(Object.entries({
  "Бектемирский": "Бектемир",
  "Мирабадский": "Мирабад",
  "Мирзо-Улугбекский": "Мирзо-Улугбек",
  "Сергелийский": "Сергели",
  "Алмазарский": "Алмазар",
  "Учтепинский": "Учтепа",
  "Чиланзарский": "Чиланзар",
  "Шайхантахурский": "Шайхантахур",
  "Юнусабадский": "Юнусабад",
  "Яккасарайский": "Яккасарай",
  "Яшнабадский": "Яшнабад",
  "Янгихаётский": "Янгихаят",
  "Нижняя терраса": "Нижняя Терраса",
  "Хим. Городок": "Хим.городок",
  "Депо": "Намуна (Депо)"
}));
const districtUZ=new Map(Object.entries({
  "Ойдин": "Oydin",
  "Радуга": "Raduga",
  "Телеграф": "Telegraf",
  "Космос": "Kosmos",
  "ГорГаз": "GorGaz",
  "5/1": "5/1",
  "5/2": "5/2",
  "5/3": "5/3",
  "67-квартал": "67-kvartal",
  "Чехово": "Chexovo",
  "Гагарино": "Gagarino",
  "Старый базар": "Eski bozor",
  "Шанхай": "Shanxay",
  "Навруз": "Navro‘z",
  "Интернат": "Internat",
  "ДСК": "DSK",
  "Депо": "Depo",
  "Нижняя Терраса": "Quyi terrasa",
  "Хим.городок": "Kimyogarlar shaharchasi",
  "Намуна (Депо)": "Namuna (Depo)",
  "Бектемир": "Bektemir",
  "Мирабад": "Mirobod",
  "Мирзо-Улугбек": "Mirzo Ulug‘bek",
  "Сергели": "Sergeli",
  "Алмазар": "Olmazor",
  "Учтепа": "Uchtepa",
  "Чиланзар": "Chilonzor",
  "Шайхантахур": "Shayxontohur",
  "Юнусабад": "Yunusobod",
  "Яккасарай": "Yakkasaroy",
  "Яшнабад": "Yashnobod",
  "Янгихаят": "Yangihayot"
}));
const districtKey=name=>districtAliases.get(name)||name||'';
const districtLabel=name=>window.LANG==='uz'?(districtUZ.get(districtKey(name))||name):districtKey(name);
const normalized=value=>value.toLowerCase().replace(/[‘’ʼ`]/g,"'");
const rows=()=>{const q=normalized(F.q.trim());return A.filter(o=>o.city===city&&(cur==='all'||o.cat===cur)&&(!dl||o.term===DM[dl])&&(!F.dist||districtKey(o.district)===F.dist)&&(!F.pmin||o.price>=+F.pmin)&&(!F.pmax||o.price<=+F.pmax)&&(!F.amin||o.area>=+F.amin)&&(!F.amax||o.area<=+F.amax)&&(!F.rooms||(F.rooms==='4'?o.rooms>=4:o.rooms===+F.rooms))&&(!F.st||o.status===F.st)&&(!F.fav||FAV.includes(o.id))&&(!q||normalized(`${o.title} ${titleOf(o)} ${o.district} ${districtUZ.get(districtKey(o.district))||''} ${o.desc}`).includes(q)))};
function favoriteLabel(o){
  return t(FAV.includes(o.id)?'remove_fav':'add_fav',{t:titleOf(o)});
}
function card(o){
  const f=FAV.includes(o.id),status=o.status||'free',title=titleOf(o);
  const cover=o.photos.length?`<button type="button" class="ph" data-g="${o.id}" aria-label="${t('see_photos',{t:title})}">
    <img loading="lazy" src="${o.photos[0]}" alt=""></button>
    <span class="cn2">${t('photos_n',{n:o.photos.length})}</span>`:`<div class="ph no-photo">${t('no_photo')}</div>`;
  return `<article class="lc s-${status}" data-i="${o.id}"><div class="pw">${cover}
    <span class="bd st-${isSaved(o)?'saved':status}">${stl(o)}</span>
    <button type="button" class="hr${f?' on':''}" data-f="${o.id}" aria-pressed="${f}" aria-label="${favoriteLabel(o)}">♥</button>
    </div><div class="cb"><div class="ch"><em>${cat(o.cat).t}</em><em>${termOf(o)}</em></div>
    <h3><a href="#obj-${o.id}">${title}</a></h3><div class="dd">${districtLabel(o.district)||cityName(o.city)}</div>
    <div class="pc">${fmt(o.price)} <small>${priceUnit(o)}</small></div>
    <div class="sp"><span>${o.area} ${t('m2')}</span><span>${o.rooms?t('rooms_n',{n:o.rooms}):floorOf(o)}</span></div>
    ${isSaved(o)?`<a class="cl2" href="#obj-${o.id}">${t('feed_open')}</a>`:status==='rented'||!o.phone?'':`<a class="cl2" href="${tel(o.phone)}">${t('call')}</a>`}</div></article>`;
}
function rangeValid(){
  const form=$('#flt'),errors=[];
  for(const [lo,hi,key] of [['pmin','pmax','price_range'],['amin','amax','area_range']]){
    const low=form.elements[lo],high=form.elements[hi];
    const negative=low.valueAsNumber<0||high.valueAsNumber<0;
    const message=negative?t('f_negative'):low.valueAsNumber>high.valueAsNumber?t(key):'';
    if(message)errors.push(message);
    for(const field of [low,high]){
      field.setCustomValidity(message);
      field.setAttribute('aria-invalid',String(!!message));
      if(message)field.setAttribute('aria-describedby','rangeError');
      else field.removeAttribute('aria-describedby');
    }
  }
  const alert=$('#rangeError');
  alert.hidden=!errors.length;
  alert.textContent=[...new Set(errors)].join(' ');
  return !errors.length;
}
const quickDeal=$('#quickDeal'),quickKind=$('#quickKind');
quickDeal.replaceChildren(new Option(t('any_deal'),''),...DL.map(key=>new Option(t(DLK[key]),key)));
quickKind.replaceChildren(new Option(t('any_kind'),'all'),...CAT.map(c=>new Option(c.t,c.k)));
quickDeal.onchange=()=>{dl=quickDeal.value;draw()};
quickKind.onchange=()=>{cur=quickKind.value;draw()};
function draw(){
  quickDeal.value=dl;
  quickKind.value=cur;
  if(!$('#dtabs').children.length){
    $('#dtabs').innerHTML=DL.map(d=>`<button data-d="${d}">${t(DLK[d])}</button>`).join('');
    const categories=[['all',t('all')],...CAT.map(c=>[c.k,c.t])];
    $('#tabs').innerHTML=categories.map(([k,label])=>`<button data-k="${k}">${label}</button>`).join('');
  }
  for(const button of $$('#dtabs button,#tabs button,#fv')){
    const pressed=button.id==='fv'?F.fav:button.dataset.d===dl||button.dataset.k===cur;
    button.classList.toggle('on',pressed);
    button.setAttribute('aria-pressed',String(pressed));
  }
  const valid=rangeValid(),r=valid?rows():[],s=F.sort;
  if(s)r.sort((a,b)=>s==='p'?a.price-b.price:s==='d'?b.price-a.price:b.area-a.area);
  $('#fn').textContent=FAV.length;
  const hasCity=A.some(o=>o.city===city);
  const ready=feedState==='ready',notice=$('#feedNotice');
  const visible=ready||hasCity;
  notice.hidden=ready||(hasCity&&feedState==='loading');
  if(!notice.hidden){
    const html=feedNotice(A.some(o=>o.city===city&&isSaved(o)),hasCity);
    if(notice.innerHTML!==html)notice.innerHTML=html;
  }else notice.replaceChildren();
  $('#catalog .hdg p').hidden=!hasCity;
  $('#catalog [data-i18n=cat_note]').hidden=!ready||!hasCity;
  $('#fc').textContent=visible&&valid?t('found',{n:r.length}):'';
  $('#gal').setAttribute('aria-busy',String(feedState==='loading'&&!hasCity));
  $('#gal').dataset.feed=feedState;
  updFltCount();
  let html=r.map(card).join('');
  if(valid&&!r.length&&hasCity)html=`<div class="empty"><p>${t('no_match')}</p><button type="button" data-clear class="btn">${t('feed_reset')}</button></div>`;
  if(valid&&!hasCity&&ready)html=`<div class="empty"><b>${t('empty_title',{city:cityName(city)})}</b><p>${t('empty_text')}</p><a class="btn" href="${OWNER_BOT}?start=list" target="_blank" rel="noopener">${t('empty_btn')}</a></div>`;
  $('#gal').innerHTML=html;
}
const sel=k=>{cur=k;draw()};
function fillDist(){
  const names=new Set([...CT[city].d,...A.filter(o=>o.city===city).map(o=>districtKey(o.district)).filter(Boolean)]);
  const select=$('#flt [name=dist]');
  select.replaceChildren(new Option(t('all_districts'),''),...[...names].map(x=>new Option(unesc(districtLabel(x)),unesc(x))));
  F.dist='';
}
$('#flt').oninput=e=>{if(e.target.name){F[e.target.name]=e.target.value;draw()}};
$('#flt').onsubmit=e=>{
  e.preventDefault();
  if(!rangeValid())return;
  if(fltT.offsetWidth&&fltF.classList.contains('open'))fltT.click();
  const target=$('#feedNotice').hidden?$('#gal'):$('#feedNotice');
  target.setAttribute('tabindex','-1');
  target.focus({preventScroll:true});
  target.scrollIntoView({block:'start'});
};
$('#flt').onreset=()=>setTimeout(()=>{F=F0();cur='all';dl='';draw()});
document.addEventListener('click',event=>{
  if(event.target.closest('[data-retry]'))loadBotListings();
  if(event.target.closest('[data-clear]'))$('#flt').reset();
});
$('#fv').onclick=()=>{F.fav=!F.fav;draw()};
/* Фильтры на телефоне спрятаны под кнопку «Фильтры» (на компьютере всегда открыты) */
const fltT=$('#fltToggle'),fltF=$('#flt');
if(fltT)fltT.onclick=()=>{const o=!fltF.classList.contains('open');fltF.classList.toggle('open',o);fltT.setAttribute('aria-expanded',String(o))};
function updFltCount(){const b=$('#fltN');if(!b)return;const n=['q','dist','pmin','pmax','amin','amax','rooms','st','sort'].filter(k=>F[k]).length+(F.fav?1:0);b.hidden=!n;b.textContent=n}
/* Акция в блоке «Выставить свою недвижимость»: дата из js/config.js, после окончания строка скрывается сама */
(()=>{const el=$('#promoLine'),v=window.RENT_PROMO_UNTIL;if(!el||!v)return;const d=new Date(v+'T23:59:59+05:00');if(isNaN(d)||d<new Date())return;
  const m=window.LANG==='uz'?['yanvar','fevral','mart','aprel','may','iyun','iyul','avgust','sentabr','oktabr','noyabr','dekabr']:['января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря'];
  const day=+v.slice(8,10),mon=m[+v.slice(5,7)-1];el.textContent=t('st3_promo',{date:window.LANG==='uz'?`${day}-${mon}`:`${day} ${mon}`});el.hidden=false})();
/* галерея */
const lb=document.createElement('dialog');lb.id='lb';lb.innerHTML=`<button class="x" aria-label="${t('close')}">×</button><button class="pv" aria-label="${t('prev_photo')}">‹</button><img alt=""><button class="nx" aria-label="${t('next_photo')}">›</button><p></p>`;document.body.append(lb);
let gp=[],gi=0,tx=0,galleryId=null;const show=()=>{lb.querySelector('img').src=gp[gi];lb.querySelector('p').textContent=`${gi+1} / ${gp.length}`},step=n=>{gi=(gi+n+gp.length)%gp.length;show()};
function openGal(id,i){const o=A.find(x=>x.id===id);if(!o?.photos.length)return;galleryId=id;gp=o.photos;gi=i||0;show();lb.showModal()}
lb.onclick=e=>{const b=e.target.closest('button');if(b&&b.classList.contains('x')||e.target===lb)lb.close();else if(b)step(b.classList.contains('nx')?1:-1)};
lb.ontouchstart=e=>{tx=e.touches[0].clientX};lb.ontouchend=e=>{const d=e.changedTouches[0].clientX-tx;if(Math.abs(d)>40)step(d<0?1:-1)};
addEventListener('keydown',e=>{if(lb.open&&(e.key==='ArrowRight'||e.key==='ArrowLeft'))step(e.key==='ArrowRight'?1:-1)});
/* клики */
document.addEventListener('click',e=>{const T=e.target,f=T.closest('[data-f]'),g=T.closest('[data-g]'),dc=T.closest('.dc'),b=T.closest('#tabs button'),d=T.closest('#dtabs button'),l=T.closest('.lc');
if(f){
  const id=+f.dataset.f,i=FAV.indexOf(id),o=A.find(x=>x.id===id);
  if(!o)return;
  i<0?FAV.push(id):FAV.splice(i,1);
  saveFav();
  if(F.fav)draw();
  $$('[data-f]').filter(x=>+x.dataset.f===id).forEach(x=>{
    x.classList.toggle('on',i<0);
    x.setAttribute('aria-pressed',String(i<0));
    if(x.classList.contains('hr'))x.setAttribute('aria-label',unesc(favoriteLabel(o)));
  });
  $('#fn').textContent=FAV.length;
}
else if(g)openGal(+g.dataset.g,+g.dataset.gi||0);
else if(dc){sel(dc.dataset.go);$('#catalog').scrollIntoView()}else if(b)sel(b.dataset.k);else if(d){dl=dl===d.dataset.d?'':d.dataset.d;draw()}
else if(l&&!T.closest('a.cl2')){
  sy=scrollY;
  if(!T.closest('a'))location.hash='obj-'+l.dataset.i;
}});
document.addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&e.target.matches('.dc,.gm')){e.preventDefault();e.target.click()}});
/* страница объекта */
const unesc=v=>{const d=document.createElement('textarea');d.innerHTML=String(v??'');return d.value};
/* Кнопка «Написать в Telegram»: админ может заменить ссылку или убрать кнопку (SITE_ASSETS.tg_overrides, ключ — id или bot:id; пустая строка — кнопки нет). */
const tgUrl=o=>{const ov=SITE_ASSETS.tg_overrides||{},key=(o.source==='telegram_bot'?'bot:':'')+o.id;const v=Object.prototype.hasOwnProperty.call(ov,key)?ov[key]:o.tg;
  try{const u=new URL(String(v||'').trim());return['http:','https:'].includes(u.protocol)?u:null}catch(_){return null}};
const tgHref=(o,msg)=>{const u=tgUrl(o);if(!u)return'';if(/^(t\.me|telegram\.me)$/i.test(u.hostname)&&!u.searchParams.has('text'))u.searchParams.set('text',decodeURIComponent(msg));return u.href};
const pageHTML=o=>{const ph=o.photos,t_=isSaved(o)?'':tel(o.phone),done=o.status==='rented',place=[cityName(o.city),districtLabel(o.district)].filter(Boolean).join(', '),msg=encodeURIComponent(unesc(t('tg_msg',{site:location.hostname,t:titleOf(o),place})));const T=titleOf(o);
return`<a class="bk" href="#catalog">${t('back_catalog')}</a>${isSaved(o)?`<div class="feed-notice">${feedNotice(true)}</div>`:''}<div class="ob"><div class="photos">${ph.length?`<div class="c3${ph.length>1?'':' one'}" tabindex="0" role="region" aria-roledescription="${t('carousel')}" aria-label="${t('photos_of',{t:T})}" data-c3="${o.id}"><div class="c3-stage">${ph.map((s,j)=>`<figure class="c3-it" data-i="${j}"><img src="${s}" alt="${t('photo_n',{t:T,n:j+1})}" draggable="false" ${j>2&&j<ph.length-2?'loading="lazy"':''}></figure>`).join('')}</div>${ph.length>1?`<button type="button" class="c3-nav c3-prev" aria-label="${t('prev_photo')}">‹</button><button type="button" class="c3-nav c3-next" aria-label="${t('next_photo')}">›</button>`:''}<span class="cn2 c3-count">1 / ${ph.length}</span></div>${ph.length>1?`<input type="range" class="c3-bar" min="0" max="${ph.length-1}" step="1" value="0" aria-label="${t('scroll_photos')}">`:''}
`:`<div class="no-photo">${t('no_photo')}</div>`}</div>
<div class="tx">${o.desc?`<h3>${t('desc')}</h3><p>${o.desc}</p>`:''}${o.features&&o.features.length?`<h3>${t('features')}</h3><ul class="pl">${o.features.map(y=>`<li>${y}</li>`).join('')}</ul>`:''}<p class="location-note">${t('area_hint')}
  <a href="https://yandex.uz/maps/?text=${encodeURIComponent(unesc(place))}" target="_blank" rel="noopener noreferrer">${t('area_map')} <svg width="16" height="16" viewBox="0 0 18 18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 14 14 4M5 4h9v9"/></svg></a></p>
</div>
<aside class="sd"><div class="ch"><em>${cat(o.cat).t}</em><em>${termOf(o)}</em><em class="st-${isSaved(o)?'saved':o.status||'free'}">${stl(o)}</em></div><h2>${T}</h2><div class="pc">${fmt(o.price)} <small>${priceUnit(o)}</small></div><div class="sg"><div><b>${t('city')}</b>${cityName(o.city)}</div><div><b>${t('district')}</b>${districtLabel(o.district)||'—'}</div><div><b>${t('area')}</b>${o.area} ${t('m2')}</div><div><b>${t('floor')}</b>${floorOf(o)}</div>${o.rooms?`<div><b>${t('rooms')}</b>${o.rooms}</div>`:''}</div>
${isSaved(o)?'':done?`<p class="note">${t('already',{s:ST.rented.toLowerCase()})}</p>`:`<div class="own"><small>${t('owner_contacts')}</small><b>${o.owner||t('owner_default')}</b>${t_?`<a href="${t_}">${o.phone}</a>`:''}</div>${t_?`<a class="btn" href="${t_}">${t('call_owner')}</a>`:''}`}${!isSaved(o)&&tgHref(o,msg)&&!done?`<a class="btn w" href="${escHTML(tgHref(o,msg))}" target="_blank" rel="noopener">${t('write_tg')}</a>`:''}<button type="button" class="btn w${FAV.includes(o.id)?' on':''}" data-f="${o.id}" aria-pressed="${FAV.includes(o.id)}">${t('fav')}</button>
  ${done?'':`<p class="safe-short">${t('safe_short')}</p>`}</aside></div>${done||!t_?'':`<a class="fcall" href="${t_}">${t('call_owner')}</a>`}`};
const MD=document.querySelector('meta[name=description]'),D0=MD.content;const OG=document.querySelector('meta[property="og:image"]');if(OG)OG.content=new URL(siteAsset('social_preview'),document.baseURI).href;
function ld(o){let s=$('#ldo');if(!s){s=document.createElement('script');s.id='ldo';s.type='application/ld+json';document.head.append(s)}s.textContent=o?JSON.stringify({'@context':'https://schema.org','@type':'Product',name:o.title,description:o.desc,image:o.photos[0],offers:{'@type':'Offer',priceCurrency:'UZS',price:o.price,availability:o.status==='free'?'https://schema.org/InStock':'https://schema.org/SoldOut'}}):''}
/* ===== 3D-карусель фото на странице объекта: свайп/перетаскивание, стрелки, ползунок, по кругу ===== */
function initC3(root,id){
  if(!root)return;
  const items=[...root.querySelectorAll('.c3-it')],n=items.length,bar=root.parentElement.querySelector('.c3-bar'),count=root.querySelector('.c3-count');
  let pos=0,drag=null;
  const wrap=v=>((v%n)+n)%n;
  const rel=(i,p)=>{let d=i-p;if(n>1){d=((d%n)+n)%n;if(d>n/2)d-=n}return d};
  const paint=(animate=true)=>{
    root.classList.toggle('dragging',!animate);
    items.forEach((el,i)=>{
      const d=rel(i,pos),a=Math.abs(d),c=Math.min(a,3);
      el.style.transform=`translateX(${d*58}%) translateZ(${-c*140}px) rotateY(${Math.max(-1,Math.min(1,d))*-38}deg) scale(${1-Math.min(a,2)*.08})`;
      el.style.zIndex=String(100-Math.round(a*10));
      el.style.opacity=a>2.4?'0':a>1.4?'.55':'1';
      el.style.pointerEvents=a>1.5?'none':'auto';
      el.classList.toggle('on',a<.5);
    });
    const cur=wrap(Math.round(pos));
    if(count)count.textContent=`${cur+1} / ${n}`;
    if(bar&&!bar.matches(':active'))bar.value=cur;
  };
  const go=t=>{pos=Math.round(t);paint();};
  root.querySelector('.c3-prev')?.addEventListener('click',e=>{e.stopPropagation();go(pos-1)});
  root.querySelector('.c3-next')?.addEventListener('click',e=>{e.stopPropagation();go(pos+1)});
  bar?.addEventListener('input',()=>{const target=+bar.value,cur=wrap(Math.round(pos));pos=Math.round(pos)+rel(target,cur);paint()});
  root.addEventListener('keydown',e=>{if(e.key==='ArrowLeft'){e.preventDefault();go(pos-1)}else if(e.key==='ArrowRight'){e.preventDefault();go(pos+1)}else if(e.key==='Enter')openGal(id,wrap(Math.round(pos)))});
  const stage=root.querySelector('.c3-stage');
  stage.addEventListener('pointerdown',e=>{if(e.button>0)return;drag={x:e.clientX,p:pos,moved:false,id:e.pointerId}});
  stage.addEventListener('pointermove',e=>{if(!drag||n<2)return;const dx=e.clientX-drag.x;if(Math.abs(dx)>6&&!drag.moved){drag.moved=true;stage.setPointerCapture?.(drag.id)}
    if(drag.moved){const w=stage.clientWidth*.58||1;pos=drag.p-dx/w;paint(false)}});
  const end=e=>{if(!drag)return;const d=drag;drag=null;
    if(d.moved){const v=pos-d.p;go(Math.abs(v)<.2&&Math.abs(v)>.02?d.p+Math.sign(v):pos);return}
    paint();const it=e.target.closest&&e.target.closest('.c3-it');if(!it)return;const i=+it.dataset.i,d2=rel(i,pos);
    if(Math.abs(d2)<.5)openGal(id,i);else go(pos+d2)};
  stage.addEventListener('pointerup',end);stage.addEventListener('pointercancel',()=>{if(drag){drag=null;go(pos)}});
  stage.addEventListener('dragstart',e=>e.preventDefault());
  paint();
}
function route(refresh=false){const m=/^#obj-(\d+)$/.exec(location.hash),o=m&&A.find(x=>x.id===+m[1]),b=document.body;
if(m&&!o){
  const notice=feedState==='ready'?`<p role="status">${t('feed_missing')}</p>`:feedNotice(false);
  $('#obj').innerHTML=`<a class="bk" href="#catalog">${t('back_catalog')}</a><div class="feed-notice">${notice}</div>`;
  b.classList.add('pg');document.title=T0;MD.content=D0;ld();scrollTo({top:0,behavior:'instant'});return;
}
if(o){
  const keepPosition=refresh===true&&!!$('#obj .sd');
  const prevSlide=keepPosition?$('#obj .c3-it.on')?.dataset.i:null;
  $('#obj').innerHTML=pageHTML(o);$('#obj .bk').onclick=e=>{if(sy!=null){e.preventDefault();history.back()}};initC3($('#obj .c3'),o.id);
  const slider=$('#obj .c3-bar');
  if(slider&&prevSlide){slider.value=prevSlide;slider.dispatchEvent(new Event('input'))}
  bind($('#obj'));b.classList.add('pg');if(!keepPosition)scrollTo({top:0,behavior:'instant'});document.title=unesc(`${titleOf(o)}, ${districtLabel(o.district)}, ${cityName(o.city)} — ${fmt(o.price)} ${t('sum')}`);MD.content=o.desc;ld(isSaved(o)?null:o)}
else if(b.classList.contains('pg')){b.classList.remove('pg');document.title=T0;MD.content=D0;ld();sy!=null?scrollTo({top:sy,behavior:'instant'}):$('#catalog').scrollIntoView()}}
function setCity(c){city=c;try{localStorage.setItem('city',c)}catch(_){}
const configured=HERO[c]||[];const h=configured.some(Boolean)?configured:null;
if(h){
  /* Resolve asset paths against the actual page URL, including installations in subfolders. */
  cityHeroMobile.srcset=new URL(h[1]||h[0],document.baseURI).href;
  cityHeroImage.src=new URL(h[0]||h[1],document.baseURI).href;
  cityHeroImage.alt=t('hero_alt')+' — '+cityName(c);
  cityHero.hidden=false;
}else{
  cityHero.hidden=true;
  setFallback();
  cityHeroMobile.removeAttribute('srcset');
  cityHeroImage.removeAttribute('src');
}
$('#cv').textContent=cityName(c);$$('#cu button').forEach(b=>{
  b.classList.toggle('on',b.dataset.c===c);
  b.setAttribute('aria-selected',String(b.dataset.c===c));
});$$('.cl').forEach(e=>e.textContent=window.LANG==='uz'?cityIn(c):CT[c].p);$$('.cn').forEach(e=>e.textContent=cityName(c));
fillDist();drawDirs();draw();heroVideo()}
$$('#cu button').forEach(b=>{b.textContent=cityName(b.dataset.c)});
const cs=$('#cs'),cbn=$('#cb'),cu=$('#cu'),cls=()=>{cu.hidden=true;cs.classList.remove('open');cbn.setAttribute('aria-expanded','false')};
cbn.onclick=()=>{const o=cu.hidden;cu.hidden=!o;cs.classList.toggle('open',o);cbn.setAttribute('aria-expanded',String(o))};
// При переключении города меняется высота видео над разделами.
cu.onclick=e=>{
  const button=e.target.closest('button');
  if(!button)return;
  if(cityPage){
    const link=$$('.city-links a[data-city]').find(a=>a.dataset.city===button.dataset.c);
    cls();
    if(link&&button.dataset.c!==cityPage){
      const url=new URL(link.href);
      if(location.hash==='#catalog')url.hash='catalog';
      location.assign(url);
    }
    return;
  }
  const anchor=[...document.querySelectorAll('.wrap > section,footer')]
    .find(section=>section.getBoundingClientRect().bottom>hd.offsetHeight);
  const top=anchor?.getBoundingClientRect().top;
  setCity(button.dataset.c);
  const url=new URL(location.href);
  if(url.searchParams.has('city')){
    url.searchParams.set('city',city);
    history.replaceState(history.state,'',url);
  }
  cls();
  cbn.focus({preventScroll:true});
  if(anchor&&top<=hd.offsetHeight+1)scrollBy({top:anchor.getBoundingClientRect().top-top,behavior:'instant'});
};
document.addEventListener('click',e=>{if(!cs.contains(e.target))cls()});addEventListener('keydown',e=>{if(e.key==='Escape')cls()});addEventListener('hashchange',route);
/* header, burger, scroll-spy */
const hd=$('#hd'),bgr=$('#bgr');
new IntersectionObserver(([e])=>{if(!document.body.classList.contains('scrub'))hd.classList.toggle('on',!e.isIntersecting)},{rootMargin:'-80px 0px 0px 0px'}).observe($('#home'));
function closeMenu(){
  hd.classList.remove('open');
  bgr.setAttribute('aria-expanded','false');
}
bgr.onclick=()=>{
  cls();
  bgr.setAttribute('aria-expanded',String(hd.classList.toggle('open')));
};
document.addEventListener('click',e=>{
  if(!bgr.contains(e.target)&&(!$('#lk').contains(e.target)||e.target.closest('a')))closeMenu();
});
addEventListener('keydown',e=>{
  if(e.key==='Escape'&&hd.classList.contains('open')){closeMenu();bgr.focus({preventScroll:true})}
});
const nav=$$('#lk a:not(.btn)');
const so=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting)nav.forEach(a=>a.classList.toggle('on',a.getAttribute('href')==='#'+e.target.id))}),{rootMargin:'-40% 0px -55% 0px'});
['home','directions','catalog','owner','faq','safety','contacts'].forEach(id=>so.observe(document.getElementById(id)));
$('#yr').textContent=new Date().getFullYear();
/* ===== Объявления и реклама из Telegram-бота (API на Render) ===== */
const escHTML=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const httpsUrl=u=>{try{const x=new URL(String(u||''));return x.protocol==='https:'?x.href.replace(/['()"<>]/g,c=>'%'+c.charCodeAt(0).toString(16).toUpperCase()):''}catch(_){return''}};
const KINDS=['apartment','house','office','shop','warehouse'],DEALS=['rent','daily','sale'];
const fromBot=o=>({...o,id:+o.id,source:'telegram_bot',cat:CAT.some(c=>c.k===o.cat)?o.cat:'flat',kind:KINDS.includes(o.kind)?o.kind:'',deal:DEALS.includes(o.deal)?o.deal:'rent',
  number:escHTML(o.number),floor_num:Number.isFinite(+o.floor_num)&&o.floor_num!==null&&o.floor_num!==''?+o.floor_num:null,published:escHTML(o.published),title:escHTML(o.title),city:escHTML(o.city),district:escHTML(o.district),desc:escHTML(o.desc),
  owner:escHTML(o.owner),phone:escHTML(o.phone),floor:escHTML(o.floor),term:escHTML(o.term),unit:escHTML(o.unit),features:(o.features||[]).map(escHTML),
  photos:(o.photos||[]).map(httpsUrl).filter(Boolean),tg:httpsUrl(o.tg),status:o.status==='rented'?'rented':'free',area:+o.area||0,rooms:+o.rooms||0,price:+o.price||0});
/* Фоновый запрос продолжается, пока пользователь просматривает карточки. */
async function apiGet(path){
  const ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),savedAt?120000:70000);
  try{const r=await fetch(`${API_BASE}${path}`,{cache:'no-store',signal:ctrl.signal});if(!r.ok)throw new Error(`API HTTP ${r.status}`);return await r.json()}
  finally{clearTimeout(timer)}
}
// Сохраняем только корректные ответы. Даже недавняя копия не подтверждает доступность объекта.
const BOT_CACHE='rent_bot_listings_v1',MAX_AGE=24*60*60*1000;
let fetching=false,expiryTimer;
// A static cover can be reused only for the exact same public photo.
const preview=window.RENT_PREVIEW;
const previewCovers=new Map();
for(const row of preview?.items||[]){
  if(row.photos?.[0]&&/^\/assets\/catalog\/\d+\.(jpg|png)$/.test(row.cover)){
    previewCovers.set(row.photos[0],new URL(row.cover,location.origin).href);
  }
}
function parseListings(payload){
  const items=Array.isArray(payload)?payload:payload?.items;
  if(!Array.isArray(items)||items.some(o=>!o||!Number.isSafeInteger(+o.id)||+o.id<=0||
    typeof o.city!=='string'||!o.city.trim()||(o.photos!=null&&!Array.isArray(o.photos))||
    (o.features!=null&&!Array.isArray(o.features))))throw new Error('Invalid listings response');
  return items.map(raw=>{
    const row=fromBot(raw);
    const cover=previewCovers.get(row.photos[0]);
    if(cover)row.photos[0]=cover;
    return row;
  });
}
function replaceBotItems(items){
  A=[...items,...A.filter(o=>o.source!=='telegram_bot'&&o.source!=='bot')];
}
function refreshCatalog(){
  const district=F.dist;
  fillDist();
  const select=$('#flt [name=dist]');
  if(district&&Array.from(select.options).some(o=>o.value===district))F.dist=select.value=district;
  if(lb.open&&galleryId!==null){
    const current=A.find(o=>o.id===galleryId);
    if(!current?.photos.length){lb.close();gp=[]}
    else{gp=current.photos;gi=Math.min(gi,gp.length-1);show()}
  }
  drawDirs();draw();route(true);
}
function discardCache(){
  try{localStorage.removeItem(BOT_CACHE)}catch(_){}
}
// Persist only the public card fields. Even an empty live response supersedes
// an older build: never reintroduce a withdrawn listing from that build.
function cardFields({id,city,district,cat,kind,term,deal,area,rooms,floor_num,price,unit,status,photos}){
  return {id,city,district,cat,kind,term,deal,area,rooms,floor_num,price,unit,status,photos};
}
function readCache(){
  replaceBotItems([]);
  let cache;
  try{cache=JSON.parse(localStorage.getItem(BOT_CACHE))}catch(_){discardCache()}
  const now=Date.now();
  if(cache&&(!Number.isFinite(cache.t)||cache.t>now||!Array.isArray(cache.items))){
    discardCache();cache=null;
  }
  // When there is no newer local result, use the dated preview during startup.
  // A build snapshot older than a day is for the initial preview only.
  const fromBuild=preview?.items?.length&&Number.isFinite(preview.t)&&(!cache||preview.t>cache.t);
  const source=fromBuild?preview:cache;
  if(!source)return;
  const age=Math.max(0,now-source.t);
  if(!preview?.items?.length&&age>=MAX_AGE)return discardCache();
  try{
    const items=parseListings(source.items.map(cardFields));
    if(!items.length)return;
    replaceBotItems(items);
    savedAt=source.t;
    if(age<MAX_AGE)expiryTimer=setTimeout(()=>{
      if(feedState==='loading')return;
      savedAt=0;replaceBotItems([]);refreshCatalog();
    },MAX_AGE-age);
  }catch(_){if(!fromBuild)discardCache()}
}
async function loadBotListings(){
  if(!API_ENABLED||fetching)return;
  fetching=true;
  const delayed=setTimeout(()=>{
    if(A.some(o=>o.city===city))return;
    slow=true;
    draw();
    if(!$('#obj .sd')&&document.body.classList.contains('pg'))route();
  },6000);
  if(feedState!=='loading'){
    feedState='loading';drawDirs();draw();route();
  }
  try{
    let payload;
    try{payload=await apiGet('/api/listings')}
    catch(error){
      if(!savedAt||!navigator.onLine||error.name==='AbortError')throw error;
      // A waking server may send a temporary error before it is ready.
      await new Promise(resolve=>setTimeout(resolve,1800));
      payload=await apiGet('/api/listings');
    }
    const items=parseListings(payload);
    clearTimeout(expiryTimer);
    savedAt=0;
    replaceBotItems(items);
    feedState='ready';
    try{localStorage.setItem(BOT_CACHE,JSON.stringify({t:Date.now(),items:(Array.isArray(payload)?payload:payload.items).map(cardFields)}))}
    catch(_){discardCache()}
  }catch(error){
    feedState='error';
    if(savedAt&&Date.now()-savedAt>=MAX_AGE){
      savedAt=0;replaceBotItems([]);
    }
    console.warn('Could not refresh listings',error);
  }finally{clearTimeout(delayed);slow=false;fetching=false}
  refreshCatalog();
}
async function loadBotAds(){
  if(!API_ENABLED)return;
  try{
    const ads=(await apiGet('/api/ads')).filter(ad=>httpsUrl(ad.image));
    if(!ads.length)return;
    let i=0;
    const show=()=>{const ad=ads[i++%ads.length];SITE_ASSETS.ad_image=httpsUrl(ad.image);SITE_ASSETS.ad_link=httpsUrl(ad.link)||OWNER_BOT+'?start=ad';applyAdBanner()};
    show();if(ads.length>1)setInterval(show,8000);
  }catch(error){console.warn('Ads API is unavailable.',error)}
}

/* ===== Алмалык на компьютере: фоновое видео первого экрана, которое проигрывается прокруткой =====
   Видео не играет само: каждый сдвиг прокрутки показывает следующий кадр. Когда видео дошло до конца,
   остальная страница поднимается снизу и перекрывает его, а само видео остаётся на месте. */
const HERO_VIDEO={'Алмалык':{src:'assets/video/almalyk-hero.mp4',poster:'assets/video/almalyk-hero-poster.jpg'}};
const hv=$('#heroVideo'),hs=$('#heroScrub'),homeEl=$('#home'),wrapEl=$('.wrap'),DESK=matchMedia('(min-width:761px)');
let scrubOn=false,vTarget=0,vRaf=0,vKey='',vFailed=false;
function scrubTick(){
  vRaf=0;if(!scrubOn)return;
  const top=wrapEl.getBoundingClientRect().top;
  homeEl.style.visibility=top<=0?'hidden':'';
  hd.classList.toggle('on',top<80);
  const d=hs.offsetHeight;
  if(!hv.hasAttribute('src')&&scrollY>0&&scrollY<d&&(!location.hash||location.hash==='#home')){
    // Видео запрашивается только во время прокрутки обложки.
    hv.preload='auto';
    hv.src=absUrl(vKey);
  }
  const dur=hv.duration;if(!dur||!d)return;
  vTarget=Math.min(1,Math.max(0,scrollY/d))*Math.max(0,dur-0.05);
  if(!hv.seeking&&Math.abs(hv.currentTime-vTarget)>0.02)hv.currentTime=vTarget;
}
const scrubReq=()=>{if(scrubOn&&!vRaf)vRaf=requestAnimationFrame(scrubTick)};
hv.addEventListener('seeked',()=>{if(scrubOn&&Math.abs(hv.currentTime-vTarget)>0.02)hv.currentTime=vTarget});
hv.addEventListener('loadedmetadata',scrubReq);
hv.addEventListener('error',()=>{vFailed=true;heroVideo()});
addEventListener('scroll',scrubReq,{passive:true});addEventListener('resize',scrubReq);
const reduceMotion=matchMedia('(prefers-reduced-motion: reduce)');
function heroVideo(){
  const cfg=!cityPage&&HERO_VIDEO[city];
  const on=!!cfg&&DESK.matches&&!vFailed&&!reduceMotion.matches&&!navigator.connection?.saveData;
  if(on&&vKey!==cfg.src){
    vKey=cfg.src;
    hv.poster=absUrl(cfg.poster);
  }
  hv.hidden=!on;hs.hidden=!on;document.body.classList.toggle('scrub',on);
  if(on)cityHero.hidden=true;else cityHero.hidden=!cityHeroImage.getAttribute('src');
  if(scrubOn&&!on){homeEl.style.visibility='';hd.classList.toggle('on',homeEl.getBoundingClientRect().bottom<80)}
  scrubOn=on;scrubReq();
}
DESK.addEventListener?.('change',heroVideo);
reduceMotion.addEventListener?.('change',heroVideo);

/* Временно показываем только города из js/config.js (RENT_ACTIVE_CITIES) */
const ACTIVE=Array.isArray(window.RENT_ACTIVE_CITIES)&&window.RENT_ACTIVE_CITIES.some(c=>CT[c])?window.RENT_ACTIVE_CITIES.filter(c=>CT[c]):Object.keys(CT);
$$('#cu button').forEach(b=>{if(!ACTIVE.includes(b.dataset.c))b.closest('li').hidden=true});
const okCity=c=>CT[c]&&ACTIVE.includes(c);
let sv=null;try{sv=localStorage.getItem('city')}catch(_){}
/* Ссылка из бота: ?city=Ташкент&deal=sale — открыть сразу нужный город и тип сделки. */
const QS=new URLSearchParams(location.search),qCity=QS.get('city');if(QS.get('deal')==='sale')dl='Приобрести';else if(QS.get('deal')==='daily')dl='Посуточно';
if(QS.get('deal')==='rent')dl='На месяц';
if(cityPage||QS.get('kind')==='flat')cur='flat';
if(API_ENABLED)readCache();
setCity(okCity(cityPage)?cityPage:okCity(qCity)?qCity:okCity(sv)?sv:ACTIVE[0]);
if(cityPage){
  const preset=QS.get('district');
  const select=fltF.elements.dist;
  if(preset&&[...select.options].some(o=>o.value===preset)){
    F.dist=preset;
    select.value=preset;
    draw();
  }
}
// Передаём фильтры только при переключении языка в этой вкладке.
const LANGUAGE_SEARCH='rent_language_search';
document.addEventListener('languagechangebefore',e=>{
  const u=e.detail;
  const catalog=$('#catalog').getBoundingClientRect();
  if(!document.body.classList.contains('pg')&&catalog.top<innerHeight/2&&catalog.bottom>hd.offsetHeight)u.hash='catalog';
  try{sessionStorage.setItem(LANGUAGE_SEARCH,JSON.stringify({to:u.href,city,filters:F,cur,dl,open:fltF.classList.contains('open')}))}catch(_){}
});
function restoreSearch(){
  let last;
  try{
    last=JSON.parse(sessionStorage.getItem(LANGUAGE_SEARCH));
    sessionStorage.removeItem(LANGUAGE_SEARCH);
  }catch(_){return}
  if(!last||last.to!==location.href||last.city!==city)return;
  for(const key of Object.keys(F0())){
    const value=last.filters?.[key];
    if(key==='fav')F.fav=value===true;
    else if(typeof value==='string'){
      const el=fltF.elements[key];
      el.value=value;
      F[key]=el.value;
    }
  }
  cur=CAT.some(c=>c.k===last.cur)?last.cur:'all';
  dl=DL.includes(last.dl)?last.dl:'';
  if(last.open)fltT.click();
  draw();
}
restoreSearch();
route();
loadBotListings();loadBotAds();
// The first set of cards never waits for an external font stylesheet.
const siteFonts=$('#siteFonts');
if(siteFonts)siteFonts.media='all';
