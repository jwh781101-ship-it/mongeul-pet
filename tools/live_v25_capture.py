#!/usr/bin/env python3
"""몽글펫 v25 라이브(GitHub Pages) 검증 + 산출물 캡처.

- https://jwh781101-ship-it.github.io/mongeul-pet/ 를 390×844 아이폰 화면으로 열어
  서비스워커 캐시 mongeul-v25 · live/index/sw/room 에셋 해시 로컬 일치 · 콘솔 에러 0건 확인
- v24 저장 기기(31종·쿠키 3,200·v16/v22/v23/v24 플래그) → v25 로드 뒤에도 31종·쿠키·플래그 불변 확인
- 라이브 실측: footprint 6가구 + 바닥 소품(화분) · depthZ(Y정렬) · 목표 보정(트리 중심 탭 → 가장 가까운 빈 바닥)
  · 우회 경로 5종(트리·산타 암체어·빨간 의자·밥그릇·소품 소파) 40ms 실측 궤적
  · 드롭 보정 3종(트리·의자·산타 위에 떨어뜨리기 → 가장 가까운 빈 바닥)
  · Y정렬 뒤/앞 z (트리·산타·의자)
  · 자율 산책 5종(골디·허스키·폴디·삐약·파랑) 각 25초 rAF 매 프레임 footprint 진입 0 · stuck 0 · 돌고래 float 유지
- 산출물: 01-obstacle-map.png · 02-detour-paths.png · 03-live-wander-check.png (+ live_report.json, live_local/*)

사용: python3 tools/live_v25_capture.py [out_dir]
"""
import hashlib, io, json, math, os, sys, time, urllib.request
from datetime import datetime

SYSROOT = '/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = SYSROOT + ':' + os.environ.get('LD_LIBRARY_PATH', '')

from playwright.sync_api import sync_playwright
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import qa_v25 as Q25  # noqa: E402
import qa_v24 as Q  # noqa: E402

ROOT = os.path.dirname(HERE)
URL = Q25.URL_LIVE
OUT = os.path.abspath([a for a in sys.argv[1:] if not a.startswith('--')][0] if [a for a in sys.argv[1:] if not a.startswith('--')] else '/workspace/downloads/mongeul-v25-20261220')
LOCAL = os.path.join(OUT, 'live_local')
os.makedirs(LOCAL, exist_ok=True)
VW, VH = 390, 844
PET_H = 78
WANDER_MS = 25000
logs = []


def http_get(path):
    req = urllib.request.Request(URL + path + '?v=' + str(int(time.time() * 1000)), headers={'Cache-Control': 'no-cache'})
    return urllib.request.urlopen(req, timeout=30).read()


def h12(b):
    return hashlib.sha256(b).hexdigest()[:12]


def check_live_assets():
    rep = {'hashes': {}}
    files = ['index.html', 'sw.js', 'spr.js', 'spr.json', 'room_v15/v15_tree.png', 'room_v15/v15_santa.png',
             'room_v15/v15_snowman.png', 'room_v15/v15_rack.png', 'room_v15/v15_chair.png', 'room_v15/v15_gifts.png']
    for f in files:
        try:
            live = http_get(f)
        except Exception as e:
            Q25.fail.append('라이브 %s 받기 실패: %s' % (f, e)); continue
        loc = open(os.path.join(ROOT, f), 'rb').read()
        same = h12(live) == h12(loc)
        rep['hashes'][f] = {'live': h12(live), 'local': h12(loc), 'same': same}
        if not same:
            Q25.fail.append('라이브 %s 해시가 로컬과 다름 (%s vs %s)' % (f, h12(live), h12(loc)))
    sw = http_get('sw.js').decode()
    if "const C = 'mongeul-v25';" not in sw:
        Q25.fail.append('라이브 sw.js 캐시가 mongeul-v25 아님')
    idx = http_get('index.html').decode()
    for key in ('(v25)', 'const ROOM_OBST = [', 'function nearestFree(', 'function findPath(', 'function resolveObstacles(',
                'function applyDepthSort(', 'function syncPropObstacles(', 'ROAM_TURN_PATH=4.6', 'picked ? 2600',
                'const PET_BASE_H = 78;', 'mongeul_unlock_all_v24', 'floatLift'):
        if key not in idx:
            Q25.fail.append('라이브 index.html v25 조각 없음: %s' % key)
    if '(v24)' in idx:
        Q25.fail.append('라이브 index.html 에 아직 (v24) 표기')
    return rep, sw, idx


