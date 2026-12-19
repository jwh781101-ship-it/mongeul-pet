#!/usr/bin/env python3
"""몽글펫 v22 QA — 기존 사용자 전 캐릭터(18종) 일괄 해금 패치 검증.

① 정적: JS 문법 · sw.js mongeul-v22(이전 버전 잔존 없음) · (v22) 표기 · PET_BASE_H 78
   · ALL_PET_IDS = PET_IDS 기반 · mongeul_unlock_all_v22 플래그 · 토스트 문구(18종)
   · v16 500쿠키 1회 지급 유지 · 18종 이름/가격/sizeScale 불변
② 로컬 390×844 — 기존 저장(1종 보유·쿠키 120·기존 레벨·호감도 있음) 로드:
   - 18종 전부 보유(S.pets 18) · 쿠키 5,000 · 플래그 기록 · 토스트 1회 표시
   - 기존 친구 레벨·경험치·호감도·배고픔·방 설정 보존, cur 유지
   - 친구들 탭: 18장 카드 전부 '만나러 가기'/'함께 있는 중'(입양·잠금 없음), 모은 친구 18/18
   - 새로 해금된 친구(전설 별이·돼냥이 등) 클릭 → 선택 가능, 쿠키 차감 없음
   - 재로드: 쿠키·보유 수 그대로(중복 실행 없음) · 토스트 다시 안 뜸
③ 추가 시나리오: 쿠키 7,300 + v16 미수령 → 7,800 유지(줄지 않음)·토스트 순서(v16→v22)
   · 쿠키 4,999 → 정확히 5,000 · 저장 없는 새 기기 → 첫 친구 선택 뒤 다음 로드에서 해금
④ 산출물: downloads/mongeul-v22-20261219/friends-unlocked-v22.png

사용: python3 tools/qa_v22.py [out_dir]
"""
import functools, http.server, io, json, os, re, socketserver, sys, threading
from datetime import datetime

SYSROOT = '/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = SYSROOT + ':' + os.environ.get('LD_LIBRARY_PATH', '')

from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARGS = [a for a in sys.argv[1:] if not a.startswith('--')]
OUT = os.path.abspath(ARGS[0] if ARGS else '/workspace/downloads/mongeul-v22-20261219')
LOCAL = os.path.join(OUT, 'qa_local')
os.makedirs(LOCAL, exist_ok=True)
VW, VH = 390, 844
IDS = ['cloud', 'cheese', 'bori', 'mong', 'mochi', 'pong', 'lulu', 'hodu', 'byeol', 'goldi', 'foldi', 'ppiyak',
       'maltese', 'shiba', 'corgi', 'rusblue', 'siamese', 'pigcat']
EXPECT_SCALE = {'cloud': 1.0, 'cheese': 1.0, 'bori': 1.12, 'mong': 1.03, 'mochi': 0.97, 'pong': 0.90,
                'lulu': 1.0, 'hodu': 0.912, 'byeol': 1.0, 'goldi': 1.35, 'foldi': 0.98, 'ppiyak': 0.58,
                'maltese': 0.95, 'shiba': 1.12, 'corgi': 1.04, 'rusblue': 1.00, 'siamese': 1.00, 'pigcat': 1.08}
EXPECT_NAME = {'cloud': '구름이', 'cheese': '치즈', 'bori': '보리', 'mong': '몽실', 'mochi': '모찌', 'pong': '퐁',
               'lulu': '루루', 'hodu': '호두', 'byeol': '별이', 'goldi': '골디', 'foldi': '폴디', 'ppiyak': '삐약',
               'maltese': '말티', 'shiba': '시바', 'corgi': '코기', 'rusblue': '루시', 'siamese': '샤미', 'pigcat': '돼냥이'}
TOAST_V22 = '🎁 모든 친구 18종을 바로 만나볼 수 있어요!'
TOAST_V16 = '🎁 쿠키 500개 선물이 도착했어요!'
FLAG = 'mongeul_unlock_all_v22'
FONT_KR = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf'
FONT_B = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Bold.ttf'
fail, notes = [], []
UAS = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'


def font(sz, bold=False):
    fp = FONT_B if bold and os.path.exists(FONT_B) else FONT_KR
    return ImageFont.truetype(fp, sz) if os.path.exists(fp) else ImageFont.load_default()


