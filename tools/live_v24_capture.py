#!/usr/bin/env python3
"""몽글펫 v24 라이브(GitHub Pages) 검증 + 신규 6종 캡처.

- https://jwh781101-ship-it.github.io/mongeul-pet/ 를 390×844 아이폰 화면으로 열어
  서비스워커 캐시 mongeul-v24 · sw/index/spr/신규 31종 에셋(6종 i5·spr·glass) 해시 로컬 일치 · 콘솔 에러 0건 확인
- v23 저장 기기(25종·쿠키 3,200·v23 플래그) → 신규 6종 자동 해금 31/31 · 쿠키 3,200 보존 · 기존 펫 보존 · 토스트 1회 · 재로드 중복 없음
- 친구들 탭 31종 썸네일 표시(신규 6종 카드·가격) · 31종 petH · 신규 6종 8방향 링 · 걷기 →/← 연속 프레임(템플릿 일치)
- 돌고래(파랑·핑키) 둥실둥실 float · 방 안 크기(신규 6종 + 폴디·삐약·골디) · 신규 6종 유리 부비부비 로드·발동
- 산출물: 01-new6-roster-compare.png · 02-new6-friends-tab.png · 03-new6-room-scale.png
          · 04-new6-glass-nuzzle.png · 05-new6-walk-check.png

사용: python3 tools/live_v24_capture.py [out_dir]
"""
import base64, hashlib, io, json, os, re, sys, time, urllib.request
from datetime import datetime

SYSROOT = '/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = SYSROOT + ':' + os.environ.get('LD_LIBRARY_PATH', '')

from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import qa_v24 as Q  # noqa: E402

URL = 'https://jwh781101-ship-it.github.io/mongeul-pet/'
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '/workspace/downloads/mongeul-v24-20261220')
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
    files = ['index.html', 'sw.js', 'spr.js', 'spr.json'] + ['i5_%s.png' % p for p in NEW] + ['spr_%s.png' % p for p in NEW] + ['glass_%s.png' % p for p in NEW]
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
    if "const C = 'mongeul-v24';" not in sw:
        fail.append('라이브 sw.js 캐시가 mongeul-v24 아님')
    idx = http_get('index.html').decode()
    if '(v24)' not in idx or "monkey:{name:'몽키'" not in idx or "dolphin_pink:{name:'핑키'" not in idx or 'mongeul_unlock_all_v24' not in idx or 'floatLift' not in idx:
        fail.append('라이브 index.html 에 신규 6종/(v24)/해금/둥실둥실 코드 없음')
    return rep


