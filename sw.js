const C='bnotice-v4',A=['./','index.html','manifest.webmanifest','icon-192.png','icon-512.png'],ST='bn-state';
self.addEventListener('install',e=>{e.waitUntil(caches.open(C).then(c=>c.addAll(A)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!==C&&x!==ST).map(x=>caches.delete(x)))).then(()=>self.clients.claim()))});
// App shell: network first so updates arrive. Notice data is always fetched live.
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!=='GET'||new URL(r.url).origin!==location.origin||r.url.includes('/public/'))return;
e.respondWith(fetch(r).then(res=>{const cp=res.clone();caches.open(C).then(c=>c.put(r,cp));return res}).catch(()=>caches.match(r).then(m=>m||caches.match('index.html'))))});

/* ---- background check (Periodic Background Sync, Chrome/Android installed app) ---- */
const MON='January|February|March|April|May|June|July|August|September|October|November|December';
const RM={i:1,ii:2,iii:3,iv:4,v:5,vi:6,vii:7,viii:8};
function yearsOf(t){const ys=new Set(),add=s=>{for(const m of s.matchAll(/\b([1-8]|viii|vii|vi|iv|iii|ii|v|i)(?:st|nd|rd|th)?\b/gi)){const n=RM[m[1].toLowerCase()]||parseInt(m[1]);if(n>=1&&n<=8)ys.add(Math.ceil(n/2))}};
 const W={first:1,second:2,third:3,fourth:4,'1st':1,'2nd':2,'3rd':3,'4th':4};
 for(const m of t.matchAll(/\b(1st|2nd|3rd|4th|first|second|third|fourth)[\s-]*year\b/gi))ys.add(W[m[1].toLowerCase()]);
 for(const m of t.matchAll(/((?:\b(?:[1-8](?:st|nd|rd|th)?|[ivx]{1,4})\b[\s,&\/-]*(?:and\b)?[\s,&\/-]*){1,5})\s*sem(?:ester)?s?\b/gi))add(m[1]);
 for(const m of t.matchAll(/\bsem(?:ester)?s?[\s.:\-]*((?:\b(?:[1-8]|[ivx]{1,4})\b[\s,&\/-]*(?:and\b)?[\s,&\/-]*){1,4})/gi))add(m[1]);
 return ys}
function segs(h){const t=h.replace(/<(script|style|noscript)\b[\s\S]*?<\/\1>/gi,' ').replace(/<[^>]+>/g,' ').replace(/&nbsp;/g,' ').replace(/&amp;/g,'&').replace(/\s+/g,' ');
 const ix=[...t.matchAll(new RegExp('(?:^|\\s)(\\d{1,2})\\s+(?:'+MON+')\\b','gi'))].map(m=>m.index);
 return ix.map((s,i)=>t.slice(s,ix[i+1]||s+600).trim().slice(0,600)).filter(x=>x.length>20)}
async function getS(){const r=await (await caches.open(ST)).match('s');return r?r.json():{}}
async function putS(s){await (await caches.open(ST)).put('s',new Response(JSON.stringify(s)))}
async function scan(silent){
 const r=await fetch('public/data.json?_='+Date.now(),{cache:'no-store'});if(!r.ok)return;
 const j=await r.json();if(!j.html)return;
 const sg=segs(j.html),ids=sg.map(s=>s.slice(0,90)),st=await getS(),cfg=st.cfg||{};
 if(st.ids&&!silent&&cfg.on){
  const old=new Set(st.ids);
  const fresh=sg.filter((s,i)=>!old.has(ids[i])).filter(s=>{const y=yearsOf(s);return!cfg.only||!cfg.year||!y.size||y.has(cfg.year)}).slice(0,4);
  for(const s of fresh)await self.registration.showNotification('New college notice',{body:s.replace(/^\d{1,2}\s+\w+\s*/,'').slice(0,140),tag:'n-'+s.slice(0,40),icon:'icon-192.png',badge:'icon-192.png'});
 }
 st.ids=ids;await putS(st);
}
self.addEventListener('periodicsync',e=>{if(e.tag==='notices')e.waitUntil(scan(false).catch(()=>{}))});
self.addEventListener('message',e=>{const d=e.data||{};
 if(d.type==='cfg')e.waitUntil(getS().then(s=>{s.cfg=d.cfg;return putS(s)}));
 if(d.type==='sync')e.waitUntil(scan(true).catch(()=>{}));});
self.addEventListener('notificationclick',e=>{e.notification.close();
 e.waitUntil(clients.matchAll({type:'window',includeUncontrolled:true}).then(l=>l.length?l[0].focus():clients.openWindow('./')))});