def text(d, xy, s, sz=20, col=(235, 232, 228), bold=False, anchor=None):
    d.text(xy, s, font=font(sz, bold), fill=col, anchor=anchor)


# ------------------------------------------------------------------ ① static
def static_checks():
    html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    sw = open(os.path.join(ROOT, 'sw.js'), encoding='utf-8').read()
    import quickjs
    blocks = re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S)
    ctx = quickjs.Context()
    for i, b in enumerate(blocks):
        try:
            ctx.eval('(function(){\n' + b + '\n})')
        except Exception as e:
            fail.append('JS 문법 오류(script %d): %s' % (i, e))
    if "const C = 'mongeul-v22';" not in sw:
        fail.append('sw.js 캐시 버전이 mongeul-v22가 아님')
    for old in ('mongeul-v15', 'mongeul-v16', 'mongeul-v17', 'mongeul-v18', 'mongeul-v19', 'mongeul-v20', 'mongeul-v21;'):
        if old in sw:
            fail.append('sw.js에 %s 남아 있음' % old)
    if '(v22)' not in html or '(v21) 홈 화면에 추가하면' in html:
        fail.append('설정 화면 (v22) 표기 이상')
    if 'const PET_BASE_H = 78;' not in html:
        fail.append('PET_BASE_H 78 아님')
    if 'const BASE_SCALE = PET_BASE_H/108;' not in html:
        fail.append('BASE_SCALE 변경됨')
    for key in ('mongeul_gift_v16_500', 'v16Gift', '쿠키 500개 선물'):
        if key not in html:
            fail.append('v16 쿠키 선물 코드가 사라짐: %s' % key)
    for key in ('const ALL_PET_IDS = PET_IDS.slice();', "localStorage.getItem('mongeul_unlock_all_v22')",
                "localStorage.setItem('mongeul_unlock_all_v22', '1')", 'v22Unlock',
                'for(const id of ALL_PET_IDS)', 'S.cookies = Math.max(Number(S.cookies)||0, 5000);',
                '🎁 모든 친구 ${ALL_PET_IDS.length}종을 바로 만나볼 수 있어요!', 'let v22Unlock = false;'):
        if key not in html:
            fail.append('v22 해금 코드 누락: %s' % key)
    for pid, want in EXPECT_SCALE.items():
        mm = re.search(r"%s:\{name:'([^']+)',kind:'([^']+)',price:(\d+),toy:'([^']+)',accent:'#[0-9a-f]+',sizeScale:([0-9.]+),desc:'([^']+)'" % pid, html)
        if not mm:
            fail.append('%s PETS 항목을 못 찾음' % pid); continue
        if mm.group(1) != EXPECT_NAME[pid]:
            fail.append('%s 이름 %s (기대 %s)' % (pid, mm.group(1), EXPECT_NAME[pid]))
        if abs(float(mm.group(5)) - want) > 1e-6:
            fail.append('%s sizeScale %s (기대 %s)' % (pid, mm.group(5), want))
    m = re.search(r'const PETS = \{(.*?)\n\};', html, re.S)
    n_pets = len(re.findall(r"^  [a-z]+:\{name:'", m.group(1), re.M)) if m else 0
    if n_pets != 18:
        fail.append('PETS 항목 수 %d (기대 18)' % n_pets)
    for pid in IDS:
        for f in ('spr_%s.png' % pid, 'i5_%s.png' % pid, 'glass_%s.png' % pid):
            if not os.path.exists(os.path.join(ROOT, f)):
                fail.append('%s 없음' % f)
    return n_pets


