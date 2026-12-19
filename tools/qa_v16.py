#!/usr/bin/env python3
"""몽글펫 v16 QA — 기존 사용자 쿠키 +500 1회 지급 패치 검증.

① 기존 저장 상태(쿠키 120, 펫 2마리·레벨·호감도·방 설정) → 첫 로드 620쿠키 + 선물 토스트
② 재로드(새로고침) → 여전히 620쿠키, 중복 지급 없음
③ 신규 사용자(저장 상태 없음) → 지급 없음(쿠키 30), 스타터 → 재방문에도 지급 없음
④ JS 문법 검사 · sw.js mongeul-v16 · 설정 (v16) 표기 · 콘솔 에러 0

사용: python3 tools/qa_v16.py [out_dir]
"""
import functools, http.server, json, os, re, socketserver, sys, threading
from datetime import datetime

SYSROOT = '/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = SYSROOT + ':' + os.environ.get('LD_LIBRARY_PATH', '')

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '/workspace/downloads/mongeul-v16-20261219')
LOCAL = os.path.join(OUT, 'qa_local')
os.makedirs(LOCAL, exist_ok=True)
VW, VH = 390, 844
fail, notes = [], []

SEED = {
    'v': 3, 'cookies': 120, 'hearts': 7, 'cur': 'mong',
    'pets': {
        'mong': {'id': 'mong', 'name': '몽실', 'hunger': 70, 'fun': 80, 'energy': 90, 'xp': 35, 'lv': 3,
                 'sleeping': False, 't': 0, 'bond': 25, 'born': 0, 'stage': 0},
        'goldi': {'id': 'goldi', 'name': '골디', 'hunger': 60, 'fun': 55, 'energy': 85, 'xp': 10, 'lv': 2,
                  'sleeping': False, 't': 0, 'bond': 12, 'born': 0, 'stage': 0},
    },
    'decor': {'wall': 'peach', 'floor': 'wood', 'props': ['plant'], 'ownW': ['peach', 'pink'], 'ownF': ['wood'], 'ownP': ['plant']},
    'att': {'last': '', 'streak': 2, 'total': 5},
    'daily': {'date': '', 'c': {}},
    'missions': {'date': '', 'list': [], 'claim': {}, 'bonus': False, 'notified': ''},
    'stats': {'treasures': 3, 'best': 0, 'throws': 0, 'strokes': 0, 'plays': 0, 'feeds': 0, 'days': 4, 'games': 0},
    'sound': False, 'lastSeen': 0, 'first': 0, 'installed': False,
}

SEED_JS = """
(() => {
  try {
    localStorage.setItem('mongeul_hint', '1');
    if (localStorage.getItem('mongeul_test_seeded')) return;
    localStorage.setItem('mongeul_test_seeded', '1');
    localStorage.removeItem('mongeul_gift_v16_500');
    const st = %s;
    const now = Date.now();
    for (const k of Object.keys(st.pets)) { st.pets[k].t = now; st.pets[k].born = now - 86400000*3; }
    st.lastSeen = now - 30000; st.first = now - 86400000*4;  // 20분 미만 자리비움 → 복귀 보너스 없이 순수 상태만 확인
    localStorage.setItem('mongeul_v1', JSON.stringify(st));
  } catch (e) {}
})();
"""


def js_syntax_check():
    html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    blocks = re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S)
    import quickjs
    ctx = quickjs.Context()
    for i, b in enumerate(blocks):
        try:
            ctx.eval('(function(){\n' + b + '\n})')
        except Exception as e:
            fail.append('JS 문법 오류(script %d): %s' % (i, e))
    return len(blocks)


