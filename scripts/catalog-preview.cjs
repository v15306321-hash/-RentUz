// The free web service can be asleep. Generate the first card view with the
// static site. Keep contact details and free-form descriptions in the live API.
const fs=require('node:fs');
const path=require('node:path');
const api='https://rentuz.onrender.com';
const root=path.resolve(__dirname,'../public');
const MAX_COVERS=60;
const MAX_BYTES=1600000;
const jobs=4;

async function getFeed(){
  if(process.env.GEO_OFFLINE==='1')return [];
  for(let attempt=0;attempt<2;attempt++){
    try{
      const response=await fetch(api+'/api/listings',{signal:AbortSignal.timeout(attempt?30000:85000),redirect:'error'});
      if(!response.ok)throw Error('API '+response.status);
      const rows=await response.json();
      if(!Array.isArray(rows)||rows.some(r=>!r||!Number.isSafeInteger(r.id)||!r.city))throw Error('Catalog format');
      return rows;
    }catch{
      if(attempt===0)await new Promise(resolve=>setTimeout(resolve,2000));
    }
  }
  // Do not replace a working production preview with an empty build on a transient outage.
  throw Error('Could not fetch the catalogue for the new site. Retry the build or use GEO_OFFLINE=1 for an offline build.');
}

function previewRow(r){
  const {id,city,district,cat,kind,term,deal,area,rooms,floor_num,price,unit,status}=r;
  const photos=(r.photos||[]).filter(src=>typeof src==='string'&&src.startsWith(api+'/api/photo/')&&/^\d+$/.test(src.slice((api+'/api/photo/').length)));
  return {id,city,district,cat,kind,term,deal,area,rooms,floor_num,price,unit,status,photos};
}

async function saveCover(row,deadline){
  const url=row.photos[0];
  if(!url||deadline.aborted)return;
  try{
    const resp=await fetch(url,{signal:AbortSignal.any([deadline,AbortSignal.timeout(8000)]),redirect:'error'});
    if(!resp.ok||Number(resp.headers.get('content-length'))>MAX_BYTES){await resp.body?.cancel();return}
    const data=Buffer.from(await resp.arrayBuffer());
    if(data.length>MAX_BYTES)return;
    const ext=data[0]===0xff&&data[1]===0xd8?'jpg':data.readUInt32BE(0)===0x89504e47?'png':null;
    if(!ext)return;
    const name=url.split('/').pop()+'.'+ext;
    fs.writeFileSync(path.join(root,'assets/catalog',name),data);
    row.cover='/assets/catalog/'+name;
  }catch{
    // A missing photo must not prevent the other cards from being published.
  }
}

async function buildPreview(){
  const feed=await getFeed();
  const items=feed.map(previewRow);
  const t=Date.now();
  fs.mkdirSync(path.join(root,'assets/catalog'),{recursive:true});
  const deadline=AbortSignal.timeout(40000);
  const queue=items.filter(o=>o.photos.length).slice(0,MAX_COVERS);
  await Promise.all(Array.from({length:jobs},async()=>{
    while(queue.length&&!deadline.aborted)await saveCover(queue.shift(),deadline);
  }));
  // Reuse an existing small script, so no additional request blocks the page.
  const json=JSON.stringify({t,items}).replaceAll('<','\\u003c');
  fs.appendFileSync(path.join(root,'data/site-assets.web.js'),'\nwindow.RENT_PREVIEW = '+json+';\n');
  console.log('Catalogue preview:',items.length,'cards,',items.filter(o=>o.cover).length,'static covers');
  return items.filter(x=>x.kind==='apartment'&&x.status==='free'&&x.deal==='rent'&&x.unit==='мес'
    &&Number.isSafeInteger(x.price)&&x.price>0).map(({city,price})=>({city,price}));
}
module.exports={buildPreview,previewRow};