# ------------------------------------------------------------------ browser helpers
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve(root):
    h = functools.partial(Quiet, directory=root)
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), h)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def make_seed(pets, cookies, v16_flag=True):
    """기존 사용자 저장 데이터 1개를 만드는 init 스크립트(최초 1회만 기록)."""
    st = {
        'v': 3, 'cookies': cookies, 'hearts': 7, 'cur': next(iter(pets)),
        'pets': pets,
        'decor': {'wall': 'peach', 'floor': 'wood', 'props': ['plant'], 'ownW': ['peach', 'pink'], 'ownF': ['wood'], 'ownP': ['plant']},
        'att': {'last': '', 'streak': 2, 'total': 5},
        'daily': {'date': '', 'c': {}}, 'missions': {'date': '', 'list': [], 'claim': {}, 'bonus': False, 'notified': ''},
        'stats': {'treasures': 3, 'best': 0, 'throws': 0, 'strokes': 0, 'plays': 0, 'feeds': 0, 'days': 4, 'games': 0},
        'sound': False, 'lastSeen': 0, 'first': 0, 'installed': False,
    }
    return """
(() => {
  try {
    localStorage.setItem('mongeul_hint', '1');
    if (localStorage.getItem('mongeul_test_seeded')) return;
    localStorage.setItem('mongeul_test_seeded', '1');
    %s
    const st = %s;
    const now = Date.now();
    for (const k of Object.keys(st.pets)) { st.pets[k].t = now; st.pets[k].born = now - 86400000*3; }
    st.lastSeen = now - 30000; st.first = now - 86400000*4;
    localStorage.setItem('mongeul_v1', JSON.stringify(st));
  } catch (e) {}
})();
""" % ("localStorage.setItem('mongeul_gift_v16_500', '1700000000000');" if v16_flag else "localStorage.removeItem('mongeul_gift_v16_500');",
       json.dumps(st, ensure_ascii=False))


def pet(id, name, lv=1, xp=0, bond=0, hunger=80, fun=80, energy=90):
    return {'id': id, 'name': name, 'hunger': hunger, 'fun': fun, 'energy': energy, 'xp': xp, 'lv': lv,
            'sleeping': False, 't': 0, 'bond': bond, 'born': 0, 'stage': 0}


def hide_overlays(pg):
    pg.evaluate("""()=>{ const t=document.querySelector('#toast'); if(t) t.classList.remove('on');
      const b=document.querySelector('#bubble'); if(b) b.classList.remove('on'); }""")


def collect_toasts(pg, ms):
    """ms 동안 #toast에 'on' 상태로 나타난 문구를 순서대로 수집."""
    return pg.evaluate("""(ms) => new Promise(res => {
      const el = document.querySelector('#toast'); const seen = []; let last = '';
      const t0 = performance.now();
      const id = setInterval(() => {
        const on = el && el.classList.contains('on');
        const tx = on ? el.textContent : '';
        if (tx && tx !== last) { seen.push(tx); last = tx; } else if (!on) { last = ''; }
        if (performance.now() - t0 >= ms) { clearInterval(id); res(seen); }
      }, 60);
    })""", ms)


def new_ctx(b, init_js):
    ctx = b.new_context(viewport={'width': VW, 'height': VH}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=UAS)
    ctx.add_init_script(init_js)
    return ctx


def friends_info(pg):
    return pg.evaluate("""()=>{ const cards=[...document.querySelectorAll('#sheet .card')];
        const imgs=[...document.querySelectorAll('#sheet .card img[data-pid]')];
        return {n:cards.length, broken:imgs.filter(i=>!i.complete||!i.naturalWidth).map(i=>i.dataset.pid),
          sub:(document.querySelector('#sheet .sub')||{}).textContent||'',
          cards:cards.map(cd=>({t:(cd.querySelector('.t')?.textContent||'').trim(), d:(cd.querySelector('.d')||{}).textContent||'',
            pill:(cd.querySelector('.pill')?.textContent||'').trim(), locked:cd.classList.contains('locked'),
            gray:cd.querySelector('.pill').classList.contains('gray'), id:cd.querySelector('.pill').dataset.id})) }; }""")


