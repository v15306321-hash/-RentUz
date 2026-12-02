'use strict';
/* Пароль хранится только в виде хэша PBKDF2 (310 000 итераций) — в коде его не прочитать. */
const PW_SALT='7c6b420bc3a2c2400d73fc14c82a4e87',PW_HASH='7745f743331314f9e87fb176cffeb31bd234cc8d05fd9456ca79af284b52ed48',PW_ITER=310000,K='arenda_listings_v1',ASSET_KEY='rent_site_assets_v1',MAX_PHOTOS=12,MAX_LISTINGS_CHARS=2200000;
const $=s=>document.querySelector(s);
const CITIES=['Алмалык','Ташкент','Самарканд','Андижан','Наманган','Нукус','Фергана','Карши','Бухара','Коканд'];
const CATS={flat:'Квартиры',house:'Дома и дачи',office:'Офисы',shop:'Магазины и склады'};
const TERMS=['Посуточно','На месяц','Продажа'];
const STS={free:'Свободно',rented:'Занято'};
let A=null;
try{A=JSON.parse(localStorage.getItem(K))}catch(_){}
if(!Array.isArray(A))A=JSON.parse(JSON.stringify(window.LISTINGS||[]));
const normalize=rows=>rows.map(o=>({...o,status:o.status==='rented'?'rented':'free',photos:Array.isArray(o.photos)?o.photos:[]}));
const beforeNormalize=JSON.stringify(A);A=normalize(A);
const serialized=()=>JSON.stringify(A);
const save=()=>{
  try{
    const raw=serialized();
    if(raw.length>MAX_LISTINGS_CHARS){alert('Данные слишком большие для локального хранения браузера. Удалите часть фотографий или загрузите изображения меньшего размера, затем повторите сохранение.');return false;}
    localStorage.setItem(K,raw);return true;
  }catch(_){alert('Браузер не смог сохранить изменения. Возможно, превышен лимит локального хранилища. Скачайте listings.js, чтобы сохранить текущие данные.');return false;}
};
const img=p=>/^(https?:|data:|blob:|\/)/.test(p)?p:'../'+p;
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
if(JSON.stringify(A)!==beforeNormalize)save();
const FLD=[
  ['title','Название'],['city','Город',CITIES],['cat','Категория',CATS],['term','Срок',TERMS],
  ['district','Район'],['area','Площадь, м²','number'],['rooms','Комнат (0 — не жилое)','number'],
  ['floor','Этаж / участок'],['price','Цена, сум','number'],['status','Статус',STS],
  ['phone','Телефон владельца (пусто — общий)'],['owner','Имя владельца'],
  ['tg','Ссылка кнопки «Написать в Telegram» (пусто — кнопки нет)','url'],
  ['desc','Описание','textarea'],['features','Преимущества (по одному в строке)','textarea']
];
let city=CITIES[0],photoDraft=[],uploading=false;
const ASSET_DEFS=[
  ['home_desktop','Главная — фон для компьютера','../assets/img/7a7fc5e5.jpg'],
  ['home_mobile','Главная — фон для телефона','../assets/img/6416a0d7.jpg'],
  ['category_flat','Обложка категории — квартиры','../assets/img/2ebe49ee.jpg'],
  ['category_house','Обложка категории — дома','../assets/img/2bfb3551.jpg'],
  ['category_office','Обложка категории — офисы','../assets/img/749b4895.jpg'],
  ['category_shop','Обложка категории — магазины и склады','../assets/img/9e927aa2.jpg'],
  ['social_preview','Изображение предпросмотра ссылки','../assets/img/2ebe49ee.jpg'],
  ['ad_image','Рекламный блок — изображение баннера',null],
  ...['Алмалык','Ташкент','Самарканд','Андижан','Наманган','Нукус','Фергана','Карши','Бухара','Коканд'].flatMap((name)=>{const key={Алмалык:'almalyk',Ташкент:'tashkent',Самарканд:'samarkand',Андижан:'andijan',Наманган:'namangan',Нукус:'nukus',Фергана:'fergana',Карши:'karshi',Бухара:'bukhara',Коканд:'kokand'}[name];const fallbacks={Ташкент:['../assets/img/city-tashkent-desktop.jpg','../assets/img/city-tashkent-mobile.jpg'],Самарканд:['../assets/img/city-samarkand-desktop.jpg','../assets/img/city-samarkand-mobile.jpg'],Андижан:['../assets/img/city-andijan-desktop.jpg','../assets/img/city-andijan-mobile.jpg'],Наманган:['../assets/img/city-namangan-desktop.jpg','../assets/img/city-namangan-mobile.jpg'],Нукус:['../assets/img/city-nukus-desktop.jpg','../assets/img/city-nukus-mobile.jpg']}[name]||[null,null];return [[`city_${key}_desktop`,`Город ${name} — компьютер`,fallbacks[0]],[`city_${key}_mobile`,`Город ${name} — телефон`,fallbacks[1]]]})
];
let siteAssets={...(window.RENT_SITE_ASSETS||{})};
try{siteAssets={...siteAssets,...JSON.parse(localStorage.getItem(ASSET_KEY)||'{}')}}catch(_){}
function renderAssetGrid(){
  $('#assetGrid').innerHTML=ASSET_DEFS.map(([key,label,fallback])=>{const src=siteAssets[key]||fallback;return `<div class="asset-card" data-asset-card="${key}">${src?`<img src="${esc(src)}" alt="${esc(label)}">`:'<div class="asset-empty">Изображение пока не задано</div>'}<strong>${esc(label)}</strong><label class="b g asset-file">Заменить изображение<input type="file" accept="image/*" data-asset-file="${key}"></label><button class="b g" type="button" data-asset-reset="${key}">Сбросить</button></div>`}).join('');
}
function saveSiteAssets(){
  try{const raw=JSON.stringify(siteAssets);if(raw.length>4_200_000)throw new Error('Суммарный объём изображений слишком большой для локального хранилища.');localStorage.setItem(ASSET_KEY,raw);window.RENT_SITE_ASSETS=siteAssets;return true;}
  catch(error){alert(error.message||'Не удалось сохранить изображения в браузере.');return false;}
}
renderAssetGrid();
$('#adLinkInput').value=siteAssets.ad_link||'https://t.me/Arenda_UZB_bot?start=ad';
$('#saveAdLink').addEventListener('click',()=>{
  const value=$('#adLinkInput').value.trim();
  if(value){
    let parsed;
    try{parsed=new URL(value)}catch(_){alert('Введите корректную ссылку, например https://example.com');return;}
    if(!['http:','https:'].includes(parsed.protocol)){alert('Разрешены только ссылки http:// и https://');return;}
    siteAssets.ad_link=parsed.href;
  }else{delete siteAssets.ad_link;}
  if(saveSiteAssets())$('#assetStatus').textContent='Ссылка рекламного блока сохранена. Скачайте site-assets.js и замените файл в проекте сайта.';
});
const opts=(t,v)=>(Array.isArray(t)?t.map(x=>[x,x]):Object.entries(t)).map(([a,b])=>`<option value="${esc(a)}"${a===v?' selected':''}>${esc(b)}</option>`).join('');
function list(){
  $('#tb').innerHTML=A.filter(o=>o.city===city).map(o=>`<tr>
    <td>${o.photos?.[0]?`<img src="${esc(img(o.photos[0]))}" alt="">`:''}</td>
    <td>${esc(o.title)}</td><td>${esc(o.district)}</td>
    <td>${(Number(o.price)||0).toLocaleString('ru-RU')}</td>
    <td><select data-s="${o.id}">${opts(STS,o.status)}</select></td>
    <td><button class="b g" data-e="${o.id}">Изменить</button> <button class="b r" data-d="${o.id}">Удалить</button></td>
  </tr>`).join('')||'<tr><td colspan="6">Объектов нет — нажмите «Добавить объект».</td></tr>';
}
function drawPhotoDraft(){
  const grid=$('#photoGrid');if(!grid)return;
  grid.innerHTML=photoDraft.map((src,i)=>`<div class="photo-card">
    <img src="${esc(img(src))}" alt="Фото ${i+1}">
    <span>Фото ${i+1}</span>
    <button class="b r" type="button" data-photo-remove="${i}">Удалить</button>
  </div>`).join('')||'<p class="upload-note">Фотографии ещё не добавлены.</p>';
}
function edit(id){
  const old=A.find(x=>x.id===id);
  const o=old||{city,cat:'flat',term:'На месяц',status:'free'};
  photoDraft=[...(Array.isArray(o.photos)?o.photos:[])];
  $('#ef').innerHTML=FLD.map(([k,l,t])=>{
    const v=o[k]??'',c=t==='textarea'||k==='title'?' class="c"':'';let control;
    if(t==='textarea')control=`<textarea name="${k}" rows="3">${esc(Array.isArray(v)?v.join('\n'):v)}</textarea>`;
    else if(t&&t!=='number'&&t!=='url')control=`<select name="${k}">${opts(t,v)}</select>`;
    else control=`<input name="${k}" type="${t||'text'}" value="${esc(v)}"${t==='url'?' placeholder="https://t.me/username" inputmode="url"':''}>`;
    return `<label${c}>${l}${control}</label>`;
  }).join('')+
  `<section class="c upload-box">
    <strong>Фотографии объекта</strong>
    <div id="photoGrid"></div>
    <div class="upload-actions">
      <label class="b file-label">Загрузить фотографии<input type="file" id="photoFiles" accept="image/*" multiple></label>
      <span class="upload-note">Можно выбрать сразу несколько файлов</span>
    </div>
    <p class="upload-note">Поддерживаются JPG, PNG, WebP и другие форматы изображений. Фото автоматически уменьшаются до подходящего размера и сохраняются в карточке объекта. Максимум ${MAX_PHOTOS} фотографий на объект.</p>
    <div id="uploadStatus" role="status" aria-live="polite"></div>
  </section>
  <div class="c bar"><button class="b" id="saveListing">Сохранить</button><button class="b g" type="button" id="cancelEdit">Отмена</button></div>`;
  $('#ef').dataset.id=o.id||'';
  drawPhotoDraft();
  $('#dg').showModal();
}
function fileToDataURL(blob){return new Promise((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(r.result);r.onerror=()=>reject(new Error('Ошибка чтения файла'));r.readAsDataURL(blob)});}
async function compressImage(file){
  if(!file.type.startsWith('image/'))throw new Error('Файл «'+file.name+'» не является изображением.');
  let bitmap;
  try{bitmap=await createImageBitmap(file)}catch(_){throw new Error('Не удалось открыть изображение «'+file.name+'».')}
  const maxSide=1600,scale=Math.min(1,maxSide/Math.max(bitmap.width,bitmap.height));
  const canvas=document.createElement('canvas');canvas.width=Math.max(1,Math.round(bitmap.width*scale));canvas.height=Math.max(1,Math.round(bitmap.height*scale));
  const ctx=canvas.getContext('2d',{alpha:false});ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(bitmap,0,0,canvas.width,canvas.height);bitmap.close?.();
  const blob=await new Promise((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(new Error('Не удалось обработать «'+file.name+'».')),'image/webp',0.78));
  return fileToDataURL(blob);
}

