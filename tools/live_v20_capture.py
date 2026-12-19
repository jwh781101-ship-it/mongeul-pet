#!/usr/bin/env python3
"""몽글펫 v20 라이브(GitHub Pages) 검증 + 삐약 걷기·아이들 반응·유리 부비부비·크기 캡처.

- https://jwh781101-ship-it.github.io/mongeul-pet/ 를 390×844 아이폰 화면으로 열어
  서비스워커 캐시 mongeul-v20 · sw/index/시트/썸네일/glass 해시 로컬 일치 · 콘솔 에러 0건 확인
- 라이브 12종 petH(78×sizeScale, 삐약 0.58) · 삐약 8방향 링 · 실제 걷기 연속(→ row0 mirror=false / ← mirror=true)
- 뒤뚱 보행 실측(삐약 vs 폴디) · 아이들 리액션(쪼기·삐약!·뿅!) · 유리 부비부비 발동 · 같은 자리 크기 비교(폴디·골디)
- 산출물: 03-ppiyak-room-scale.png · 04-ppiyak-live-behavior.png (라이브 캡처로 재구성) · 05-live-room-ppiyak-v20.png

사용: python3 tools/live_v20_capture.py [out_dir]
"""
import base64, hashlib, json, os, sys, time, urllib.request
from datetime import datetime
from io import BytesIO

SYSROOT = '/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = SYSROOT + ':' + os.environ.get('LD_LIBRARY_PATH', '')

from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import qa_v20 as Q  # noqa: E402

URL = 'https://jwh781101-ship-it.github.io/mongeul-pet/'
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '/workspace/downloads/mongeul-v20-20261219')
LOCAL = os.path.join(OUT, 'live_local')
os.makedirs(LOCAL, exist_ok=True)
Q.OUT = OUT
Q.LOCAL = LOCAL
for a in sys.argv[1:]:
    if a.startswith('--'):
        sys.argv.remove(a)
VW, VH = 390, 844
EXPECT_SCALE = {'cloud': 1.0, 'cheese': 1.0, 'bori': 1.12, 'mong': 1.03, 'mochi': 0.97, 'pong': 0.90,
                'lulu': 1.0, 'hodu': 0.912, 'byeol': 1.0, 'goldi': 1.35, 'foldi': 0.98, 'ppiyak': 0.58}
PET_H = 78
IDS = Q.IDS
fail, logs, notes = [], [], []


def http_get(path):
    req = urllib.request.Request(URL + path + '?v=' + str(int(time.time() * 1000)), headers={'Cache-Control': 'no-cache'})
    return urllib.request.urlopen(req, timeout=30).read()


def h12(b):
    return hashlib.sha256(b).hexdigest()[:12]


def check_assets():
    rep = {'hashes': {}}
    files = ['index.html', 'sw.js', 'spr.js', 'spr.json', 'spr_ppiyak.png', 'i5_ppiyak.png', 'glass_ppiyak.png']
    for f in files:
        try:
            live = http_get(f)
        except Exception as e:
            fail.append('라이브 %s 받기 실패: %s' % (f, e)); continue
        loc = open(os.path.join(ROOT, f), 'rb').read()
        same = h12(live) == h12(loc)
        rep['hashes'][f] = {'live': h12(live), 'local': h12(loc), 'same': same}
        if not same:
            fail.append('라이브 %s 해시가 로컬과 다름' % f)
    sw = http_get('sw.js').decode()
    if "const C = 'mongeul-v20';" not in sw:
        fail.append('라이브 sw.js 캐시가 mongeul-v20 아님')
    idx = http_get('index.html').decode()
    if 'sizeScale:0.58' not in idx or '(v20)' not in idx:
        fail.append('라이브 index.html 에 sizeScale 0.58/(v20) 없음')
    return rep


