#!/usr/bin/env python3
"""몽글펫 v22 라이브(GitHub Pages) 검증 — 전 캐릭터 18종 일괄 해금 패치.

- https://jwh781101-ship-it.github.io/mongeul-pet/ 를 390×844 아이폰 화면으로 열어
  · 라이브 sw.js 캐시 mongeul-v22 · index.html/index 해시 로컬 일치 · (v22) · ALL_PET_IDS · PET_BASE_H 78
  · 기존 저장(1종 몽실 Lv.3·경험치 35·호감도 25 · 쿠키 120 · v16 수령済)으로 로드
    → 18종 전부 보유 · 쿠키 5,000 · 플래그 1 · 해금 토스트 1회 · 기존 펫 값 보존
  · 친구들 탭 18장 전부 '만나러 가기'/'함께 있는 중'(잠금·입양 없음) · 썸네일 로드
  · 해금 친구(별이) 클릭 → 선택 · 쿠키 차감 없음 · 재로드 → 중복 실행/토스트 없음
  · 콘솔 에러 0건
- 사용: python3 tools/live_v22_capture.py [out_dir]
"""
import hashlib, json, os, sys, time, urllib.request
from datetime import datetime

SYSROOT = '/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = SYSROOT + ':' + os.environ.get('LD_LIBRARY_PATH', '')

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import qa_v22 as Q  # noqa: E402

URL = 'https://jwh781101-ship-it.github.io/mongeul-pet/'
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '/workspace/downloads/mongeul-v22-20261219')
LOCAL = os.path.join(OUT, 'live_local')
os.makedirs(LOCAL, exist_ok=True)
fail, logs = [], []


def http_get(path):
    req = urllib.request.Request(URL + path + '?v=' + str(int(time.time() * 1000)), headers={'Cache-Control': 'no-cache'})
    return urllib.request.urlopen(req, timeout=30).read()


def h12(b):
    return hashlib.sha256(b).hexdigest()[:12]


rep = {'url': URL, 'hashes': {}}
# ---- 라이브 정적 확인
for f in ('index.html', 'sw.js', 'spr.js', 'spr.json'):
    try:
        live = http_get(f)
    except Exception as e:
        fail.append('라이브 %s 받기 실패: %s' % (f, e)); continue
    loc = open(os.path.join(ROOT, f), 'rb').read()
    same = h12(live) == h12(loc)
    rep['hashes'][f] = {'live': h12(live), 'local': h12(loc), 'same': same}
    if not same:
        fail.append('라이브 %s 해시가 로컬과 다름' % f)
sw_txt = http_get('sw.js').decode()
idx_txt = http_get('index.html').decode()
for key in ("const C = 'mongeul-v22';",):
    if key not in sw_txt:
        fail.append('라이브 sw.js에 %s 없음' % key)
for key in ('(v22)', 'const ALL_PET_IDS = PET_IDS.slice();', 'mongeul_unlock_all_v22', 'const PET_BASE_H = 78;',
            '🎁 모든 친구 ${ALL_PET_IDS.length}종을 바로 만나볼 수 있어요!'):
    if key not in idx_txt:
        fail.append('라이브 index.html에 %s 없음' % key)
print('라이브 해시 일치:', all(v['same'] for v in rep['hashes'].values()), {k: v['same'] for k, v in rep['hashes'].items()})

