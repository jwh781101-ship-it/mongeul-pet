#!/usr/bin/env python3
"""몽글펫 v21 라이브(GitHub Pages) 검증 + 신규 6종 캡처.

- https://jwh781101-ship-it.github.io/mongeul-pet/ 를 390×844 아이폰 화면으로 열어
  서비스워커 캐시 mongeul-v21 · sw/index/spr/신규 18개(i5·glass·spr) 해시 로컬 일치 · 콘솔 에러 0건 확인
- 친구들 탭 18종 썸네일 표시(신규 6종 카드·가격) · 18종 petH · 신규 6종 8방향 링 · 걷기 →/← 연속 프레임
- 방 안 크기(신규 6종 + 폴디·삐약·골디) · 신규 6종 유리 부비부비 로드·발동
- 산출물: 01-new6-roster-compare.png · 02-new6-friends-tab.png · 03-new6-room-scale.png
          · 04-new6-glass-nuzzle.png · 05-new6-walk-check.png

사용: python3 tools/live_v21_capture.py [out_dir]
"""
import base64, hashlib, io, json, os, sys, time, urllib.request
from datetime import datetime

SYSROOT = '/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = SYSROOT + ':' + os.environ.get('LD_LIBRARY_PATH', '')

from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import qa_v21 as Q  # noqa: E402

URL = 'https://jwh781101-ship-it.github.io/mongeul-pet/'
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '/workspace/downloads/mongeul-v21-20261219')
LOCAL = os.path.join(OUT, 'live_local')
os.makedirs(LOCAL, exist_ok=True)
Q.OUT = OUT
Q.LOCAL = LOCAL
for a in sys.argv[1:]:
    if a.startswith('--'):
        sys.argv.remove(a)
VW, VH = 390, 844
PET_H = 78
EXPECT_SCALE = Q.EXPECT_SCALE
NEW = Q.NEW
IDS = Q.IDS
fail, logs, notes = [], [], []


def http_get(path):
    req = urllib.request.Request(URL + path + '?v=' + str(int(time.time() * 1000)), headers={'Cache-Control': 'no-cache'})
    return urllib.request.urlopen(req, timeout=30).read()


def h12(b):
    return hashlib.sha256(b).hexdigest()[:12]


def check_assets():
    rep = {'hashes': {}}
    files = ['index.html', 'sw.js', 'spr.js', 'spr.json', 'i5_maltese.png', 'i5_shiba.png', 'i5_corgi.png',
             'i5_rusblue.png', 'i5_siamese.png', 'i5_pigcat.png']
    for pid in NEW:
        files += ['spr_%s.png' % pid, 'glass_%s.png' % pid]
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
    if "const C = 'mongeul-v21';" not in sw:
        fail.append('라이브 sw.js 캐시가 mongeul-v21 아님')
    idx = http_get('index.html').decode()
    if 'sizeScale:0.95' not in idx or '(v21)' not in idx or "maltese:{name:'말티'" not in idx:
        fail.append('라이브 index.html 에 신규 6종/(v21) 없음')
    return rep


