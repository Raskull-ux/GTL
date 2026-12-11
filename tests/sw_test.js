// Offline cache test for sw.js. Plain Node 18+, nothing to install:  node tests/sw_test.js
const fs=require('fs'), path=require('path'), vm=require('vm');
const src=fs.readFileSync(path.join(__dirname,'..','sw.js'),'utf8');
function setup(net, saved){
  const store=new Map(saved||[]), handlers={}, puts=[];
  const cache={ put:(r,res)=>{ puts.push(r.url); store.set(r.url,res); return Promise.resolve(); }, addAll:()=>Promise.resolve() };
  const ctx={ self:{ addEventListener:(t,f)=>handlers[t]=f, skipWaiting(){}, clients:{claim(){}} }, location:{origin:'https://x.test'}, URL, setTimeout, Promise,
    Response:{ error:()=>({error:true}) },
    caches:{ open:()=>Promise.resolve(cache), keys:()=>Promise.resolve([]), match:(r)=>Promise.resolve(store.get(typeof r==='string'?'https://x.test/'+r:r.url)) },
    fetch:()=>net() };
  vm.runInNewContext(src, ctx);
  return { go:(url,mode)=>new Promise(res=>handlers.fetch({ request:{url,method:'GET',mode:mode||'no-cors'}, respondWith:p=>Promise.resolve(p).then(res) })), puts };
}
const resp=(ok,tag)=>({ok,tag,clone(){return this;}});
(async()=>{
  const r={}, U='https://x.test/index.html', saved=[[U,resp(true,'saved')]];
  let t=setup(()=>Promise.resolve(resp(true,'fresh')),saved); r.online_gets_fresh=(await t.go(U)).tag==='fresh'; await new Promise(z=>setTimeout(z,5)); r.fresh_is_saved=t.puts.includes(U);
  t=setup(()=>Promise.reject(new Error('offline')),saved); r.offline_gets_saved=(await t.go(U)).tag==='saved';
  t=setup(()=>Promise.resolve(resp(false,'404')),saved); await t.go(U); await new Promise(z=>setTimeout(z,5)); r.error_page_not_saved=!t.puts.length;
  const t0=Date.now(); t=setup(()=>new Promise(()=>{}),saved); const h=await t.go(U); r.hung_network_falls_back=h.tag==='saved' && Date.now()-t0<6000;
  t=setup(()=>Promise.reject(new Error('offline')),[]); r.offline_nothing_saved_no_crash=!!(await t.go('https://x.test/icon-192.png')).error;
  const withApp=[[U,resp(true,'app')]];
  t=setup(()=>Promise.reject(new Error('offline')),withApp); r.offline_missing_file_not_app=!!(await t.go('https://x.test/icon-512.png')).error;
  t=setup(()=>Promise.reject(new Error('offline')),withApp); r.offline_page_visit_gets_app=(await t.go('https://x.test/?from=fb','navigate')).tag==='app';
  t=setup(()=>Promise.reject(new Error('offline')),withApp); r.offline_old_gogo_link_not_gtl=!!(await t.go('https://x.test/GTL/gogo/','navigate')).error;
  for(const k in r) console.log((r[k]?'ok   ':'FAIL ')+k);
  const bad=Object.keys(r).filter(k=>!r[k]); console.log(bad.length?'FAILED: '+bad:'ALL PASS'); process.exit(bad.length?1:0);
})();