# ------------------------------------------------------------------ compose 02
def compose_friends(state, out_path):
    top = Image.open(os.path.join(LOCAL, 'friends_top.png')).convert('RGB')
    bot = Image.open(os.path.join(LOCAL, 'friends_bottom.png')).convert('RGB')
    W, H = 880, 1130
    im = Image.new('RGB', (W, H), (26, 24, 28))
    d = ImageDraw.Draw(im)
    text(d, (26, 14), '몽글펫 v22 — 기존 저장(1종·쿠키 120) 로드 → 친구 18종 전부 해금', 23, (255, 224, 120), True)
    text(d, (26, 50), '왼쪽: 친구들 탭 상단(모은 친구 18/18 · 내 쿠키 5,000) · 오른쪽: 아래로 스크롤한 마지막 카드들 — 전부 "만나러 가기"/"함께 있는 중"', 13, (185, 180, 172))
    im.paste(top.resize((390, 844), Image.LANCZOS), (26, 82))
    im.paste(bot.resize((390, 844), Image.LANCZOS), (440, 82))
    yy = 82 + 844 + 16
    text(d, (26, yy), '로드 전: 보유 1종(%s) · 쿠키 120 · Lv.%s · 경험치 %s · 호감도 %s' % (
        state['before']['pet'], state['before']['lv'], state['before']['xp'], state['before']['bond']), 15, (235, 205, 205))
    yy += 28
    text(d, (26, yy), '로드 후: 보유 %d/18종 · 쿠키 %s · 이름·레벨·경험치·호감도 보존 · 플래그 %s=%s' % (
        state['after']['pets'], state['after']['cookies'], FLAG, state['after']['flag']), 15, (200, 225, 195))
    yy += 28
    text(d, (26, yy), '토스트 "모든 친구 18종을 바로 만나볼 수 있어요!" 1회 · 재로드: 보유 %d종 · 쿠키 %s(중복 증가 없음) · 토스트 다시 안 뜸' % (
        state['reload']['pets'], state['reload']['cookies']), 15, (200, 225, 195))
    yy += 28
    text(d, (26, yy), '해금 친구(별이·돼냥이·폴디) 클릭 바로 선택·쿠키 차감 없음 · 콘솔 에러 %d · 재로드 토스트 재표시 %s (%s)' % (
        state['console_errors'], state['reload']['toast_seen'], state['url'].split('//')[1]), 14, (175, 200, 175))
    im.save(out_path)
    print('saved', out_path, im.size)


