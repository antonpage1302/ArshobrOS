const C='arshobr-v30', MP='https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/';
const NEED=['./','https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js',MP+'vision_bundle.mjs',
 ...['internal','nosimd_internal'].flatMap(n=>['js','wasm'].map(x=>MP+'wasm/vision_wasm_'+n+'.'+x)),
 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task'];
addEventListener('install',e=>e.waitUntil(caches.open(C).then(c=>c.addAll(NEED)).then(()=>skipWaiting())));
addEventListener('activate',e=>e.waitUntil(clients.claim()));
addEventListener('fetch',e=>{
 const u=new URL(e.request.url), own=u.origin===location.origin&&u.pathname.startsWith('/ArshobrOS/');
 if(e.request.method!=='GET'||!(own||NEED.includes(u.href)))return;
 e.respondWith(caches.open(C).then(async c=>{
  const hit=await c.match(e.request,{ignoreSearch:own});
  if(hit&&!own)return hit; // библиотеки из кэша, свои файлы сначала из сети
  try{const r=await fetch(own?e.request.url:e.request,own?{cache:'no-cache'}:undefined);if(r.ok)c.put(e.request,r.clone());return r}catch(err){if(hit)return hit;throw err}
 }));
});