def compose_02(rep, out_path):
    """라이브 친구들 탭: 상단(친구들 · 31/31) + 하단(신규 6종 카드 · 보유 상태)."""
    top = Image.open(os.path.join(LOCAL, 'live_friends_top.png')).convert('RGB')
    bot = Image.open(os.path.join(LOCAL, 'live_friends_bottom.png')).convert('RGB')
    W, H = 900, 1210
    im = Image.new('RGB', (W, H), (26, 24, 28))
    d = ImageDraw.Draw(im)
    Q.text(d, (26, 14), '몽글펫 v24 라이브 — 친구들 탭 (390×844 · 도감 31종 · 신규 6종 카드)', 23, (255, 224, 120), True)
    Q.text(d, (26, 50), '왼쪽: 친구들 탭 상단(모은 친구 31/31 · 내 쿠키 3,200) · 오른쪽: 아래로 스크롤한 신규 6종 카드(전부 보유 · 만나러 가기)', 14, (185, 180, 172))
    im.paste(top.resize((390, 844), Image.LANCZOS), (26, 82))
    im.paste(bot.resize((390, 844), Image.LANCZOS), (470, 82))
    fr = rep.get('friends', {})
    yy = 82 + 844 + 12
    price_txt = ' · '.join('%s %d' % (Q.EXPECT_NAME[p], Q.EXPECT_PRICE[p]) for p in NEW)
    Q.text(d, (26, yy), '친구들 탭 썸네일: %d장 로드 · 깨짐 %d · 신규 6종 입양가: %s' % (fr.get('n', 0), len(fr.get('broken', [])), price_txt), 13, (200, 225, 195))
    yy += 30
    x = 26
    for pid in NEW:
        th = Image.open(os.path.join(ROOT, 'i5_%s.png' % pid)).convert('RGBA')
        tile = Image.new('RGB', (110, 110), (255, 250, 242))
        sc = min(102 / th.width, 102 / th.height)
        r = th.resize((int(th.width * sc), int(th.height * sc)), Image.LANCZOS)
        tile.paste(r, ((110 - r.width) // 2, (110 - r.height) // 2), r)
        im.paste(tile, (x, yy))
        Q.text(d, (x, yy + 114), Q.EXPECT_NAME[pid], 15, (255, 224, 120), True)
        Q.text(d, (x, yy + 136), '%s · %d' % (pid, Q.EXPECT_PRICE[pid]), 11, (180, 200, 230))
        x += 120
    Q.text(d, (26, H - 26), '라이브 %s · sw mongeul-v24 · 콘솔 에러 %d · 해시 일치 %s' % (URL, len(logs), all(v['same'] for v in rep.get('hashes', {}).values())), 13, (175, 200, 175))
    im.save(out_path)
    print('saved', out_path, im.size)


def compose_04(rep, out_path):
    """신규 6종 유리 부비부비 라이브 발동 화면 6컷 모음."""
    rows = (len(NEW) + 2) // 3
    W, H = 1290, 92 + rows * 700 + 20
    im = Image.new('RGB', (W, H), (26, 24, 28))
    d = ImageDraw.Draw(im)
    Q.text(d, (26, 18), '몽글펫 v24 라이브 — 신규 6종 유리 부비부비 (glass_<id>.png 로드·발동 · 390×844)', 25, (255, 224, 120), True)
    Q.text(d, (26, 54), '문지르면 화면 아래에서 커다란 얼굴 클로즈업이 올라와 앞발·날개·지느러미를 유리에 대고 부비부비 · 톡 누르면 닫힘 · 6종 모두 naturalWidth 1024 확인', 15, (185, 180, 172))
    for i, pid in enumerate(NEW):
        r, c = i // 3, i % 3
        x = 26 + c * 418
        y = 92 + r * 700
        shot = Image.open(os.path.join(LOCAL, 'live_glass_%s.png' % pid)).convert('RGB')
        # 아래쪽 얼굴 클로즈업 중심으로 잘라 390×620
        crop = shot.crop((0, 520, 780, 1688)).resize((390, 584), Image.LANCZOS)
        im.paste(crop, (x, y))
        gi = rep.get('glass', {}).get(pid, {})
        Q.text(d, (x, y + 592), '%s (%s)' % (Q.EXPECT_NAME[pid], pid), 18, (255, 224, 120), True)
        Q.text(d, (x, y + 616), 'src %s · naturalWidth %s · on %s' % (gi.get('src'), gi.get('nw'), gi.get('on')), 13, (200, 225, 195))
        Q.text(d, (x, y + 636), 'sizeScale %.2f · %d쿠키' % (EXPECT_SCALE[pid], Q.EXPECT_PRICE[pid]), 13, (190, 200, 220))
    im.save(out_path)
    print('saved', out_path, im.size)


def main():
    rep = check_assets()
    rep['generated'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    rep['url'] = URL
    with sync_playwright() as p:
        b = p.chromium.launch()
        html_local = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
        names = {pid: (Q.EXPECT_NAME.get(pid) or re.search(r"%s:\{name:'([^']+)'" % pid, html_local).group(1)) for pid in IDS}
        seed_pets = {'mong': Q.pet_rec('mong', '몽실', lv=3, xp=35, bond=25, hunger=70)}
        for pid in Q.LEGACY25:
            if pid not in seed_pets:
                seed_pets[pid] = Q.pet_rec(pid, names[pid])
        seed_pets['byeol'] = Q.pet_rec('byeol', '별이', lv=2, xp=12, bond=8)
        seed_pets['pigcat'] = Q.pet_rec('pigcat', '돼냥이', lv=4, xp=80, bond=40)
        seed = Q.make_seed(seed_pets, 3200, v16_flag=True, v22_flag=True, v23_flag=True)

        # ---- ① SW 설치·캐시 확인용 첫 로드
        ctx = Q.new_ctx(b, seed)
        pg = ctx.new_page()
        pg.on('console', lambda m: logs.append('[%s] %s @ %s' % (m.type, m.text, (m.location or {}).get('url', ''))) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))
        pg.goto(URL, wait_until='load')
        pg.wait_for_timeout(2500)
        try:
            pg.evaluate("()=>navigator.serviceWorker && navigator.serviceWorker.ready.then(()=>true)")
        except Exception:
            pass
        keys = []
        for _ in range(25):
            keys = pg.evaluate("async()=>{ try{ return await caches.keys(); }catch(e){ return []; } }")
            if 'mongeul-v24' in (keys or []):
                break
            pg.wait_for_timeout(600)
        sw = pg.evaluate("async()=>{ const ks=await caches.keys(); const c=await caches.open('mongeul-v24'); const r=await c.keys(); const h=await (await fetch('index.html',{cache:'no-store'})).text(); return {keys:ks, cached:r.length, pbh78:h.includes('const PET_BASE_H = 78;'), v24:h.includes('(v24)'), unlock:h.includes('mongeul_unlock_all_v24'), float:h.includes('floatLift'), pets31:['monkey','glider','chameleon','macaw','dolphin_blue','dolphin_pink'].every(id=>h.includes(id+\":{name:'\"))}; }")
        rep['sw'] = sw
        if 'mongeul-v24' not in sw['keys']:
            fail.append('서비스워커 캐시 mongeul-v24 없음: %s' % sw['keys'])
        if not sw.get('pbh78') or not sw.get('v24') or not sw.get('unlock') or not sw.get('pets31') or not sw.get('float'):
            fail.append('라이브 index 값 이상: %s' % sw)
        print('SW:', sw)
        ctx.close()

        # ---- ② 새 컨텍스트에서 v23 저장 기기 → v24 자동 해금·토스트 1회 수집
        ctx = Q.new_ctx(b, seed)
        pg = ctx.new_page()
        pg.on('console', lambda m: logs.append('[%s] %s @ %s' % (m.type, m.text, (m.location or {}).get('url', ''))) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))
        pg.goto(URL, wait_until='load')
        toasts = Q.collect_toasts(pg, 3600)
        rep['toasts'] = toasts
        st = pg.evaluate("""()=>{ const S=MP.S; const q=id=>S.pets[id]; const p=id=>q(id)?{name:q(id).name,lv:q(id).lv,xp:q(id).xp,bond:q(id).bond,hunger:Math.round(q(id).hunger)}:null;
            return {pets:Object.keys(S.pets).length, cookies:S.cookies, cur:S.cur,
              f16:localStorage.getItem('mongeul_gift_v16_500'), f22:localStorage.getItem('mongeul_unlock_all_v22'), f23:localStorage.getItem('mongeul_unlock_all_v23'), f24:localStorage.getItem('mongeul_unlock_all_v24'),
              mong:p('mong'), byeol:p('byeol'), pigcat:p('pigcat'), husky:p('husky'), monkey:p('monkey'), glider:p('glider'), chameleon:p('chameleon'), macaw:p('macaw'), dolphin_blue:p('dolphin_blue'), dolphin_pink:p('dolphin_pink'), decor:S.decor.props, diag:MP.state().diag }; }""")
        rep['after_load'] = st
        keys2 = pg.evaluate("async()=>await caches.keys()") or []
        rep['cache_keys'] = keys2
        if st['pets'] != 31:
            fail.append('라이브 해금 31종 아님: %s' % st['pets'])
        if st['cookies'] != 3200:
            fail.append('라이브 쿠키 잔액 보존 안 됨: %s (기대 3200)' % st['cookies'])
        if st['f24'] != '1' or st['f23'] != '1' or st['f22'] != '1':
            fail.append('라이브 플래그 이상 f22=%s f23=%s f24=%s' % (st['f22'], st['f23'], st['f24']))
        if (st['mong']['lv'], st['mong']['xp'], st['mong']['bond']) != (3, 35, 25) or st['mong']['hunger'] < 65:
            fail.append('라이브 기존 몽실 보존 이상: %s' % st['mong'])
        if (st['byeol']['lv'], st['byeol']['xp'], st['byeol']['bond']) != (2, 12, 8) or (st['pigcat']['lv'], st['pigcat']['xp'], st['pigcat']['bond']) != (4, 80, 40):
            fail.append('라이브 기존 별이/돼냥이 보존 이상: %s %s' % (st['byeol'], st['pigcat']))
        if any(st[k] is None or st[k]['lv'] != 1 or st[k]['bond'] != 0 for k in NEW):
            fail.append('라이브 신규 6종 초기 상태 이상: %s' % {k: st[k] for k in NEW})
        if toasts.count(Q.TOAST_V24) != 1:
            fail.append('라이브 v24 해금 토스트 1회 아님: %s' % toasts)
        if Q.TOAST_V23 in toasts or Q.TOAST_V22 in toasts or Q.TOAST_V16 in toasts:
            fail.append('라이브 이미 받은 v16/v22/v23 토스트 재표시: %s' % toasts)
        if st['diag']:
            fail.append('라이브 diag %s' % st['diag'])
        print('라이브 로드:', {k: st[k] for k in ('pets', 'cookies', 'f24', 'cur')}, '· toasts', toasts)

        # ---- 친구들 탭 31종 (전부 해금 상태)
        pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.openAdopt(); }")
        pg.wait_for_timeout(1200)
        finfo = pg.evaluate("""()=>{ const imgs=[...document.querySelectorAll('#sheet .card img[data-pid]')];
            const cards=[...document.querySelectorAll('#sheet .card')].map(cd=>({t:cd.querySelector('.t')?.textContent.trim(), d:cd.querySelector('.d')?.textContent.trim(), pill:cd.querySelector('.pill')?.textContent.trim(), id:cd.querySelector('.pill')?.dataset.id, locked:cd.classList.contains('locked')}));
            return {n:imgs.length, ids:imgs.map(i=>i.dataset.pid), broken:imgs.filter(i=>!i.complete||!i.naturalWidth).map(i=>i.dataset.pid),
                    sub:(document.querySelector('#sheet .sub')||{}).textContent||'', newCards:cards.slice(25)}; }""")
        rep['friends'] = finfo
        if finfo['n'] != 31 or finfo['broken']:
            fail.append('라이브 친구들 탭 썸네일 이상: %s' % {k: finfo[k] for k in ('n', 'broken')})
        if '모은 친구 31/31' not in finfo['sub']:
            fail.append('라이브 친구들 탭 부제 이상: %s' % finfo['sub'])
        for c in finfo['newCards']:
            if c['pill'] != '만나러 가기' or c['locked']:
                fail.append('라이브 신규 카드 상태 이상 %s: %s' % (c['id'], c))
        Q.hide_overlays(pg)
        pg.evaluate("()=>{ const s=document.querySelector('#sheet'); s.scrollTop=0; }")
        pg.wait_for_timeout(400)
        pg.screenshot(path=os.path.join(LOCAL, 'live_friends_top.png'))
        pg.evaluate("()=>{ const s=document.querySelector('#sheet'); const c=document.querySelectorAll('#sheet .card'); s.scrollTop += (c[25].getBoundingClientRect().top - s.getBoundingClientRect().top) - 120; }")
        pg.wait_for_timeout(500)
        pg.evaluate("()=>{ const t=document.querySelector('#toast'); if(t) t.classList.remove('on'); }")
        pg.screenshot(path=os.path.join(LOCAL, 'live_friends_bottom.png'))
        print('라이브 친구들 탭:', finfo['n'], '장 · broken', finfo['broken'], '· sub:', finfo['sub'], '· 신규 카드:', [(c['t'], c['pill']) for c in finfo['newCards']])
        pg.evaluate("()=>{ const b=document.querySelector('#sheet .card .pill[data-id=\"monkey\"]'); b.click(); }")
        pg.wait_for_timeout(750)
        pk = pg.evaluate("()=>({cur:MP.S.cur, cookies:MP.S.cookies})")
        rep['pick_monkey'] = pk
        if pk['cur'] != 'monkey' or pk['cookies'] != 3200:
            fail.append('라이브 몽키 선택 이상: %s' % pk)
        print('라이브 몽키 선택:', pk)

        # ---- 재로드: 중복 실행·토스트 없음
        pg.reload(wait_until='load')
        t2 = Q.collect_toasts(pg, 2600)
        st2 = pg.evaluate("()=>({pets:Object.keys(MP.S.pets).length, cookies:MP.S.cookies, cur:MP.S.cur, f24:localStorage.getItem('mongeul_unlock_all_v24'), diag:MP.state().diag})")
        rep['reload'] = {**st2, 'toasts': t2}
        if st2['pets'] != 31 or st2['cookies'] != 3200 or st2['cur'] != 'monkey' or any(t in t2 for t in (Q.TOAST_V22, Q.TOAST_V23, Q.TOAST_V24, Q.TOAST_V16)):
            fail.append('라이브 재로드 이상: %s' % rep['reload'])
        if st2['diag']:
            fail.append('라이브 재로드 diag %s' % st2['diag'])
        print('라이브 재로드:', rep['reload'])

        pg.evaluate("()=>{ MP.adoptAll(); MP.setState({cookies:2000, hearts:20, cur:'monkey'}); }")
        pg.wait_for_timeout(300)
        pg.reload(wait_until='load')
        pg.wait_for_timeout(1400)

        # ---- 31종 petH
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
        print('31종 petH:', {k: v['petH'] for k, v in petH.items()})

        # ---- 신규 6종
        rep['walk'] = {}
        rep['glass'] = {}
        rep['scale'] = {}
        rep['probe'] = {}
        rep['float'] = {}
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

            # v24: 돌고래 둥실둥실 float 샘플링
            fl = pg.evaluate("""async()=>{ const out=[]; for(let i=0;i<24;i++){ await new Promise(r=>setTimeout(r,55)); out.push(MP.state().float); } return out; }""")
            rep['float'][pid] = {'min': min(fl), 'max': max(fl), 'range': round(max(fl) - min(fl), 2), 'samples': [round(x, 1) for x in fl]}
            if pid.startswith('dolphin_'):
                if min(fl) < 4 or (max(fl) - min(fl)) < 2:
                    fail.append('라이브 %s 둥실둥실 float 이상: %s' % (pid, rep['float'][pid]))
            elif max(abs(x) for x in fl) > 0.01:
                fail.append('라이브 %s float가 0이어야 하는데 %s' % (pid, rep['float'][pid]))
            print('float %s: %s' % (pid, {k: rep['float'][pid][k] for k in ('min', 'max', 'range')}))

            walk = {}
            for key, (dx, dy, deg) in (('right', (360, 0, 0.0)), ('left', (-360, 0, 3.14159265))):
                fr = pg.evaluate(Q.CAPTURE_WALK_JS, {'dx': dx, 'dy': dy, 'deg': deg, 'n': 16, 'step': 55})
                for i, f in enumerate(fr):
                    raw = base64.b64decode(f['url'].split(',', 1)[1])
                    open(os.path.join(LOCAL, 'live_walk_%s_%s_%02d.png' % (pid, key, i)), 'wb').write(raw)
                    f['sign'] = round(Q.face_sign(raw), 3)
                    f['match'] = Q.template_match(pid, raw, expect_mirror=(key == 'left'))
                walk[key] = fr
                W0, W1 = Q.WALK_WIN
                mirrors = set(bool(f['mirror']) for f in fr[W0:W1])
                rows = set(f['row'] for f in fr[W0:W1])
                signs = [f['sign'] for f in fr[W0:W1]]
                matches = [f['match'] for f in fr[W0:W1]]
                if rows != {0}:
                    fail.append('라이브 %s 걷기 %s row0 아님: %s' % (pid, key, sorted(rows)))
                if mirrors != {(key == 'left')}:
                    fail.append('라이브 %s 걷기 %s mirror 이상: %s' % (pid, key, sorted(mirrors)))
                if len(set(f['col'] for f in fr[W0:W1])) < 4:
                    fail.append('라이브 %s 걷기 %s 프레임 4컷 미달' % (pid, key))
                if not all(m['ok_mirror'] for m in matches):
                    fail.append('라이브 %s 걷기 %s 템플릿 방향 불일치: %s' % (pid, key, [m for m in matches if not m['ok_mirror']]))
                if min(m['gap'] for m in matches) <= 0:
                    fail.append('라이브 %s 걷기 %s 템플릿 방향 우세(gap) 0 이하' % (pid, key))
                pure = [f for f in fr[W0:W1] if f['match']['d'] < 12]
                if pure and any(min((f['match']['col'] - f['col']) % 4, (f['col'] - f['match']['col']) % 4) > 1 for f in pure):
                    fail.append('라이브 %s 걷기 %s 순수 프레임 셀 불일치' % (pid, key))
                if key == 'right' and sum(signs) / len(signs) <= 0.02:
                    fail.append('라이브 %s 걷기 → 방향 부호 우세 아님 %s' % (pid, signs))
                if key == 'left' and sum(signs) / len(signs) >= -0.02:
                    fail.append('라이브 %s 걷기 ← 방향 부호 우세 아님 %s' % (pid, signs))
            rep['walk'][pid] = {'right': [{'row': f['row'], 'col': f['col'], 'mirror': f['mirror'], 'sign': f['sign'], 'match': f['match']} for f in walk['right']],
                                'left': [{'row': f['row'], 'col': f['col'], 'mirror': f['mirror'], 'sign': f['sign'], 'match': f['match']} for f in walk['left']]}
            rep['_walk_raw_' + pid] = walk
            print('걷기 %s: → sign %+.2f~%+.2f match %d/12 · ← sign %+.2f~%+.2f match %d/12' % (pid, min(f['sign'] for f in walk['right'][Q.WALK_WIN[0]:Q.WALK_WIN[1]]), max(f['sign'] for f in walk['right'][Q.WALK_WIN[0]:Q.WALK_WIN[1]]), sum(f['match']['ok_mirror'] for f in walk['right'][Q.WALK_WIN[0]:Q.WALK_WIN[1]]), min(f['sign'] for f in walk['left'][Q.WALK_WIN[0]:Q.WALK_WIN[1]]), max(f['sign'] for f in walk['left'][Q.WALK_WIN[0]:Q.WALK_WIN[1]]), sum(f['match']['ok_mirror'] for f in walk['left'][Q.WALK_WIN[0]:Q.WALK_WIN[1]])))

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