def main():
    n_pets = static_checks()
    print('정적: PETS', n_pets, '종')

    srv, port = serve(ROOT)
    url = 'http://127.0.0.1:%d/index.html' % port
    rep = {'url': url, 'toasts_a': [], 'toasts_b': [], 'errors': {}}
    with sync_playwright() as p:
        b = p.chromium.launch()

        # ============ ① 기존 저장: 1종(몽실 Lv.3·경험치 35·호감도 25·배고픔 70) · 쿠키 120
        logs = []
        seed = make_seed({'mong': pet('mong', '몽실', lv=3, xp=35, bond=25, hunger=70, fun=80)}, 120, v16_flag=True)
        ctx = new_ctx(b, seed)
        pg = ctx.new_page()
        pg.on('console', lambda m: logs.append('[%s] %s' % (m.type, m.text)) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))
        pg.goto(url, wait_until='load')
        toasts = collect_toasts(pg, 3400)   # 로드 직후 ~3.4초 토스트 수집
        rep['toasts_a'] = toasts
        st = pg.evaluate("""()=>{ const S=MP.S; const q=id=>S.pets[id]; return {
            pets:Object.keys(S.pets).length, ids:Object.keys(S.pets), cookies:S.cookies, cur:S.cur,
            flag:localStorage.getItem('mongeul_unlock_all_v22'), v1:JSON.parse(localStorage.getItem('mongeul_v1')).cookies,
            mong:{name:q('mong').name,lv:q('mong').lv,xp:q('mong').xp,bond:q('mong').bond,hunger:Math.round(q('mong').hunger),fun:Math.round(q('mong').fun)},
            byeol:q('byeol')&&{lv:q('byeol').lv,bond:q('byeol').bond}, pigcat:q('pigcat')&&{lv:q('pigcat').lv},
            decor:S.decor, stats:S.stats, diag:MP.state().diag }; }""")
        rep['a'] = st
        if st['pets'] != 18 or sorted(st['ids']) != sorted(IDS):
            fail.append('A: 18종 전부 보유 아님: %s' % st['ids'])
        if st['cookies'] != 5000:
            fail.append('A: 쿠키 %s (기대 5000)' % st['cookies'])
        if st['flag'] != '1':
            fail.append('A: 플래그 %s (기대 1)' % st['flag'])
        if st['cur'] != 'mong':
            fail.append('A: cur %s (기대 mong)' % st['cur'])
        mg = st['mong']
        if (mg['name'], mg['lv'], mg['xp'], mg['bond']) != ('몽실', 3, 35, 25) or mg['hunger'] < 65:
            fail.append('A: 기존 친구 보존 이상: %s' % mg)
        if st['decor']['props'] != ['plant'] or st['decor']['ownW'] != ['peach', 'pink'] or st['stats']['treasures'] != 3:
            fail.append('A: 방/기록 보존 이상: %s %s' % (st['decor'], st['stats']))
        if st['byeol'] is None or st['byeol']['lv'] != 1 or st['byeol']['bond'] != 0 or st['pigcat'] is None:
            fail.append('A: 새로 해금된 친구 초기 상태 이상: %s %s' % (st['byeol'], st['pigcat']))
        if TOAST_V22 not in toasts:
            fail.append('A: v22 해금 토스트가 안 떴음: %s' % toasts)
        if sum(1 for t in toasts if t == TOAST_V22) != 1:
            fail.append('A: v22 토스트가 1회가 아님: %s' % toasts)
        if TOAST_V16 in toasts:
            fail.append('A: 이미 받은 v16 토스트가 다시 떴음: %s' % toasts)
        if st['diag']:
            fail.append('A: diag %s' % st['diag'])
        print('A 로드 후:', {'pets': st['pets'], 'cookies': st['cookies'], 'flag': st['flag'], 'mong': mg, 'toasts': toasts})

        # 친구들 탭: 18장 전부 해금 상태
        pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); }")
        pg.evaluate("()=>{ MP.openAdopt(); }")
        pg.wait_for_timeout(1100)
        fi = friends_info(pg)
        rep['friends_a'] = {k: fi[k] for k in ('n', 'broken', 'sub')}
        if fi['n'] != 18 or fi['broken']:
            fail.append('A: 친구들 탭 카드/썸네일 이상: n=%s broken=%s' % (fi['n'], fi['broken']))
        if '모은 친구 18/18' not in fi['sub'] or '5,000' not in fi['sub'].replace('5000', '5,000'):
            fail.append('A: 친구들 탭 부제 이상: %s' % fi['sub'])
        for c in fi['cards']:
            want = '함께 있는 중' if c['id'] == 'mong' else '만나러 가기'
            if c['pill'] != want or c['locked'] or c['gray'] or '입양' in c['pill'] or '필요' in c['pill']:
                fail.append('A: 카드 상태 이상 %s: pill=%r locked=%s gray=%s' % (c['id'], c['pill'], c['locked'], c['gray']))
        print('A 친구들 탭:', rep['friends_a'], '· pill:', {c['id']: c['pill'] for c in fi['cards']})
        hide_overlays(pg)
        pg.evaluate("()=>{ const s=document.querySelector('#sheet'); s.scrollTop=0; }")
        pg.wait_for_timeout(400)
        pg.screenshot(path=os.path.join(LOCAL, 'friends_top.png'))
        pg.evaluate("()=>{ const s=document.querySelector('#sheet'); const c=document.querySelectorAll('#sheet .card'); s.scrollTop += (c[12].getBoundingClientRect().top - s.getBoundingClientRect().top) - 96; }")
        pg.wait_for_timeout(500)
        hide_overlays(pg)
        pg.screenshot(path=os.path.join(LOCAL, 'friends_bottom.png'))
        pg.evaluate("()=>{ const s=document.querySelector('#sheet'); s.scrollTop=0; }")
        pg.wait_for_timeout(250)

        # 새로 해금된 친구(전설 별이 → 돼냥이) 클릭: 즉시 선택·체험 가능, 쿠키 차감 없음
        picked = []
        for pid in ('byeol', 'pigcat', 'foldi'):
            pg.evaluate("(id)=>{ const b=document.querySelector('#sheet .card .pill[data-id=\"'+id+'\"]'); b.click(); }", pid)
            pg.wait_for_timeout(650)
            r = pg.evaluate("()=>({cur:MP.S.cur, cookies:MP.S.cookies, sheetOpen:!!document.querySelector('#sheet.on')})")
            picked.append({'id': pid, **r})
            if r['cur'] != pid or r['cookies'] != 5000:
                fail.append('A: %s 선택 실패/쿠키 변화: %s' % (pid, r))
            if pid != 'foldi':
                pg.evaluate("()=>{ MP.openAdopt(); }")
                pg.wait_for_timeout(500)
        rep['picked'] = picked
        print('A 해금 친구 선택:', picked)
        hide_overlays(pg)
        pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(LOCAL, 'room_foldi.png'))

        # 재로드: 중복 실행 없음 · 토스트 다시 안 뜸 · 보존 유지
        pg.reload(wait_until='load')
        toasts2 = collect_toasts(pg, 3200)
        st2 = pg.evaluate("""()=>{ const S=MP.S; const q=id=>S.pets[id]; return {
            pets:Object.keys(S.pets).length, cookies:S.cookies, cur:S.cur, flag:localStorage.getItem('mongeul_unlock_all_v22'),
            mong:{name:q('mong').name,lv:q('mong').lv,xp:q('mong').xp,bond:q('mong').bond,hunger:Math.round(q('mong').hunger)},
            diag:MP.state().diag }; }""")
        rep['reload'] = {**st2, 'toasts': toasts2, 'toast_seen': TOAST_V22 in toasts2}
        if st2['pets'] != 18 or st2['cookies'] != 5000 or st2['cur'] != 'foldi':
            fail.append('A: 재로드 후 상태 이상: %s' % st2)
        if TOAST_V22 in toasts2 or TOAST_V16 in toasts2:
            fail.append('A: 재로드 때 토스트가 다시 떴음: %s' % toasts2)
        if (st2['mong']['lv'], st2['mong']['xp'], st2['mong']['bond']) != (3, 35, 25):
            fail.append('A: 재로드 후 기존 친구 보존 이상: %s' % st2['mong'])
        if st2['diag']:
            fail.append('A: 재로드 diag %s' % st2['diag'])
        print('A 재로드:', rep['reload'])
        rep['errors']['a'] = logs[:]
        if logs:
            fail.append('A: 콘솔 에러 %d건: %s' % (len(logs), logs[:3]))
        compose_friends({'before': {'pet': '몽실', 'lv': 3, 'xp': 35, 'bond': 25}, 'after': st, 'reload': rep['reload'],
                         'console_errors': len(logs), 'url': url}, os.path.join(OUT, 'friends-unlocked-v22.png'))
        ctx.close()

        # ============ ② 쿠키 7,300 + v16 미수령(2종 보유) → v16 +500 → 7,800 유지, 토스트 순서 v16 → v22
        logs = []
        seed = make_seed({'cloud': pet('cloud', '구름이', lv=5, xp=120, bond=60), 'ppiyak': pet('ppiyak', '삐약', lv=2, xp=10, bond=8)}, 7300, v16_flag=False)
        ctx = new_ctx(b, seed)
        pg = ctx.new_page()
        pg.on('console', lambda m: logs.append('[%s] %s' % (m.type, m.text)) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))
        pg.goto(url, wait_until='load')
        tb = collect_toasts(pg, 6200)
        rep['toasts_b'] = tb
        stb = pg.evaluate("""()=>{ const S=MP.S; return {pets:Object.keys(S.pets).length, cookies:S.cookies, cur:S.cur,
            cloud:{lv:S.pets.cloud.lv,xp:S.pets.cloud.xp,bond:S.pets.cloud.bond}, ppiyak:{lv:S.pets.ppiyak.lv,bond:S.pets.ppiyak.bond},
            v16:localStorage.getItem('mongeul_gift_v16_500'), flag:localStorage.getItem('mongeul_unlock_all_v22'), diag:MP.state().diag }; }""")
        rep['b'] = stb
        if stb['pets'] != 18 or stb['cookies'] != 7800:
            fail.append('B: 보유/쿠키 이상 (기대 18, 7800): %s' % stb)
        if (stb['cloud']['lv'], stb['cloud']['xp'], stb['cloud']['bond'], stb['ppiyak']['lv'], stb['ppiyak']['bond']) != (5, 120, 60, 2, 8):
            fail.append('B: 기존 친구 보존 이상: %s' % stb)
        if TOAST_V16 not in tb or TOAST_V22 not in tb or tb.index(TOAST_V16) > tb.index(TOAST_V22):
            fail.append('B: 토스트 순서(v16→v22) 이상: %s' % tb)
        if stb['diag']:
            fail.append('B: diag %s' % stb['diag'])
        print('B:', {k: stb[k] for k in ('pets', 'cookies', 'cur')}, '· toasts:', tb)
        if logs:
            fail.append('B: 콘솔 에러 %d건: %s' % (len(logs), logs[:3]))
        rep['errors']['b'] = logs[:]
        ctx.close()

        # ============ ③ 쿠키 4,999 경계 → 5,000
        logs = []
        seed = make_seed({'hodu': pet('hodu', '호두')}, 4999, v16_flag=True)
        ctx = new_ctx(b, seed)
        pg = ctx.new_page()
        pg.on('console', lambda m: logs.append('[%s] %s' % (m.type, m.text)) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))
        pg.goto(url, wait_until='load')
        pg.wait_for_timeout(1200)
        stc = pg.evaluate("()=>({pets:Object.keys(MP.S.pets).length, cookies:MP.S.cookies, flag:localStorage.getItem('mongeul_unlock_all_v22')})")
        rep['c'] = stc
        if stc['pets'] != 18 or stc['cookies'] != 5000 or stc['flag'] != '1':
            fail.append('C: 경계값 이상: %s' % stc)
        print('C 4999 경계:', stc)
        if logs:
            fail.append('C: 콘솔 에러 %d건: %s' % (len(logs), logs[:3]))
        ctx.close()

        # ============ ④ 저장 없는 새 기기: 첫 친구 선택 → 다음 로드에서 해금
        logs = []
        ctx = new_ctx(b, "")
        pg = ctx.new_page()
        pg.on('console', lambda m: logs.append('[%s] %s' % (m.type, m.text)) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))
        pg.goto(url, wait_until='load')
        pg.wait_for_timeout(1400)
        s0 = pg.evaluate("()=>({starter:!!document.querySelector('#sheet.on'), flag:localStorage.getItem('mongeul_unlock_all_v22'), cur:MP.S.cur})")
        pg.evaluate("()=>{ const b=document.querySelector('#sheet .card .pill[data-id]'); b.click(); }")
        pg.wait_for_timeout(1300)
        s1 = pg.evaluate("()=>({pets:Object.keys(MP.S.pets).length, cookies:MP.S.cookies, cur:MP.S.cur, flag:localStorage.getItem('mongeul_unlock_all_v22')})")
        pg.reload(wait_until='load')
        td = collect_toasts(pg, 3200)
        s2 = pg.evaluate("()=>({pets:Object.keys(MP.S.pets).length, cookies:MP.S.cookies, cur:MP.S.cur, flag:localStorage.getItem('mongeul_unlock_all_v22'), diag:MP.state().diag})")
        rep['d'] = {'start': s0, 'picked': s1, 'reload': {**s2, 'toasts': td}}
        if not s0['starter'] or s0['flag'] is not None:
            fail.append('D: 새 기기 시작 상태 이상: %s' % s0)
        if s1['pets'] != 1 or s1['flag'] is not None:
            fail.append('D: 첫 친구 선택 직후 이상: %s' % s1)
        if s2['pets'] != 18 or s2['cookies'] < 5000 or s2['flag'] != '1' or TOAST_V22 not in td:
            fail.append('D: 새 기기 다음 로드 해금 이상: %s' % rep['d'])
        if s2['diag']:
            fail.append('D: diag %s' % s2['diag'])
        print('D 새 기기:', rep['d'])
        if logs:
            fail.append('D: 콘솔 에러 %d건: %s' % (len(logs), logs[:3]))
        ctx.close()
        b.close()

    rep['fail'] = fail
    rep['generated'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    json.dump(rep, open(os.path.join(OUT, 'qa_v22_report.json'), 'w'), ensure_ascii=False, indent=1, default=str)
    print('\n' + '=' * 60)
    if fail:
        print('QA 실패 %d건' % len(fail))
        for f in fail:
            print(' -', f)
        sys.exit(1)
    print('QA PASS — v22 전 캐릭터 해금: 18종 전부 보유·쿠키 5,000·기존 레벨/호감도/방 보존·재로드 중복 없음·토스트 1회·콘솔 에러 0')


if __name__ == '__main__':
    main()