$('#assetGrid').addEventListener('change',async e=>{
  const input=e.target.closest('[data-asset-file]');if(!input)return;
  const key=input.dataset.assetFile,file=input.files?.[0];input.value='';if(!file)return;
  $('#assetStatus').textContent='Обработка изображения…';
  try{const previous=siteAssets[key];siteAssets[key]=await compressImage(file);if(!saveSiteAssets()){if(previous===undefined)delete siteAssets[key];else siteAssets[key]=previous;return;}renderAssetGrid();$('#assetStatus').textContent='Изображение сохранено в браузере. Не забудьте скачать site-assets.js.';}
  catch(error){$('#assetStatus').textContent='Не удалось обработать изображение.';alert(error.message||'Ошибка загрузки изображения.');}
});
$('#assetGrid').addEventListener('click',e=>{const b=e.target.closest('[data-asset-reset]');if(!b)return;delete siteAssets[b.dataset.assetReset];saveSiteAssets();renderAssetGrid();$('#assetStatus').textContent='Вернулось исходное изображение. Скачайте site-assets.js, чтобы обновить сайт.';});
$('#exportAssets').onclick=()=>{const blob=new Blob(['window.RENT_SITE_ASSETS = '+JSON.stringify(siteAssets,null,2)+';\n'],{type:'text/javascript;charset=utf-8'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='site-assets.js';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
$('#importAssets').onchange=e=>{const file=e.target.files?.[0];e.target.value='';if(!file)return;const r=new FileReader();r.onload=()=>{try{const raw=String(r.result).trim().replace(/^window\.RENT_SITE_ASSETS\s*=\s*/, '').replace(/;\s*$/,'');const parsed=JSON.parse(raw);if(!parsed||Array.isArray(parsed)||typeof parsed!=='object')throw new Error();siteAssets=parsed;if(saveSiteAssets()){renderAssetGrid();$('#adLinkInput').value=siteAssets.ad_link||'https://t.me/Arenda_UZB_bot?start=ad';botList();$('#assetStatus').textContent='Файл изображений и настройки рекламного блока импортированы.';}}catch(_){alert('Не удалось прочитать файл site-assets.js или JSON.');}};r.readAsText(file);};
$('#ef').addEventListener('change',async e=>{
  if(e.target.id!=='photoFiles')return;
  const files=[...e.target.files||[]];e.target.value='';if(!files.length)return;
  const remaining=MAX_PHOTOS-photoDraft.length;
  if(remaining<=0){alert(`В объекте уже максимально допустимое количество фотографий: ${MAX_PHOTOS}.`);return;}
  if(files.length>remaining){alert(`Можно добавить ещё ${remaining} фото. Лишние файлы не будут обработаны.`);files.length=remaining;}
  uploading=true;const status=$('#uploadStatus');status.textContent='Обработка фотографий…';
  $('#saveListing').disabled=true;
  try{
    for(const file of files){
      const data=await compressImage(file);
      const candidate=[...photoDraft,data];
      const currentId=+$('#ef').dataset.id;
      const candidateRows=A.map(row=>row.id===currentId?{...row,photos:candidate}:row);
      if(!currentId)candidateRows.push({id:Math.max(0,...A.map(x=>x.id))+1,photos:candidate});
      if(JSON.stringify(candidateRows).length>MAX_LISTINGS_CHARS){alert('Фотография слишком велика для локального хранилища. Удалите часть фотографий или выберите файл меньшего размера.');break;}
      photoDraft.push(data);drawPhotoDraft();
    }
    status.textContent='Фотографии готовы. Нажмите «Сохранить», чтобы прикрепить их к объекту.';
  }catch(err){alert(err.message||'Не удалось загрузить фотографию.');status.textContent='Не все фотографии удалось обработать.';}
  finally{uploading=false;$('#saveListing').disabled=false;}
});
$('#ef').addEventListener('click',e=>{
  const remove=e.target.closest('[data-photo-remove]');
  if(remove){photoDraft.splice(+remove.dataset.photoRemove,1);drawPhotoDraft();$('#uploadStatus').textContent='Фото удалено из черновика. Нажмите «Сохранить», чтобы применить изменение.';}
  if(e.target.id==='cancelEdit')$('#dg').close();
});
$('#ef').onsubmit=e=>{
  e.preventDefault();if(uploading)return;
  const d=Object.fromEntries(new FormData(e.target)),id=+e.target.dataset.id;
  const ln=s=>String(s||'').split('\n').map(x=>x.trim()).filter(Boolean);
  d.tg=String(d.tg||'').trim();
  if(d.tg){const u=checkUrl(d.tg);if(!u)return;d.tg=u;}
  const old=A.find(x=>x.id===id)||{};
  const o={...old,...d,id:id||Math.max(0,...A.map(x=>x.id))+1,area:+d.area||0,rooms:+d.rooms||0,price:+d.price||0,features:ln(d.features),photos:[...photoDraft],unit:d.term==='Посуточно'?'сутки':d.term==='На месяц'?'мес':''};
  const i=A.findIndex(x=>x.id===o.id);const prev=A;
  i<0?A.push(o):A[i]=o;
  if(!save()){A=prev;return;}
  city=o.city;$('#fc').value=city;list();botList();$('#dg').close();
};
$('#tb').onclick=e=>{
  const b=e.target.closest('button');if(!b)return;
  if(b.dataset.e)edit(+b.dataset.e);
  if(b.dataset.d&&confirm('Удалить объект?')){const prev=A;A=A.filter(x=>x.id!==+b.dataset.d);if(!save())A=prev;list();}
};
$('#tb').onchange=e=>{const s=e.target.dataset.s;if(s){const o=A.find(x=>x.id===+s),prev=o.status;o.status=e.target.value;if(!save())o.status=prev;}};
$('#add').onclick=()=>edit();
$('#fc').innerHTML=opts(CITIES,city);$('#fc').onchange=e=>{city=e.target.value;list();botList()};
$('#ex').onclick=()=>{const blob=new Blob(['window.LISTINGS='+JSON.stringify(A,null,1)+';'],{type:'text/javascript;charset=utf-8'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='listings.js';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
$('#im').onchange=e=>{
  const file=e.target.files[0];e.target.value='';if(!file)return;
  const r=new FileReader();r.onload=()=>{try{const d=JSON.parse(String(r.result).replace(/^[^[]*/,'').replace(/;\s*$/,''));if(!Array.isArray(d))throw 0;const prev=A;A=normalize(d);if(!save())A=prev;list()}catch(_){alert('Не удалось прочитать файл. Используйте корректный listings.js или JSON.')}};r.readAsText(file);
};
$('#rs').onclick=()=>{if(confirm('Вернуть данные из data/listings.js?')){localStorage.removeItem(K);location.reload()}};
/* ===== Кнопка «Написать в Telegram» для объявлений из бота ===== */
function checkUrl(value){
  let parsed;try{parsed=new URL(value)}catch(_){alert('Введите корректную ссылку, например https://t.me/username');return null;}
  if(!['http:','https:'].includes(parsed.protocol)){alert('Разрешены только ссылки http:// и https://');return null;}
  return parsed.href;
}
const API_BASE=String(window.RENT_API_BASE||'').replace(/\/+$/,'');
let BOT=[],botLoaded=false,botLoading=false;
const tgOv=()=>siteAssets.tg_overrides&&typeof siteAssets.tg_overrides==='object'?siteAssets.tg_overrides:{};
const hasOv=id=>Object.prototype.hasOwnProperty.call(tgOv(),'bot:'+id);
function botList(){
  const tb=$('#botTb');
  if(!API_BASE||window.RENT_API_ENABLED!==true){tb.innerHTML='<tr><td colspan="5">API бота не настроено (js/config.js).</td></tr>';return;}
  if(!botLoaded){tb.innerHTML=`<tr><td colspan="5">${botLoading?'Загрузка объявлений из бота… (сервер Render может просыпаться до минуты)':'Список не загружен — нажмите «Обновить список».'}</td></tr>`;return;}
  const rows=BOT.filter(o=>o.city===city);
  tb.innerHTML=rows.map(o=>{const ov=hasOv(o.id),val=ov?tgOv()['bot:'+o.id]:o.tg,cur=ov&&!val?'<span class="tg-off">Кнопка удалена</span>':val?`<a class="tg-cur" href="${esc(val)}" target="_blank" rel="noopener">${esc(val)}</a>${ov?' <span class="tg-off">(изменено)</span>':''}`:'<span class="tg-off">Кнопки нет</span>';
    return `<tr>
    <td>${o.photos?.[0]?`<img src="${esc(o.photos[0])}" alt="" loading="lazy">`:''}</td>
    <td>${esc(o.title)}<br><small class="tg-cur">${esc(o.district)} · №${esc(o.id)}</small></td>
    <td>${cur}</td>
    <td><input type="url" data-bot-in="${esc(o.id)}" value="${esc(val||'')}" placeholder="https://t.me/username" inputmode="url"></td>
    <td class="acts"><button class="b" type="button" data-bot-save="${esc(o.id)}">Сохранить</button><br><button class="b r" type="button" data-bot-del="${esc(o.id)}">Удалить кнопку</button>${ov?`<br><button class="b g" type="button" data-bot-reset="${esc(o.id)}">Как в боте</button>`:''}</td>
  </tr>`}).join('')||'<tr><td colspan="5">В этом городе нет объявлений из бота.</td></tr>';
}
async function loadBot(){
  if(!API_BASE||window.RENT_API_ENABLED!==true||botLoading){botList();return;}
  botLoading=true;botList();$('#botStatus').textContent='';
  const ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),70000);
  try{const r=await fetch(API_BASE+'/api/listings',{cache:'no-store',signal:ctrl.signal});if(!r.ok)throw new Error('HTTP '+r.status);
    const p=await r.json();BOT=(Array.isArray(p)?p:Array.isArray(p.items)?p.items:[]);botLoaded=true;}
  catch(_){$('#botStatus').textContent='Не удалось загрузить объявления из бота. Попробуйте «Обновить список» позже.';}
  finally{clearTimeout(timer);botLoading=false;botList();}
}
function setOv(id,value,msg){
  const prev=siteAssets.tg_overrides;const next={...tgOv()};
  if(value===undefined)delete next['bot:'+id];else next['bot:'+id]=value;
  if(Object.keys(next).length)siteAssets.tg_overrides=next;else delete siteAssets.tg_overrides;
  if(!saveSiteAssets()){if(prev===undefined)delete siteAssets.tg_overrides;else siteAssets.tg_overrides=prev;return;}
  botList();$('#botStatus').textContent=msg+' Скачайте site-assets.js, чтобы обновить сайт для всех.';
}
$('#botTb').addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b)return;
  if(b.dataset.botSave){const id=b.dataset.botSave,v=String(document.querySelector(`[data-bot-in="${CSS.escape(id)}"]`)?.value||'').trim();
    if(!v){if(confirm('Поле пустое. Удалить кнопку «Написать в Telegram» в этом объявлении?'))setOv(id,'','Кнопка удалена.');return;}
    const u=checkUrl(v);if(u)setOv(id,u,'Ссылка сохранена.');}
  if(b.dataset.botDel&&confirm('Удалить кнопку «Написать в Telegram» в этом объявлении?'))setOv(b.dataset.botDel,'','Кнопка удалена.');
  if(b.dataset.botReset)setOv(b.dataset.botReset,undefined,'Возвращена ссылка из бота.');
});
$('#botReload').onclick=loadBot;
const start=()=>{$('#lg').hidden=true;$('#ap').hidden=false;list();loadBot()};
const pwHash=async pw=>{const hex=h=>new Uint8Array(h.match(/../g).map(x=>parseInt(x,16)));const key=await crypto.subtle.importKey('raw',new TextEncoder().encode(pw),'PBKDF2',false,['deriveBits']);
  const bits=await crypto.subtle.deriveBits({name:'PBKDF2',hash:'SHA-256',salt:hex(PW_SALT),iterations:PW_ITER},key,256);return[...new Uint8Array(bits)].map(b=>b.toString(16).padStart(2,'0')).join('')};
let pwFails=0;
$('#lf').onsubmit=async e=>{e.preventDefault();const btn=e.submitter;if(btn)btn.disabled=true;
  try{if(await pwHash($('#pw').value)===PW_HASH){pwFails=0;sessionStorage.setItem('ok',PW_HASH);start()}
    else{pwFails++;await new Promise(r=>setTimeout(r,Math.min(30000,1000*2**pwFails)));alert('Неверный пароль')}}
  finally{if(btn)btn.disabled=false}};
if(sessionStorage.getItem('ok')===PW_HASH)start();