def sw_check():
    sw = open(os.path.join(ROOT, 'sw.js'), encoding='utf-8').read()
    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    if "mongeul-v16" not in sw:
        fail.append('sw.js 캐시 버전이 mongeul-v16가 아님')
    if 'mongeul-v15' in sw:
        fail.append('sw.js에 mongeul-v15가 남아 있음')
    if '(v16)' not in idx:
        fail.append('설정 화면 (v16) 표기 없음')
    if "mongeul_gift_v16_500" not in idx:
        fail.append('index.html에 지급 플래그 키 없음')


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve(root):
    h = functools.partial(Quiet, directory=root)
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), h)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def snap(pg):
    return pg.evaluate("""() => {
      const t = document.querySelector('#toast');
      const raw = JSON.parse(localStorage.getItem('mongeul_v1') || 'null');
      return {
        cookies: MP.state().cookies, S_cookies: MP.S.cookies,
        chip: document.querySelector('#cookies').textContent,
        hearts: MP.S.hearts, cur: MP.S.cur,
        pets: Object.fromEntries(Object.keys(MP.S.pets).map(k => [k, {name: MP.S.pets[k].name, lv: MP.S.pets[k].lv, bond: MP.S.pets[k].bond, xp: MP.S.pets[k].xp}])),
        decor: MP.S.decor,
        toast: t ? t.textContent : '', toastOn: t ? t.classList.contains('on') : false,
        flag: localStorage.getItem('mongeul_gift_v16_500'),
        saved: raw ? {cookies: raw.cookies, pets: Object.keys(raw.pets || {}), lv: raw.pets && raw.pets.mong && raw.pets.mong.lv} : null,
        diag: MP.state().diag,
        hint: localStorage.getItem('mongeul_hint'),
      };
    }""")


