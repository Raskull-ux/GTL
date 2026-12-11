// GTL offline copy. Network first so updates always win; the saved copy is only the fallback.
// Bump the version whenever index.html or legacy.html changes.
const C='gtl-v1';
const FILES=['./','index.html','legacy.html'];
self.addEventListener('install',e=>{ self.skipWaiting(); e.waitUntil(caches.open(C).then(c=>c.addAll(FILES)).catch(()=>{})); });
self.addEventListener('activate',e=>{ e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==C).map(k=>caches.delete(k)))).then(()=>self.clients.claim())); });
self.addEventListener('fetch',e=>{
  const r=e.request; if(r.method!=='GET'||new URL(r.url).origin!==location.origin) return;
  e.respondWith((async()=>{
    // only keep good answers, so a 404 or an error page never replaces the saved app
    const net=fetch(r).then(res=>{ if(res.ok){ const copy=res.clone(); caches.open(C).then(c=>c.put(r,copy)); } return res; });
    const saved=await caches.match(r,{ignoreSearch:r.mode==='navigate'});
    // offline with nothing saved: only a visit to a GTL page gets the app. A missing file just fails, and so does
    // the old /gogo/ link (it only forwards to the real GoGo), so it never opens GTL by mistake.
    if(!saved) return net.catch(()=>r.mode==='navigate' && !/\/gogo\//.test(new URL(r.url).pathname) ? caches.match('index.html').then(m=>m||Response.error()) : Response.error());
    // weak signal: if the network hangs, open the saved copy after 4 seconds
    return Promise.race([net.catch(()=>saved), new Promise(ok=>setTimeout(()=>ok(saved),4000))]);
  })());
});
