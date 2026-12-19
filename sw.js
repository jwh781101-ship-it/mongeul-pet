/* 몽글펫 service worker — network first so new versions land quickly */
const C = 'mongeul-v24';
const CORE = ['./', './index.html', './spr.js', './vendor/motion.min.js', './fonts/mongeul.woff2', './manifest.webmanifest', './icon-180.png', './icon-512.png', './icon-maskable-512.png',
  './i5_cloud.png', './i5_cheese.png', './i5_bori.png', './i5_mong.png', './i5_mochi.png', './i5_pong.png', './i5_lulu.png', './i5_hodu.png', './i5_byeol.png',
  './i5_goldi.png', './i5_foldi.png', './i5_ppiyak.png', './i5_maltese.png', './i5_shiba.png', './i5_corgi.png', './i5_rusblue.png', './i5_siamese.png', './i5_pigcat.png', './i5_boston.png', './i5_dachshund.png', './i5_husky.png', './i5_chihuahua.png', './i5_angora.png', './i5_munchkin.png', './i5_ragdoll.png', './i5_monkey.png', './i5_glider.png', './i5_chameleon.png', './i5_macaw.png', './i5_dolphin_blue.png', './i5_dolphin_pink.png',
  './glass_cloud.png', './glass_cheese.png', './glass_bori.png', './glass_mong.png', './glass_mochi.png', './glass_pong.png', './glass_lulu.png', './glass_hodu.png', './glass_byeol.png', './glass_goldi.png', './glass_foldi.png', './glass_ppiyak.png', './glass_maltese.png', './glass_shiba.png', './glass_corgi.png', './glass_rusblue.png', './glass_siamese.png', './glass_pigcat.png', './glass_boston.png', './glass_dachshund.png', './glass_husky.png', './glass_chihuahua.png', './glass_angora.png', './glass_munchkin.png', './glass_ragdoll.png', './glass_monkey.png', './glass_glider.png', './glass_chameleon.png', './glass_macaw.png', './glass_dolphin_blue.png', './glass_dolphin_pink.png',
  './room_v15/holly.svg', './room_v15/herring.svg', './room_v15/v15_tree.png', './room_v15/v15_santa.png', './room_v15/v15_snowman.png', './room_v15/v15_rack.png', './room_v15/v15_chair.png', './room_v15/v15_gifts.png'];
self.addEventListener('install', e => {
  e.waitUntil((async () => {
    const c = await caches.open(C);
    await Promise.all(CORE.map(u => c.add(new Request(u, {cache:'reload'})).catch(() => {})));
    self.skipWaiting();
  })());
});
self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    for (const k of await caches.keys()) if (k !== C) await caches.delete(k);
    await self.clients.claim();
  })());
});
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  if (req.mode === 'navigate') {
    e.respondWith((async () => {
      try {
        const r = await fetch(req, {cache:'no-cache'});
        if (r && r.ok) { const c = await caches.open(C); c.put('./index.html', r.clone()); }
        return r;
      } catch (err) {
        return (await caches.match(req)) || (await caches.match('./index.html')) || Response.error();
      }
    })());
    return;
  }
  e.respondWith((async () => {
    const cached = await caches.match(req);
    const net = fetch(req).then(r => {
      if (r && r.ok) { const cp = r.clone(); caches.open(C).then(c => c.put(req, cp)); }
      return r;
    }).catch(() => null);
    return cached || (await net) || Response.error();
  })());
});