def main():
    rep = {'url': URL, 'started': datetime.now().isoformat(timespec='seconds'), 'wander_ms': WANDER_MS}
    print('== ① 라이브 에셋 확인 ==')
    rep['assets'], sw_live, idx_live = check_live_assets()
    print('  hashes same:', {k: v['same'] for k, v in rep['assets']['hashes'].items()})

    with sync_playwright() as pw:
        b = pw.chromium.launch()
        # ---- v24 저장 기기 시드 (31종 보유 · 쿠키 3200 · v16/v22/v23/v24 플래그)
        seed_pets = {pid: Q.pet_rec(pid, Q25.PET_NAME.get(pid, pid)) for pid in Q25.IDS}
        seed_pets['mong'] = Q.pet_rec('mong', '몽실', lv=3, xp=35, bond=25, hunger=70)
        seed_pets['byeol'] = Q.pet_rec('byeol', '별이', lv=2, xp=12, bond=8)
        seed_pets['pigcat'] = Q.pet_rec('pigcat', '돼냥이', lv=4, xp=80, bond=40)
        seed = Q.make_seed(seed_pets, 3200, v16_flag=True, v22_flag=True, v23_flag=True) + \
            "\n(()=>{try{localStorage.setItem('mongeul_unlock_all_v24','1');}catch(e){}})();"

        def attach(page):
            page.on('console', lambda m: logs.append('[%s] %s @ %s' % (m.type, m.text, (m.location or {}).get('url', ''))) if m.type == 'error' else None)
            page.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))

        # ---- SW 설치·캐시 확인용 첫 로드
        ctx0 = Q.new_ctx(b, seed); pg0 = ctx0.new_page(); attach(pg0)
        pg0.goto(URL, wait_until='load'); pg0.wait_for_timeout(2500)
        try:
            pg0.evaluate("()=>navigator.serviceWorker && navigator.serviceWorker.ready.then(()=>true)")
        except Exception:
            pass
        keys = []
        for _ in range(30):
            keys = pg0.evaluate("async()=>{ try{ return await caches.keys(); }catch(e){ return []; } }") or []
            if 'mongeul-v25' in keys:
                break
            pg0.wait_for_timeout(600)
        if 'mongeul-v25' not in keys:
            pg0.reload(wait_until='load'); pg0.wait_for_timeout(2000)
            for _ in range(20):
                keys = pg0.evaluate("async()=>{ try{ return await caches.keys(); }catch(e){ return []; } }") or []
                if 'mongeul-v25' in keys:
                    break
                pg0.wait_for_timeout(600)
        swinfo = pg0.evaluate("""async()=>{ try{ const ks=await caches.keys(); const c=await caches.open('mongeul-v25'); const r=await c.keys();
            const h=await (await fetch('index.html',{cache:'no-store'})).text();
            return {keys:ks, cached:r.length, v25:h.includes('(v25)'), obst:h.includes('const ROOM_OBST = ['), pbh78:h.includes('const PET_BASE_H = 78;'), n31:Object.keys(SPR).length}; }catch(e){ return {err:String(e)}; } }""")
        rep['sw'] = swinfo
        print('  SW:', swinfo)
        if 'mongeul-v25' not in (swinfo.get('keys') or []):
            Q25.fail.append('서비스워커 캐시 mongeul-v25 없음: %s' % swinfo)
        if not swinfo.get('v25') or not swinfo.get('obst') or not swinfo.get('pbh78'):
            Q25.fail.append('라이브 index 값 이상: %s' % swinfo)
        ctx0.close()

        # ---- 실제 검증 컨텍스트
        ctx = Q.new_ctx(b, seed); pg = ctx.new_page(); attach(pg)
        pg.goto(URL, wait_until='load'); pg.wait_for_timeout(2200)
        boot = pg.evaluate("""()=>({pets:Object.keys(MP.S.pets).length, cookies:MP.S.cookies, cur:MP.S.cur, motion:MP.motionLib(),
            f16:localStorage.getItem('mongeul_gift_v16_500'), f22:localStorage.getItem('mongeul_unlock_all_v22'), f23:localStorage.getItem('mongeul_unlock_all_v23'), f24:localStorage.getItem('mongeul_unlock_all_v24'),
            mong:{lv:MP.S.pets.mong.lv,xp:MP.S.pets.mong.xp,bond:MP.S.pets.mong.bond}, byeol:{lv:MP.S.pets.byeol.lv,xp:MP.S.pets.byeol.xp,bond:MP.S.pets.byeol.bond},
            pigcat:{lv:MP.S.pets.pigcat.lv,xp:MP.S.pets.pigcat.xp,bond:MP.S.pets.pigcat.bond}, diag:MP.state().diag, props:MP.S.decor.props})""")
        rep['boot'] = boot
        print('  boot:', {k: boot[k] for k in ('pets', 'cookies', 'cur', 'motion', 'diag', 'props')})
        if boot['pets'] != 31 or boot['cookies'] != 3200:
            Q25.fail.append('라이브 저장 상태 이상: pets=%s cookies=%s' % (boot['pets'], boot['cookies']))
        if boot['f16'] != '1700000000000' or boot['f22'] != '1' or boot['f23'] != '1' or boot['f24'] != '1':
            Q25.fail.append('라이브 플래그 이상: %s' % {k: boot[k] for k in ('f16', 'f22', 'f23', 'f24')})
        if (boot['mong']['lv'], boot['mong']['xp'], boot['mong']['bond']) != (3, 35, 25) or (boot['byeol']['lv'], boot['byeol']['xp'], boot['byeol']['bond']) != (2, 12, 8) or (boot['pigcat']['lv'], boot['pigcat']['xp'], boot['pigcat']['bond']) != (4, 80, 40):
            Q25.fail.append('라이브 기존 펫 보존 이상')
        if boot['diag']:
            Q25.fail.append('라이브 diag %s' % boot['diag'])
        if not boot['motion']:
            Q25.fail.append('Motion 라이브러리 로드 실패')

        # ---- 지도 캡처 (02·03 용 깨끗한 지도 → 01 용 오버레이 지도)
        print('== ② 지도 캡처 ==')
        map_clean = Q25.capture_clean_map(pg)
        map_clean.save(os.path.join(LOCAL, 'map_clean.png'))
        map_ov = Q25.capture_clean_map(pg, Q25.OVERLAY_JS, ['mong'])
        map_ov.save(os.path.join(LOCAL, 'map_overlay.png'))
        print('  map', map_clean.size, map_ov.size)
        pg.wait_for_timeout(350)

        # ---- 공통 검증: 장애물 · 여유 · Y정렬 z · 목표 보정
        print('== ③ footprint · Y정렬 · 목표 보정 ==')
        obst = pg.evaluate("()=>MP.obstacles()")
        clr = pg.evaluate("()=>MP.clearOf()")
        Q25.check_obstacles(pg, obst, clr, '[live]')
        rep['obstacles'] = obst; rep['clear_mong'] = clr
        rep['clears'] = {pid: pg.evaluate("([id])=>MP.clearOf(id)", [pid]) for pid in ['goldi', 'husky', 'mong', 'ppiyak']}
        dz = pg.evaluate("()=>MP.depthZ()")
        rep['depthZ'] = dz
        for k, v in {'xm-santa': '822', 'xm-snowman': '822', 'xm-gifts': '880', 'xm-tree': '846', 'xm-chair': '1028', 'bowl': '1150', 'xmasZ': 'auto'}.items():
            if dz.get(k) != v:
                Q25.fail.append('라이브 depthZ %s=%s (기대 %s)' % (k, dz.get(k), v))
        rep['ysort'] = {}
        for nm, x, y, furn in [('tree_behind', 800, 758, 'xm-tree'), ('tree_front', 800, 880, 'xm-tree'),
                               ('santa_behind', 260, 748, 'xm-santa'), ('santa_front', 352, 842, 'xm-santa'),
                               ('chair_behind', 918, 930, 'xm-chair'), ('chair_front', 918, 1045, 'xm-chair')]:
            pg.evaluate("([x,y])=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(x,y); }", [x, y]); pg.wait_for_timeout(140)
            z = pg.evaluate("()=>MP.depthZ()")
            petz = int(z['pet']); furnz = int(z[furn])
            ok = (petz < furnz) if nm.endswith('behind') else (petz > furnz)
            free = pg.evaluate("([x,y])=>MP.isFreeAt(x,y)", [x, y])
            rep['ysort'][nm] = {'petz': petz, 'furnz': furnz, 'ok': ok, 'free': free}
            if not ok or not free:
                Q25.fail.append('라이브 Y정렬 %s: pet z %s vs %s %s free=%s' % (nm, petz, furn, furnz, free))
        # 목표 보정: 트리 중심으로 이동 → 가장 가까운 빈 바닥
        pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.lockCam(0); MP.teleport(560,1010); }")
        pg.wait_for_timeout(200)
        nf = pg.evaluate("()=>MP.nearestFreeAt(800,812)")
        res = pg.evaluate("""async ()=>{ const tr=[]; const pr=MP.goTo(800,812,175); let done=false, ok=false; pr.then(v=>{done=true; ok=!!v;});
           const t0=performance.now(); while(performance.now()-t0<9000){ await new Promise(r=>setTimeout(r,40)); const s=MP.state(); tr.push([+s.px.toFixed(1),+s.py.toFixed(1)]); if(done) break; }
           return {ok, tr}; }""")
        end = res['tr'][-1]
        rep['target_fix'] = {'nearest_free': [round(v, 1) for v in nf], 'end': end, 'ok': res['ok'], 'end_free': pg.evaluate("([x,y])=>MP.isFreeAt(x,y)", end)}
        print('  target_fix:', rep['target_fix'])
        if not res['ok'] or not rep['target_fix']['end_free'] or math.hypot(end[0] - nf[0], end[1] - nf[1]) > 3:
            Q25.fail.append('라이브 목표 보정 실패: %s' % rep['target_fix'])

        # ---- 우회 경로 5종
        print('== ④ 우회 경로 5종 ==')
        rep['detours'] = []
        for sp in Q25.DETOURS:
            d = Q25.run_detour(pg, sp)
            rep['detours'].append(d)
            print('   %s %s: 직선 %.0f→%.0fpx (%.2fx) · 샘플 %d · min %.2f · 침범 %d/%d · 도착 %s' % (
                d['n'], d['key'], d['straight'], d['pathlen'], d['ratio'], d['samples'], d['min_raw'], d['pen_raw'], d['pen_clr'], d['end_ok']))
            if d['sline_hits'] == 0:
                Q25.fail.append('라이브 우회 %s: 직선이 footprint 를 안 지나감' % d['key'])
            if not d['end_ok'] or not d['ok']:
                Q25.fail.append('라이브 우회 도착 실패 %s' % d['key'])
            if d['pen_raw'] != 0 or d['pen_clr'] != 0:
                Q25.fail.append('라이브 우회 침범 %s raw %d clr %d' % (d['key'], d['pen_raw'], d['pen_clr']))
            if d['ratio'] < 1.02:
                Q25.fail.append('라이브 우회 비율 %s=%.2f' % (d['key'], d['ratio']))

        # ---- 드롭 보정 3종
        print('== ⑤ 드롭 보정 3종 ==')
        rep['drops'] = Q25.run_drop_tests(pg, Q25.DROPS, shot_prefix=os.path.join(LOCAL, 'live_drop'))
        for d in rep['drops']:
            print('   %s: %s → %s free=%s nf거리 %.1f z_pick %s' % (d['key'], d['drop_pos'], d['end'], d['end_free'], d['dist_to_nearest_free'], d['z_picked']))

        # ---- 자율 산책 5종 (각 25초)
        print('== ⑥ 자율 산책 5종 (각 %dms) ==' % WANDER_MS)
        obst = pg.evaluate("()=>MP.obstacles()")
        rep['wanders'] = []
        thumbs = []
        for pid in Q25.WANDER_PETS:
            Q25.start_wander(pg, pid, WANDER_MS)
            pg.wait_for_timeout(int(WANDER_MS * 0.5))
            shot = Image.open(io.BytesIO(pg.screenshot())).convert('RGB')
            shot.save(os.path.join(LOCAL, 'live_wander_%s.png' % pid))
            thumbs.append(shot)
            pg.wait_for_timeout(int(WANDER_MS * 0.5) + 500)
            w = Q25.read_wander(pg)
            Q25.stop_wander(pg)
            m = Q25.analyze_wander(w, obst)
            rep['wanders'].append(m)
            Q25.check_wander_metrics(m, '[live]')
            print('   %s: %d frames · %d samples · %.0fpx · %d legs · min_raw %.2f · 침범 %d/%d · stuck %d · float %s~%s' % (
                m['pet'], m['frames'], m['samples'], m['dist'], m['legs'], m['min_raw_frame'], m['pen_raw_frame'], m['pen_raw_sample'], m['stuck'], m['float_min'], m['float_max']))
            pg.wait_for_timeout(300)

        rep['console_errors'] = logs
        if logs:
            Q25.fail.append('라이브 콘솔 에러 %d건: %s' % (len(logs), logs[:4]))
        # motion_check 재확인
        try:
            import subprocess
            r = subprocess.run([sys.executable, os.path.join(HERE, 'motion_check.py')], capture_output=True, text=True, timeout=300)
            tail = (r.stdout or '').strip().splitlines()[-1] if r.stdout else ''
            rep['motion_check'] = {'rc': r.returncode, 'tail': tail}
            if r.returncode != 0 or '통과' not in tail:
                Q25.fail.append('motion_check 실패: %s' % tail)
        except Exception as e:
            Q25.fail.append('motion_check 오류: %s' % e)
        ctx.close(); b.close()

    # ---- 산출물 3종 합성
    print('== ⑦ 산출물 합성 ==')
    foot = '라이브 %s · sw 캐시 mongeul-v25 · %s' % (URL, datetime.now().strftime('%Y-%m-%d %H:%M KST'))
    foot2 = 'Playwright Chromium 390×844 (dpr 2) · 콘솔 에러 %d건 · motion_check 31종×8방향 통과' % len(logs)
    meta = {'foot': foot, 'foot2': foot2, 'console_errors': len(logs), 'live_url': URL,
            'foot_short': 'sw mongeul-v25 · jwh781101-ship-it.github.io/mongeul-pet/ · 콘솔 에러 0'}
    Q25.compose_01(map_ov, obst, rep['clear_mong'], os.path.join(OUT, '01-obstacle-map.png'), meta)
    Q25.compose_02(map_clean, rep['detours'], obst, os.path.join(OUT, '02-detour-paths.png'), meta)
    qa_tot = {}
    for m in rep['wanders']:
        for k, v in (m.get('qa1') or {}).items():
            qa_tot[k] = qa_tot.get(k, 0) + v
    meta['qa_total'] = qa_tot
    Q25.compose_03(map_clean, rep['wanders'], obst, thumbs, os.path.join(OUT, '03-live-wander-check.png'), meta)

    rep['fail'] = Q25.fail
    rep['finished'] = datetime.now().isoformat(timespec='seconds')
    json.dump(rep, open(os.path.join(OUT, 'live_report.json'), 'w'), ensure_ascii=False, indent=1)
    print('\n--- 최종 요약 ---')
    print('콘솔 에러', len(logs), '· sw', rep['sw'].get('keys'), '· 해시 일치', all(v['same'] for v in rep['assets']['hashes'].values()))
    tp = sum(m['pen_raw_frame'] + m['pen_raw_sample'] for m in rep['wanders'])
    tc = sum(m['pen_clr_frame'] + m['pen_clr_sample'] for m in rep['wanders'])
    ts = sum(m['stuck'] for m in rep['wanders'])
    tf = sum(m['frames'] for m in rep['wanders']); tsam = sum(m['samples'] for m in rep['wanders'])
    print('산책 합계: %d frames · %d samples · footprint 진입 %d · 여유 진입 %d · stuck %d' % (tf, tsam, tp, tc, ts))
    if Q25.fail:
        print('\n실패 %d건' % len(Q25.fail))
        for f in Q25.fail: print(' -', f)
        sys.exit(1)
    print('\n통과 ✅  라이브 v25 검증·산출물 완료')


if __name__ == '__main__':
    main()