CAP_JS = """async ({dx,dy,deg,n,step}) => {
  MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010);
  MP.setAngle(deg);
  await new Promise(r=>setTimeout(r,150));
  MP.goTo(560+dx,1010+dy,150);
  const out=[];
  for(let i=0;i<n;i++){
    await new Promise(r=>setTimeout(r, step));
    const a=MP.animState(); const st=MP.state();
    out.push({url:document.querySelector('#petcv').toDataURL('image/png'), row:a.row, col:a.col, mirror:!!a.mirror, ring:st.ring});
  }
  MP.stopAll();
  return out;
}"""


def main():
    rep = check_assets()
    rep['generated'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    rep['url'] = URL
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': VW, 'height': VH}, device_scale_factor=2, is_mobile=True, has_touch=True,
                            user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
        ctx.add_init_script(Q.SEED_JS)
        pg = ctx.new_page()
        pg.on('console', lambda m: logs.append('[%s] %s' % (m.type, m.text)) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))
        pg.goto(URL, wait_until='load')
        pg.wait_for_timeout(2500)
        try:
            pg.evaluate("()=>navigator.serviceWorker && navigator.serviceWorker.ready.then(()=>true)")
        except Exception:
            pass
        for _ in range(20):
            keys = pg.evaluate("async()=>{ try{ return await caches.keys(); }catch(e){ return []; } }")
            if 'mongeul-v20' in (keys or []):
                break
            pg.wait_for_timeout(600)
        pg.reload(wait_until='load')
        pg.wait_for_timeout(1800)
        if pg.evaluate("!window.MP || !MP.P()"):
            pg.evaluate("()=>{const b=document.querySelector('#sheet .card .pill[data-id]'); if(b) b.click();}")
            pg.wait_for_timeout(1200)
        pg.evaluate("()=>{ MP.adoptAll(); MP.setState({cookies:600, hearts:20, cur:'ppiyak'}); }")
        pg.wait_for_timeout(300)
        pg.reload(wait_until='load')
        pg.wait_for_timeout(1500)
        sw = pg.evaluate("async()=>{ const ks=await caches.keys(); const c=await caches.open('mongeul-v20'); const r=await c.keys(); const h=await (await fetch('index.html',{cache:'no-store'})).text(); return {keys:ks, cached:r.length, idxPBH:(h.match(/const PET_BASE_H = (\\d+)/)||[])[1], idxScale:(h.match(/sizeScale:([0-9.]+),desc:'동글동글/)||[])[1], idxV20:h.includes('(v20)')}; }")
        rep['sw'] = sw
        if 'mongeul-v20' not in sw['keys']:
            fail.append('서비스워커 캐시 mongeul-v20 없음: %s' % sw['keys'])
        if sw.get('idxScale') != '0.58' or str(sw.get('idxPBH')) != '78':
            fail.append('라이브 index 값 이상: %s' % sw)
        print('SW:', sw)

        # 12종 petH
        petH = {}
        for pid in IDS:
            pg.evaluate("(id)=>{ MP.setState({cur:id}); }", pid)
            pg.wait_for_timeout(120)
            pg.reload(wait_until='load')
            pg.wait_for_timeout(800)
            st = pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); return MP.state(); }")
            pg.wait_for_timeout(200)
            st = pg.evaluate("()=>MP.state()")
            petH[pid] = {'petH': round(st['petH'], 2), 'sizeScale': st['sizeScale']}
            if abs(st['petH'] - PET_H * EXPECT_SCALE[pid]) > 0.05:
                fail.append('%s petH %.2f (기대 %.2f)' % (pid, st['petH'], PET_H * EXPECT_SCALE[pid]))
            if st['diag']:
                fail.append('%s diag %s' % (pid, st['diag']))
        rep['petH'] = petH
        print('12종 petH:', {k: v['petH'] for k, v in petH.items()})

        # 8방향 + 걷기
        pg.evaluate("()=>{ MP.setState({cur:'ppiyak'}); }")
        pg.wait_for_timeout(150)
        pg.reload(wait_until='load')
        pg.wait_for_timeout(1000)
        pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.stopCute(); }")
        pg.wait_for_timeout(300)
        Q.hide_overlays(pg)
        pg.screenshot(path=os.path.join(LOCAL, 'live_room_idle.png'))
        pr = pg.evaluate(Q.PROBE_JS)
        rep['probe_idle'] = pr['idle']
        for nm, (erow, emir) in Q.RING_EXPECT.items():
            d0 = pr['dirs'][nm]
            if d0['row'] != erow or bool(d0['mirror']) != emir:
                fail.append('삐약/%s 방향 row%d mirror%s (기대 row%d mirror%s)' % (nm, d0['row'], d0['mirror'], erow, emir))
            if d0['cute']:
                fail.append('삐약/%s: 걷는데 애교 컷' % nm)
        if pr['idle']['row'] != 3 or pr['idle']['col'] not in (0, 1):
            fail.append('삐약 대기 컷 이상: %s' % pr['idle'])
        if pr['sleep']['row'] != 3 or pr['sleep']['col'] != 2:
            fail.append('삐약 잠 컷 이상: %s' % pr['sleep'])
        if pr['diag']:
            fail.append('probe diag %s' % pr['diag'])
        print('probe:', pr['idle'], pr['sleep'])

        cap = {}
        for key, (dx, dy, deg) in (('right', (360, 0, 0.0)), ('left', (-360, 0, 3.14159265))):
            fr = pg.evaluate(CAP_JS, {'dx': dx, 'dy': dy, 'deg': deg, 'n': 14, 'step': 55})
            signs = []
            for i, f in enumerate(fr):
                raw = base64.b64decode(f['url'].split(',', 1)[1])
                open(os.path.join(LOCAL, 'live_walk_%s_%02d.png' % (key, i)), 'wb').write(raw)
                f['sign'] = round(Q.dir_sign_color(raw)[0], 3)
                signs.append(f['sign'])
            cap[key] = fr
            print('걷기 %s: cols=%s mirror=%s signs=%s' % (key, [f['col'] for f in fr], [f['mirror'] for f in fr], signs))
            for f in fr[2:12]:
                good = (f['row'] == 0 and bool(f['mirror']) == (key == 'left') and
                        ((key == 'right' and f['sign'] > 0.01) or (key == 'left' and f['sign'] < -0.01)))
                if not good:
                    fail.append('라이브 걷기 %s 프레임 이상: row%d col%d mirror%s sign %+.3f' % (key, f['row'], f['col'], f['mirror'], f['sign']))
        rep['walk_cols'] = {k: [f['col'] for f in v] for k, v in cap.items()}

        # 뒤뚱
        waddle = {}
        for pid in ('ppiyak', 'foldi'):
            pg.evaluate("(id)=>{ MP.setState({cur:id}); }", pid)
            pg.wait_for_timeout(120)
            pg.reload(wait_until='load')
            pg.wait_for_timeout(900)
            w = pg.evaluate(Q.WADDLE_JS)
            walking = [x for x in w if x['row'] == 0]
            tilts = [abs(x['tilt']) for x in walking]; tys = [x['ty'] for x in walking]
            waddle[pid] = {'n': len(walking), 'tilt_max': round(max(tilts) if tilts else 0, 2), 'tilt_mean': round(float(np.mean(tilts)) if tilts else 0, 2),
                           'bounce_pp': round((max(tys) - min(tys)) if tys else 0, 2)}
            print('뒤뚱 %s: %s' % (pid, waddle[pid]))
        rep['waddle'] = waddle
        if waddle['ppiyak']['tilt_max'] < 2.0:
            fail.append('삐약 뒤뚱 틸트가 너무 작음 %s' % waddle['ppiyak'])

        # 아이들 리액션
        pg.evaluate("()=>{ MP.setState({cur:'ppiyak'}); }")
        pg.wait_for_timeout(120)
        pg.reload(wait_until='load')
        pg.wait_for_timeout(1000)
        pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.stopCute(); }")
        pg.wait_for_timeout(300)
        Q.hide_overlays(pg)
        seen, shots = {}, {}
        for rnd in range(10):
            pg.evaluate("()=>{ MP.stopAll(); MP.stopCute(); MP.roamHold(999999); MP.teleport(560,1010); MP.chickReset(); }")
            act = None; t0 = 0
            for _ in range(90):
                pg.wait_for_timeout(30)
                c = pg.evaluate("()=>{ const c=MP.chick(); const a=MP.animState(); const b=document.querySelector('#bubble'); return {act:c.act,col:c.col,row:a.row,acol:a.col,bub:b.classList.contains('on')?b.textContent:'',rig:MP.rig()}; }")
                if c['act'] and act is None:
                    act = c['act']
                if c['act']:
                    t0 += 30
                    if act == 'peck' and 'peck_mid' not in shots and 120 <= t0 <= 280:
                        pg.screenshot(path=os.path.join(LOCAL, 'chick_peck.png')); shots['peck_mid'] = True
                    if act == 'chirp' and 'chirp' not in shots and c['col'] == 1 and c['bub']:
                        pg.wait_for_timeout(180); pg.screenshot(path=os.path.join(LOCAL, 'chick_chirp.png')); shots['chirp'] = c['bub']
                    if act == 'hop' and 'hop' not in shots and c['col'] == 1 and c['bub']:
                        pg.wait_for_timeout(120); pg.screenshot(path=os.path.join(LOCAL, 'chick_hop.png')); shots['hop'] = c['bub']
                    s = seen.setdefault(act, {'col1': False, 'bub': '', 'rig_during': False})
                    if c['col'] == 1: s['col1'] = True
                    if c['bub']: s['bub'] = c['bub']
                    if any(v > 0 for v in c['rig']['clips'].values()): s['rig_during'] = True
                elif act is not None:
                    break
            if len(seen) >= 3 and all(v['rig_during'] for v in seen.values()):
                break
        rep['chick_idle'] = seen
        print('삐약 아이들 리액션:', seen, shots)
        for ty in ('chirp', 'hop'):
            if ty in seen and not seen[ty]['col1']:
                fail.append('%s 리액션 col1 없음' % ty)
        if 'chirp' in seen and not seen['chirp']['bub']:
            fail.append('chirp 말풍선 없음')

        # 유리 부비부비
        pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.stopCute(); MP.glassClose(); MP.glassReset(); }")
        pg.wait_for_timeout(250)
        pg.evaluate("()=>{ MP.stroke(); }")
        pg.wait_for_timeout(80)
        if not pg.evaluate("()=>MP.glass()"):
            pg.evaluate("()=>{ MP.stroke(); }")
        pg.wait_for_timeout(700)
        ginfo = pg.evaluate("()=>{ const img=document.querySelector('#glassfx .gchar img'); return {on:MP.glass(), id:MP.glassInfo().id, src:img&&img.getAttribute('src'), complete:img&&img.complete, nw:img&&img.naturalWidth}; }")
        pg.screenshot(path=os.path.join(LOCAL, 'glass_live.png'))
        rep['glass'] = ginfo
        print('유리 부비부비:', ginfo)
        if not ginfo['on'] or not ginfo['complete'] or ginfo['nw'] != 1024 or ginfo['id'] != 'ppiyak':
            fail.append('유리 부비부비 이상: %s' % ginfo)
        pg.wait_for_timeout(1500)
        pg.evaluate("()=>{ MP.glassClose(); MP.glassReset(); }")
        pg.wait_for_timeout(400)

        # 크기 비교 스크린샷
        scale_shots = {}
        for pid in ('ppiyak', 'foldi', 'goldi'):
            pg.evaluate("(id)=>{ MP.setState({cur:id}); }", pid)
            pg.wait_for_timeout(120)
            pg.reload(wait_until='load')
            pg.wait_for_timeout(900)
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.stopCute(); }")
            pg.wait_for_timeout(500)
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.stopCute(); }")
            pg.wait_for_timeout(260)
            Q.hide_overlays(pg)
            path = os.path.join(LOCAL, 'scale_%s.png' % pid)
            pg.screenshot(path=path)
            r = pg.evaluate("()=>{ const w=document.querySelector('#petwrap').getBoundingClientRect(); const st=MP.state(); const rc=MP.rect(); return {wrap:{x:Math.round(w.x),y:Math.round(w.y),w:Math.round(w.width),h:Math.round(w.height)}, petH:st.petH, touch:{w:rc.r-rc.l,h:rc.b-rc.t}}; }")
            url2 = pg.evaluate("()=>document.querySelector('#petcv').toDataURL('image/png')")
            raw2 = base64.b64decode(url2.split(',', 1)[1])
            hpx, wpx = Q.get_visible_height_from_canvas(raw2)
            cim = Image.open(BytesIO(raw2))
            kcss = r['wrap']['w'] / float(cim.width)
            scale_shots[pid] = {'wrap': r['wrap'], 'petH': r['petH'], 'visible_h': round(hpx * kcss, 1), 'visible_w': round(wpx * kcss, 1), 'touch': {'w': round(r['touch']['w']), 'h': round(r['touch']['h'])}}
            print('크기 %s: %s' % (pid, scale_shots[pid]))
        rep['scale'] = scale_shots
        tw = scale_shots['ppiyak']['touch']
        if tw['w'] < 87.5 or tw['h'] < 87.5:
            fail.append('삐약 터치 판정 88×88 미만: %s' % tw)
        b.close()

    rep['consoleErrors'] = logs
    if logs:
        fail.append('콘솔 에러 %d건: %s' % (len(logs), logs[:3]))
    rep['fail'] = fail
    json.dump(rep, open(os.path.join(OUT, 'live_report.json'), 'w'), ensure_ascii=False, indent=1, default=str)

    # 라이브 캡처로 03·04 재구성 (LOCAL 은 live_local)
    Q.compose_03(rep, os.path.join(OUT, '03-ppiyak-room-scale.png'))
    Q.compose_04(rep, cap, os.path.join(OUT, '04-ppiyak-live-behavior.png'))
    # 05: 라이브 방 화면 + 유리 부비부비 나란히
    a = Image.open(os.path.join(LOCAL, 'live_room_idle.png')).convert('RGB')
    g = Image.open(os.path.join(LOCAL, 'glass_live.png')).convert('RGB')
    im = Image.new('RGB', (1600, 900), (26, 24, 28))
    d = ImageDraw.Draw(im)
    Q.text(d, (30, 20), '몽글펫 v20 라이브 — 삐약 idle 방 화면 + 유리 부비부비 (390×844)', 26, (255, 224, 120), True)
    im.paste(a.resize((390, 844), Image.LANCZOS), (30, 70))
    im.paste(g.resize((390, 844), Image.LANCZOS), (440, 70))
    if os.path.exists(os.path.join(LOCAL, 'chick_chirp.png')):
        im.paste(Image.open(os.path.join(LOCAL, 'chick_chirp.png')).convert('RGB').resize((390, 844), Image.LANCZOS), (850, 70))
    if os.path.exists(os.path.join(LOCAL, 'chick_hop.png')):
        im.paste(Image.open(os.path.join(LOCAL, 'chick_hop.png')).convert('RGB').resize((390, 844), Image.LANCZOS), (1200, 70))
    Q.text(d, (30, 60 + 850), '라이브 https://jwh781101-ship-it.github.io/mongeul-pet/ · sw %s · 콘솔 에러 %d · 해시 일치 %s' % ('mongeul-v20', len(logs), all(v['same'] for v in rep['hashes'].values())), 15, (180, 200, 175))
    im.save(os.path.join(OUT, '05-live-room-ppiyak-v20.png'))
    print('\nLIVE', 'FAIL %d' % len(fail) if fail else 'PASS')
    for f in fail:
        print(' -', f)
    sys.exit(1 if fail else 0)


if __name__ == '__main__':
    main()