def main():
    nblocks = js_syntax_check()
    sw_check()
    print('JS 문법 검사: inline script %d개 컴파일 OK' % nblocks)

    srv, port = serve(ROOT)
    url = 'http://127.0.0.1:%d/index.html' % port
    logs = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        ua = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'

        # ---------- ①② 기존 사용자 ----------
        ctx = b.new_context(viewport={'width': VW, 'height': VH}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=ua)
        ctx.add_init_script(SEED_JS % json.dumps(SEED))
        pg = ctx.new_page()
        pg.on('console', lambda m: logs.append('[%s] %s' % (m.type, m.text)) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))
        pg.goto(url, wait_until='load')
        pg.wait_for_timeout(850)
        s1 = snap(pg)
        pg.screenshot(path=os.path.join(OUT, '01-gift-toast.png'))
        notes.append(('첫 로드', s1))
        print('① 첫 로드: cookies=%s chip=%s toast="%s"(%s) flag=%s saved=%s' % (
            s1['cookies'], s1['chip'], s1['toast'], s1['toastOn'], bool(s1['flag']), s1['saved']))
        if s1['cookies'] != 620 or s1['S_cookies'] != 620 or s1['chip'] != '620':
            fail.append('① 첫 로드 쿠키가 620이 아님: %s' % s1['cookies'])
        if not s1['toastOn'] or '쿠키 500개 선물' not in s1['toast']:
            fail.append('① 선물 토스트가 안 보임: "%s" (on=%s)' % (s1['toast'], s1['toastOn']))
        if not s1['flag']:
            fail.append('① 지급 플래그가 기록되지 않음')
        if s1['saved']['cookies'] != 620 or sorted(s1['saved']['pets']) != ['goldi', 'mong'] or s1['saved']['lv'] != 3:
            fail.append('① 저장 상태가 이상함: %s' % s1['saved'])
        if s1['hearts'] != 7 or set(s1['pets']) != {'mong', 'goldi'} or s1['pets']['mong']['lv'] != 3 or s1['pets']['mong']['bond'] != 25 or s1['pets']['goldi']['xp'] != 10:
            fail.append('① 기존 펫·하트가 보존되지 않음: %s' % s1['pets'])
        if s1['decor']['wall'] != 'peach' or s1['decor']['ownW'] != ['peach', 'pink'] or s1['decor']['props'] != ['plant'] or s1['cur'] != 'mong':
            fail.append('① 방 설정·현재 펫이 보존되지 않음: %s / %s' % (s1['decor'], s1['cur']))
        if s1['diag']:
            fail.append('① diag 오류: %s' % s1['diag'])
        flag1 = s1['flag']

        pg.wait_for_timeout(1200)  # 토스트 사라짐 확인
        s1b = snap(pg)
        if s1b['toastOn'] and '쿠키 500개 선물' in s1b['toast']:
            fail.append('① 선물 토스트가 1.9초 뒤에도 남아 있음')

        pg.reload(wait_until='load')
        pg.wait_for_timeout(900)
        s2 = snap(pg)
        notes.append(('재로드', s2))
        print('② 재로드: cookies=%s chip=%s toast="%s"(%s) flag=%s saved=%s' % (
            s2['cookies'], s2['chip'], s2['toast'], s2['toastOn'], bool(s2['flag']), s2['saved']))
        if s2['cookies'] != 620 or s2['chip'] != '620':
            fail.append('② 재로드에서 중복 지급 또는 값 변동: %s' % s2['cookies'])
        if '쿠키 500개 선물' in s2['toast']:
            fail.append('② 재로드에서 선물 토스트가 다시 뜸: %s' % s2['toast'])
        if s2['flag'] != flag1:
            fail.append('② 지급 플래그가 바뀜: %s → %s' % (flag1, s2['flag']))
        if s2['hearts'] != 7 or set(s2['pets']) != {'mong', 'goldi'} or s2['pets']['mong']['lv'] != 3:
            fail.append('② 재로드 후 상태 손상: %s' % s2['pets'])
        if s2['diag']:
            fail.append('② diag 오류: %s' % s2['diag'])

        pg.reload(wait_until='load')
        pg.wait_for_timeout(700)
        s3 = snap(pg)
        print('② 세 번째 로드: cookies=%s' % s3['cookies'])
        if s3['cookies'] != 620:
            fail.append('② 세 번째 로드에서 값 변동: %s' % s3['cookies'])
        pg.screenshot(path=os.path.join(OUT, '02-after-reload.png'))

        # 설정 화면 (v16) 표기
        pg.evaluate("()=>{ MP.openSettings(); }")
        pg.wait_for_timeout(500)
        vtxt = pg.evaluate("()=>document.querySelector('#sheet') ? document.querySelector('#sheet').innerText : ''")
        if '(v16)' not in vtxt:
            fail.append('설정 화면에 (v16) 표기가 안 보임')
        else:
            print('설정 화면 (v16) 표기 확인')
        pg.screenshot(path=os.path.join(OUT, '03-settings-v16.png'))
        ctx.close()

        # ---------- ③ 신규 사용자 ----------
        ctx2 = b.new_context(viewport={'width': VW, 'height': VH}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=ua)
        ctx2.add_init_script("try{localStorage.setItem('mongeul_hint','1');}catch(e){}")
        pg2 = ctx2.new_page()
        pg2.on('console', lambda m: logs.append('[new %s] %s' % (m.type, m.text)) if m.type == 'error' else None)
        pg2.on('pageerror', lambda e: logs.append('[new pageerror] %s' % e))
        pg2.goto(url, wait_until='load')
        pg2.wait_for_timeout(700)
        n0 = pg2.evaluate("()=>({cookies:MP.S.cookies, cur:MP.S.cur, flag:localStorage.getItem('mongeul_gift_v16_500'), toast:document.querySelector('#toast').textContent, on:document.querySelector('#toast').classList.contains('on')})")
        print('③ 신규 첫 로드: %s' % n0)
        if n0['cookies'] != 30 or n0['cur'] is not None:
            fail.append('③ 신규 사용자 초기 상태가 다름: %s' % n0)
        if '쿠키 500개 선물' in n0['toast'] and n0['on']:
            fail.append('③ 신규 사용자에게 선물 토스트가 뜸')
        pg2.evaluate("()=>{ const b=document.querySelector('#sheet .card .pill[data-id]'); if(b) b.click(); }")
        pg2.wait_for_timeout(900)
        n1 = pg2.evaluate("()=>MP.S.cookies")
        pg2.reload(wait_until='load')
        pg2.wait_for_timeout(800)
        n2 = pg2.evaluate("()=>MP.S.cookies")
        print('③ 신규 스타터 선택 후 쿠키=%s → 재방문 쿠키=%s' % (n1, n2))
        if n1 != 30 or n2 != 30:
            fail.append('③ 신규 사용자에게 500 지급이 새어 나감: %s → %s' % (n1, n2))
        ctx2.close()
        b.close()
    srv.shutdown()

    if logs:
        fail.append('콘솔 에러 %d건: %s' % (len(logs), logs[:4]))

    report = {
        'generated': datetime.now().isoformat(timespec='seconds'),
        'url': url,
        'consoleErrors': logs,
        'steps': {k: v for k, v in notes},
        'fail': fail,
    }
    json.dump(report, open(os.path.join(OUT, 'report.json'), 'w'), ensure_ascii=False, indent=1)
    print('\n===== 결과 =====')
    if fail:
        print('실패 %d건' % len(fail))
        for f in fail:
            print(' -', f)
        sys.exit(1)
    print('PASS: v16 +500쿠키 1회 지급(120→620) · 재로드 중복 없음 · 기존 상태 보존 · 신규 미지급 · 콘솔 에러 0건')


if __name__ == '__main__':
    main()
