// Keep the full export for the admin editor. The public page only needs URLs.
// No external dependencies and no execution of the exported Javascript.
const fs = require('node:fs');
const crypto = require('node:crypto');
const path = require('node:path');

const root=path.resolve(__dirname,'../public');
const raw=fs.readFileSync(path.join(root,'data/site-assets.js'),'utf8');
const config=JSON.parse(raw.trim().replace(/^window\.RENT_SITE_ASSETS\s*=\s*/,'').replace(/;$/,''));
const folder=path.join(root,'assets','export');
fs.mkdirSync(folder,{recursive:true});
for(const [key,value] of Object.entries(config)){
  if(typeof value!=='string')continue;
  const image=/^data:image\/(webp|jpeg|png);base64,([A-Za-z0-9+/=]+)$/.exec(value);
  if(!image)continue;
  const bytes=Buffer.from(image[2],'base64');
  const digest=crypto.createHash('sha256').update(bytes).digest('hex').slice(0,20);
  const name=digest+'.'+image[1];
  fs.writeFileSync(path.join(folder,name),bytes);
  config[key]='assets/export/'+name;
}
const index=path.join(root,'index.html');
const html=fs.readFileSync(index,'utf8');
fs.writeFileSync(path.join(root,'data/site-assets.web.js'),'window.RENT_SITE_ASSETS = '+JSON.stringify(config)+';\n');
fs.writeFileSync(index,html.replace('src="data/site-assets.js"','src="data/site-assets.web.js"'));