def compose_02(rep, out_path):
    """라이브 친구들 탭: 상단(친구들 · 모은 친구 18/18) + 하단(신규 6종 카드)."""
    top = Image.open(os.path.join(LOCAL, 'live_friends_top.png')).convert('RGB')
    bot = Image.open(os.path.join(LOCAL, 'live_friends_bottom.png')).convert('RGB')
    W, H = 840, 1740
    im = Image.new('RGB', (W, H), (26, 24, 28))
    d = ImageDraw.Draw(im)
    Q.text(d, (26, 16), '몽글펫 v21 라이브 — 친구들 탭 (390×844 · 총 18종 · 신규 6종 카드)', 24, (255, 224, 120), True)
    Q.text(d, (26, 52), '왼쪽: 상단(모은 친구 18/18) · 가운데: 아래로 스크롤한 신규 6종 카드(말티·시바·코기·루시·샤미·돼냥이) · 오른쪽: 썸네일 로드 상태', 15, (185, 180, 172))
    im.paste(top.resize((390, 844), Image.LANCZOS), (30, 90))
    im.paste(bot.resize((390, 844), Image.LANCZOS), (430, 90))
    fr = rep.get('friends', {})
    y = 90
    for pid in NEW:
        Q.text(d, (30, y), '', 12)
        y += 0
    # right inset info
    info = ['친구들 탭 썸네일: %d장 로드 · 깨짐 %d' % (fr.get('n', 0), len(fr.get('broken', []))),
            '신규 6종 카드 미리보기:']
    yy = 90 + 850 + 10
    for i, ln in enumerate(info):
        Q.text(d, (30, yy), ln, 16, (200, 225, 195)); yy += 24
    x = 30
    for pid in NEW:
        th = Image.open(os.path.join(ROOT, 'i5_%s.png' % pid)).convert('RGBA')
        tile = Image.new('RGB', (120, 130), (255, 250, 242))
        sc = min(112 / th.width, 122 / th.height)
        r = th.resize((int(th.width * sc), int(th.height * sc)), Image.LANCZOS)
        tile.paste(r, ((120 - r.width) // 2, (130 - r.height) // 2), r)
        im.paste(tile, (x, yy))
        Q.text(d, (x, yy + 134), Q.EXPECT_NAME[pid], 15, (255, 224, 120), True)
        Q.text(d, (x, yy + 156), '%s · 🍪%d' % (pid, Q.EXPECT_PRICE[pid]), 12, (180, 200, 230))
        x += 130
    Q.text(d, (30, 90 + 844 + 20), '라이브 %s · sw mongeul-v21 · 콘솔 에러 %d · 해시 일치 %s' % (URL, len(logs), all(v['same'] for v in rep.get('hashes', {}).values())), 14, (175, 200, 175))
    im.save(out_path)
    print('saved', out_path, im.size)


def compose_04(rep, out_path):
    """신규 6종 유리 부비부비 라이브 발동 화면 6컷 모음."""
    W, H = 1290, 1500
    im = Image.new('RGB', (W, H), (26, 24, 28))
    d = ImageDraw.Draw(im)
    Q.text(d, (26, 18), '몽글펫 v21 라이브 — 신규 6종 유리 부비부비 (glass_<id>.png 로드·발동 · 390×844)', 25, (255, 224, 120), True)
    Q.text(d, (26, 54), '문지르면 화면 아래에서 커다란 얼굴 클로즈업이 올라와 양 앞발 핑크 젤리를 유리에 대고 부비부비 · 톡 누르면 닫힘 · 6종 모두 naturalWidth 1024 확인', 15, (185, 180, 172))
    for i, pid in enumerate(NEW):
        r, c = i // 3, i % 3
        x = 26 + c * 418
        y = 92 + r * 700
        shot = Image.open(os.path.join(LOCAL, 'glass_%s.png' % pid)).convert('RGB')
        # 아래쪽 얼굴 클로즈업 중심으로 잘라 390×620
        crop = shot.crop((0, 520, 780, 1688)).resize((390, 584), Image.LANCZOS)
        im.paste(crop, (x, y))
        gi = rep.get('glass', {}).get(pid, {})
        Q.text(d, (x, y + 592), '%s (%s)' % (Q.EXPECT_NAME[pid], pid), 18, (255, 224, 120), True)
        Q.text(d, (x, y + 616), 'src %s · naturalWidth %s · on %s' % (gi.get('src'), gi.get('nw'), gi.get('on')), 13, (200, 225, 195))
        Q.text(d, (x, y + 636), 'sizeScale %.2f · 🍪 %d' % (EXPECT_SCALE[pid], Q.EXPECT_PRICE[pid]), 13, (190, 200, 220))
    im.save(out_path)
    print('saved', out_path, im.size)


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
            if 'mongeul-v21' in (keys or []):
                break
            pg.wait_for_timeout(600)
        pg.reload(wait_until='load')
        pg.wait_for_timeout(1800)
        if pg.evaluate("!window.MP || !MP.P()"):
            pg.evaluate("()=>{const b=document.querySelector('#sheet .card .pill[data-id]'); if(b) b.click();}")
            pg.wait_for_timeout(1200)
        sw = pg.evaluate("async()=>{ const ks=await caches.keys(); const c=await caches.open('mongeul-v21'); const r=await c.keys(); const h=await (await fetch('index.html',{cache:'no-store'})).text(); return {keys:ks, cached:r.length, pbh:(h.match(/const PET_BASE_H = (\\\\d+)/)||[])[1], v21:h.includes('(v21)'), pets18:['maltese','shiba','corgi','rusblue','siamese','pigcat'].every(id=>h.includes(id+\":{name:'\"))}; }")
        rep['sw'] = sw
        if 'mongeul-v21' not in sw['keys']:
            fail.append('서비스워커 캐시 mongeul-v21 없음: %s' % sw['keys'])
        if str(sw.get('pbh')) != '78' or not sw.get('v21') or not sw.get('pets18'):
            fail.append('라이브 index 값 이상: %s' % sw)
        print('SW:', sw)

        # ---- 친구들 탭 (신규 6종 미보유 상태 = 가격 표시)
        pg.evaluate("()=>{ MP.openAdopt(); }")
        pg.wait_for_timeout(1100)
        finfo = pg.evaluate("""()=>{ const imgs=[...document.querySelectorAll('#sheet .card img[data-pid]')];
            const cards=[...document.querySelectorAll('#sheet .card')].map(cd=>({t:cd.querySelector('.t')?.textContent.trim(), d:cd.querySelector('.d')?.textContent.trim(), pill:cd.querySelector('.pill')?.textContent.trim()}));
            return {n:imgs.length, ids:imgs.map(i=>i.dataset.pid), broken:imgs.filter(i=>!i.complete||!i.naturalWidth).map(i=>i.dataset.pid),
                    newCards:cards.slice(12)}; }""")
        rep['friends'] = finfo
        if finfo['n'] != 18 or finfo['broken']:
            fail.append('라이브 친구들 탭 썸네일 이상: %s' % finfo)
        Q.hide_overlays(pg)
        pg.evaluate("()=>{ const s=document.querySelector('#sheet'); s.scrollTop=0; }")
        pg.wait_for_timeout(400)
        pg.screenshot(path=os.path.join(LOCAL, 'live_friends_top.png'))
        pg.evaluate("()=>{ const s=document.querySelector('#sheet'); s.scrollTop=s.scrollHeight; }")
        pg.wait_for_timeout(500)
        pg.evaluate("()=>{ const t=document.querySelector('#toast'); if(t) t.classList.remove('on'); }")
        pg.screenshot(path=os.path.join(LOCAL, 'live_friends_bottom.png'))
        print('친구들 탭:', finfo['n'], '장 · broken', finfo['broken'], '· 신규 카드:', [(c['t'], c['pill']) for c in finfo['newCards']])
        pg.evaluate("()=>{ document.querySelector('#sx').click(); }")
        pg.wait_for_timeout(350)

        pg.evaluate("()=>{ MP.adoptAll(); MP.setState({cookies:2000, hearts:20, cur:'maltese'}); }")
        pg.wait_for_timeout(300)
        pg.reload(wait_until='load')
        pg.wait_for_timeout(1400)

        # ---- 18종 petH
        petH = {}
        for pid in IDS:
            pg.evaluate("(id)=>{ MP.setState({cur:id}); }", pid)
            pg.wait_for_timeout(120)
            pg.reload(wait_until='load')
            pg.wait_for_timeout(750)
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); }")
            pg.wait_for_timeout(200)
            st = pg.evaluate("()=>MP.state()")
            petH[pid] = {'petH': round(st['petH'], 2), 'sizeScale': st['sizeScale']}
            if abs(st['petH'] - PET_H * EXPECT_SCALE[pid]) > 0.05:
                fail.append('%s petH %.2f (기대 %.2f)' % (pid, st['petH'], PET_H * EXPECT_SCALE[pid]))
            if st['diag']:
                fail.append('%s diag %s' % (pid, st['diag']))
        rep['petH'] = petH
        print('18종 petH:', {k: v['petH'] for k, v in petH.items()})

        # ---- 신규 6종
        rep['walk'] = {}
        rep['glass'] = {}
        rep['scale'] = {}
        rep['probe'] = {}
        for pid in NEW:
            pg.evaluate("(id)=>{ MP.setState({cur:id}); }", pid)
            pg.wait_for_timeout(120)
            pg.reload(wait_until='load')
            pg.wait_for_timeout(1000)
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(100000); MP.teleport(560,1010); MP.stopCute(); }")
            pg.wait_for_timeout(300)
            Q.hide_overlays(pg)
            pr = pg.evaluate(Q.PROBE_JS)
            rep['probe'][pid] = {'idle': pr['idle'], 'cute': pr['cute'], 'sleep': pr['sleep']}
            for nm, (erow, emir) in Q.RING_EXPECT.items():
                d0 = pr['dirs'][nm]
                if d0['row'] != erow or bool(d0['mirror']) != emir:
                    fail.append('라이브 %s/%s 방향 row%d mirror%s (기대 row%d mirror%s)' % (pid, nm, d0['row'], d0['mirror'], erow, emir))
                if d0['cute']:
                    fail.append('라이브 %s/%s: 걷는데 애교 컷' % (pid, nm))
            if pr['idle']['row'] != 3 or pr['idle']['col'] != 0:
                fail.append('라이브 %s 대기 컷 이상: %s' % (pid, pr['idle']))
            if not (pr['cute']['row'] == 3 and pr['cute']['col'] in (1, 2, 3)):
                fail.append('라이브 %s 애교 컷 이상: %s' % (pid, pr['cute']))
            if pr['sleep']['row'] != 3 or pr['sleep']['col'] != 2:
                fail.append('라이브 %s 잠 컷 이상: %s' % (pid, pr['sleep']))
            if pr['diag']:
                fail.append('라이브 %s probe diag %s' % (pid, pr['diag']))

            walk = {}
            for key, (dx, dy, deg) in (('right', (360, 0, 0.0)), ('left', (-360, 0, 3.14159265))):
                fr = pg.evaluate(Q.CAPTURE_WALK_JS, {'dx': dx, 'dy': dy, 'deg': deg, 'n': 14, 'step': 55})
                for i, f in enumerate(fr):
                    raw = base64.b64decode(f['url'].split(',', 1)[1])
                    open(os.path.join(LOCAL, 'live_walk_%s_%s_%02d.png' % (pid, key, i)), 'wb').write(raw)
                    f['sign'] = round(Q.dir_sign(raw), 3)
                walk[key] = fr
                mirrors = set(bool(f['mirror']) for f in fr[2:12])
                rows = set(f['row'] for f in fr[2:12])
                signs = [f['sign'] for f in fr[2:12]]
                if rows != {0}:
                    fail.append('라이브 %s 걷기 %s row0 아님: %s' % (pid, key, sorted(rows)))
                if mirrors != {(key == 'left')}:
                    fail.append('라이브 %s 걷기 %s mirror 이상: %s' % (pid, key, sorted(mirrors)))
                if len(set(f['col'] for f in fr[2:12])) < 2:
                    fail.append('라이브 %s 걷기 %s 프레임 변화 없음' % (pid, key))
                if key == 'right' and min(signs) <= 0.01:
                    fail.append('라이브 %s 걷기 → 오른쪽 아님 %s' % (pid, signs))
                if key == 'left' and max(signs) >= -0.01:
                    fail.append('라이브 %s 걷기 ← 왼쪽 아님 %s' % (pid, signs))
                if key == 'right' and any(s <= 0 for s in signs):
                    fail.append('라이브 %s 걷기 → 좌우 번갈기 %s' % (pid, signs))
                if key == 'left' and any(s >= 0 for s in signs):
                    fail.append('라이브 %s 걷기 ← 좌우 번갈기 %s' % (pid, signs))
            rep['walk'][pid] = {'right': [{'row': f['row'], 'col': f['col'], 'mirror': f['mirror'], 'sign': f['sign']} for f in walk['right']],
                                'left': [{'row': f['row'], 'col': f['col'], 'mirror': f['mirror'], 'sign': f['sign']} for f in walk['left']]}
            rep['_walk_raw_' + pid] = walk
            print('걷기 %s: → sign %+.2f~%+.2f · ← sign %+.2f~%+.2f' % (pid, min(f['sign'] for f in walk['right'][2:12]), max(f['sign'] for f in walk['right'][2:12]), min(f['sign'] for f in walk['left'][2:12]), max(f['sign'] for f in walk['left'][2:12])))

            # 유리 부비부비
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.stopCute(); MP.glassClose(); MP.glassReset(); }")
            pg.wait_for_timeout(300)
            pg.evaluate("()=>{ MP.stroke(); }")
            pg.wait_for_timeout(80)
            if not pg.evaluate("()=>MP.glass()"):
                pg.evaluate("()=>{ MP.stroke(); }")
            pg.wait_for_timeout(760)
            ginfo = pg.evaluate("""()=>{ const img=document.querySelector('#glassfx .gchar img');
                return {on:MP.glass(), id:MP.glassInfo().id, src:img&&img.getAttribute('src'), complete:img&&img.complete, nw:img&&img.naturalWidth, nh:img&&img.naturalHeight}; }""")
            pg.screenshot(path=os.path.join(LOCAL, 'live_glass_%s.png' % pid))
            rep['glass'][pid] = ginfo
            print('유리 부비부비 %s: %s' % (pid, ginfo))
            if not ginfo['on'] or ginfo['id'] != pid or ginfo['src'] != 'glass_%s.png' % pid or not ginfo['complete'] or ginfo['nw'] != 1024:
                fail.append('라이브 %s 유리 부비부비 이상: %s' % (pid, ginfo))
            pg.wait_for_timeout(1500)
            pg.evaluate("()=>{ MP.glassClose(); MP.glassReset(); }")
            pg.wait_for_timeout(400)

        # ---- 방 안 크기
        for pid in NEW + ['foldi', 'ppiyak', 'goldi']:
            pg.evaluate("(id)=>{ MP.setState({cur:id}); }", pid)
            pg.wait_for_timeout(120)
            pg.reload(wait_until='load')
            pg.wait_for_timeout(900)
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.stopCute(); }")
            pg.wait_for_timeout(500)
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.stopCute(); }")
            pg.wait_for_timeout(260)
            Q.hide_overlays(pg)
            pg.screenshot(path=os.path.join(LOCAL, 'scale_%s.png' % pid))
            r = pg.evaluate("()=>{ const w=document.querySelector('#petwrap').getBoundingClientRect(); const st=MP.state(); const rc=MP.rect(); return {wrap:{x:Math.round(w.x),y:Math.round(w.y),w:Math.round(w.width),h:Math.round(w.height)}, petH:st.petH, sizeScale:st.sizeScale, touch:{w:Math.round(rc.r-rc.l),h:Math.round(rc.b-rc.t)}}; }")
            url2 = pg.evaluate("()=>document.querySelector('#petcv').toDataURL('image/png')")
            raw2 = base64.b64decode(url2.split(',', 1)[1])
            cim = Image.open(io.BytesIO(raw2))
            hpx, wpx = Q.get_visible_size_from_canvas(raw2)
            kcss = r['wrap']['w'] / float(cim.width)
            rep['scale'][pid] = {'wrap': r['wrap'], 'petH': round(r['petH'], 2), 'sizeScale': r['sizeScale'],
                                 'visible_h': round(hpx * kcss, 1), 'visible_w': round(wpx * kcss, 1), 'touch': r['touch']}
            if r['touch']['w'] < 88 or r['touch']['h'] < 88:
                fail.append('%s 터치 판정 88×88 미만: %s' % (pid, r['touch']))
            print('크기 %s: %s' % (pid, rep['scale'][pid]))
        b.close()

    rep['consoleErrors'] = logs
    if logs:
        fail.append('콘솔 에러 %d건: %s' % (len(logs), logs[:3]))
    rep['fail'] = fail
    walk = {pid: rep.pop('_walk_raw_' + pid) for pid in NEW}
    json.dump(rep, open(os.path.join(OUT, 'live_report.json'), 'w'), ensure_ascii=False, indent=1, default=str)
    json.dump(rep, open(os.path.join(OUT, 'metrics.json'), 'w'), ensure_ascii=False, indent=1, default=str)

    # ---- 산출물 (라이브 캡처)
    meta = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))
    Q.compose_01(meta, os.path.join(OUT, '01-new6-roster-compare.png'))
    compose_02(rep, os.path.join(OUT, '02-new6-friends-tab.png'))
    Q.compose_03(rep, os.path.join(OUT, '03-new6-room-scale.png'), local_dir=LOCAL)
    compose_04(rep, os.path.join(OUT, '04-new6-glass-nuzzle.png'))
    Q.compose_05(rep, walk, os.path.join(OUT, '05-new6-walk-check.png'))

    print('\nLIVE', 'FAIL %d' % len(fail) if fail else 'PASS')
    for f in fail:
        print(' -', f)
    sys.exit(1 if fail else 0)


if __name__ == '__main__':
    main()