with sync_playwright() as p:
    b = p.chromium.launch()
    seed = Q.make_seed({'mong': Q.pet('mong', '몽실', lv=3, xp=35, bond=25, hunger=70, fun=80)}, 120, v16_flag=True)
    ctx = Q.new_ctx(b, seed)
    pg = ctx.new_page()
    pg.on('console', lambda m: logs.append('[%s] %s' % (m.type, m.text)) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))
    pg.goto(URL, wait_until='load')
    pg.wait_for_timeout(2600)
    try:
        pg.evaluate("()=>navigator.serviceWorker && navigator.serviceWorker.ready.then(()=>true)")
    except Exception:
        pass
    keys = []
    for _ in range(25):
        keys = pg.evaluate("async()=>{ try{ return await caches.keys(); }catch(e){ return []; } }") or []
        if 'mongeul-v22' in keys:
            break
        pg.wait_for_timeout(600)
    rep['cache_keys_first'] = keys
    # 첫 로드는 SW 설치 전 페이지일 수 있으니 재로드해서 해금 패치·토스트를 라이브 SW 캐시 상태에서 확인
    ctx2 = Q.new_ctx(b, seed)
    pg.close(); ctx.close()
    pg = ctx2.new_page()
    pg.on('console', lambda m: logs.append('[%s] %s' % (m.type, m.text)) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))
    pg.goto(URL, wait_until='load')
    toasts = Q.collect_toasts(pg, 3600)
    rep['toasts'] = toasts
    st = pg.evaluate("""()=>{ const S=MP.S; const q=id=>S.pets[id]; return {
        pets:Object.keys(S.pets).length, cookies:S.cookies, cur:S.cur, flag:localStorage.getItem('mongeul_unlock_all_v22'),
        mong:{name:q('mong').name,lv:q('mong').lv,xp:q('mong').xp,bond:q('mong').bond,hunger:Math.round(q('mong').hunger)},
        decor:S.decor.props, diag:MP.state().diag,
        sw:document.querySelector('#sheet')?true:true }; }""")
    rep['after_load'] = st
    keys = pg.evaluate("async()=>await caches.keys()") or []
    rep['cache_keys'] = keys
    pbh = pg.evaluate("()=>fetch('index.html?t='+Date.now(),{cache:'no-store'}).then(r=>r.text()).then(h=>({pbh78:h.includes('const PET_BASE_H = 78;'), v22:h.includes('(v22)'), all:h.includes('const ALL_PET_IDS = PET_IDS.slice();'), pets18:h.includes(\"pigcat:{name:'돼냥이'\")}))")
    rep['live_index'] = pbh
    if 'mongeul-v22' not in keys:
        fail.append('라이브 서비스워커 캐시 mongeul-v22 없음: %s' % keys)
    if not all(pbh.values()):
        fail.append('라이브 index 값 이상: %s' % pbh)
    if st['pets'] != 18 or st['cookies'] != 5000 or st['flag'] != '1':
        fail.append('라이브 해금 상태 이상: %s' % st)
    if st['mong'] != {'name': '몽실', 'lv': 3, 'xp': 35, 'bond': 25, 'hunger': 70} and not (st['mong']['name'] == '몽실' and st['mong']['lv'] == 3 and st['mong']['xp'] == 35 and st['mong']['bond'] == 25 and st['mong']['hunger'] >= 65):
        fail.append('라이브 기존 친구 보존 이상: %s' % st['mong'])
    if Q.TOAST_V22 not in toasts or toasts.count(Q.TOAST_V22) != 1:
        fail.append('라이브 해금 토스트 이상: %s' % toasts)
    if st['diag']:
        fail.append('라이브 diag %s' % st['diag'])
    print('라이브 로드:', {'pets': st['pets'], 'cookies': st['cookies'], 'flag': st['flag'], 'mong': st['mong'], 'toasts': toasts})

    # 친구들 탭
    pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.openAdopt(); }")
    pg.wait_for_timeout(1300)
    fi = Q.friends_info(pg)
    rep['friends'] = {k: fi[k] for k in ('n', 'broken', 'sub')}
    if fi['n'] != 18 or fi['broken']:
        fail.append('라이브 친구들 탭 카드/썸네일 이상: %s' % rep['friends'])
    for c in fi['cards']:
        want = '함께 있는 중' if c['id'] == 'mong' else '만나러 가기'
        if c['pill'] != want or c['locked'] or c['gray'] or '입양' in c['pill']:
            fail.append('라이브 카드 상태 이상 %s: pill=%r locked=%s gray=%s' % (c['id'], c['pill'], c['locked'], c['gray']))
    Q.hide_overlays(pg)
    pg.evaluate("()=>{ document.querySelector('#sheet').scrollTop=0; }")
    pg.wait_for_timeout(400)
    pg.screenshot(path=os.path.join(LOCAL, 'friends_top.png'))
    pg.evaluate("()=>{ const s=document.querySelector('#sheet'); s.scrollTop=s.scrollHeight; }")
    pg.wait_for_timeout(500)
    Q.hide_overlays(pg)
    pg.screenshot(path=os.path.join(LOCAL, 'friends_bottom.png'))
    print('라이브 친구들 탭:', rep['friends'], '· pill 종류:', sorted(set(c['pill'] for c in fi['cards'])))

    # 해금 친구(별이) 클릭 → 선택, 쿠키 차감 없음
    pg.evaluate("()=>{ document.querySelector('#sheet').scrollTop=0; }")
    pg.wait_for_timeout(300)
    pg.evaluate("()=>{ document.querySelector('#sheet .card .pill[data-id=\"byeol\"]').click(); }")
    pg.wait_for_timeout(800)
    pk = pg.evaluate("()=>({cur:MP.S.cur, cookies:MP.S.cookies})")
    rep['pick_byeol'] = pk
    if pk['cur'] != 'byeol' or pk['cookies'] != 5000:
        fail.append('라이브 별이 선택 이상: %s' % pk)
    print('라이브 별이 선택:', pk)

    # 재로드: 중복 없음
    pg.reload(wait_until='load')
    t2 = Q.collect_toasts(pg, 3300)
    st2 = pg.evaluate("()=>({pets:Object.keys(MP.S.pets).length, cookies:MP.S.cookies, cur:MP.S.cur, flag:localStorage.getItem('mongeul_unlock_all_v22'), diag:MP.state().diag})")
    rep['reload'] = {**st2, 'toasts': t2}
    if st2['pets'] != 18 or st2['cookies'] != 5000 or st2['cur'] != 'byeol' or Q.TOAST_V22 in t2 or Q.TOAST_V16 in t2:
        fail.append('라이브 재로드 이상: %s' % rep['reload'])
    if st2['diag']:
        fail.append('라이브 재로드 diag %s' % st2['diag'])
    print('라이브 재로드:', rep['reload'])
    ctx2.close()
    b.close()

rep['console_errors'] = logs
if logs:
    fail.append('라이브 콘솔 에러 %d건: %s' % (len(logs), logs[:3]))
rep['fail'] = fail
rep['generated'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
json.dump(rep, open(os.path.join(OUT, 'live_report.json'), 'w'), ensure_ascii=False, indent=1, default=str)
print('\nLIVE', 'FAIL %d' % len(fail) if fail else 'PASS')
for f in fail:
    print(' -', f)
sys.exit(1 if fail else 0)
