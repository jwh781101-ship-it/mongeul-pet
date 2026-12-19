#!/usr/bin/env python3
"""몽글펫 v23 QA — 헬로펫 2차 7종(보스턴·닥스·허스키·치와와·앙고라·먼치킨·랙돌) 추가 검증.

① 정적: JS 문법 · sw.js mongeul-v23(+신규 i5·glass 7장 precache) · (v23) 표기 · PET_BASE_H 78
   · 기존 18종 sizeScale 불변 · 신규 7종 이름/가격(90~150)/sizeScale · v16 500쿠키 1회 지급 유지 · v22 해금 유지
   · THUMB_DIM 25종 = i5 실제 크기 · 25종 4×6 시트 · glass 25장(1024×1024 RGBA) · 자동 해금 v23 플래그/토스트 코드
①-b 자동 해금(로컬 390×844): v22 저장(18종 보유·쿠키 보존) → 신규 7종 해금 25/25·쿠키 불변·기존 펫 보존·토스트 1회·재로드 중복 없음
   · v22 이전 저장(1종·쿠키 120) → v22(18종·5,000) 다음 v23(25종) 연속 적용 · 새 기기 → 첫 친구 선택 뒤 다음 로드 25종
② 시트 실측: 25종 24컷 비어있지 않음 · 신규 7종 0·1·2·5행 방향(머리−발, + = 오른쪽) · 4행/3행 c0 정면 · 투명 배경
③ 로컬 390×844: 25종 petH · 신규 7종 8방향 링 · 걷기 →/← 연속 프레임(좌우 번갈기 없음)
   · 방 안 크기(신규 7종 + 폴디·삐약·골디) · 신규 7종 유리 부비부비 로드·발동 · 친구들 탭 25종 썸네일 · 콘솔 에러 0
④ 산출물: 01-new7-roster-compare.png · 03-new7-room-scale.png · 05-new7-walk-check.png (+ qa_local/*.png)

사용: python3 tools/qa_v23.py [out_dir]
"""
import base64, functools, http.server, io, json, os, re, socketserver, sys, threading
from datetime import datetime

SYSROOT = '/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = SYSROOT + ':' + os.environ.get('LD_LIBRARY_PATH', '')

from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARGS = [a for a in sys.argv[1:] if not a.startswith('--')]
OUT = os.path.abspath(ARGS[0] if ARGS else '/workspace/downloads/mongeul-v23-20261220')
LOCAL = os.path.join(OUT, 'qa_local')
os.makedirs(LOCAL, exist_ok=True)
VW, VH = 390, 844
OLD = ['cloud', 'cheese', 'bori', 'mong', 'mochi', 'pong', 'lulu', 'hodu', 'byeol', 'goldi', 'foldi', 'ppiyak',
       'maltese', 'shiba', 'corgi', 'rusblue', 'siamese', 'pigcat']
NEW = ['boston', 'dachshund', 'husky', 'chihuahua', 'angora', 'munchkin', 'ragdoll']
IDS = OLD + NEW
TOAST_V22 = '🎁 모든 친구 25종을 바로 만나볼 수 있어요!'   # v22 블록은 ALL_PET_IDS.length를 쓰므로 v23 시대에는 25종으로 뜬다
TOAST_V23 = '🎁 새 친구 7종이 모두 찾아왔어요! (총 25종)'
TOAST_V16 = '🎁 쿠키 500개 선물이 도착했어요!'
FLAG_V22 = 'mongeul_unlock_all_v22'
FLAG_V23 = 'mongeul_unlock_all_v23'
FONT_KR = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf'
FONT_B = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Bold.ttf'
fail, notes = [], []
EXPECT_SCALE = {'cloud': 1.0, 'cheese': 1.0, 'bori': 1.12, 'mong': 1.03, 'mochi': 0.97, 'pong': 0.90,
                'lulu': 1.0, 'hodu': 0.912, 'byeol': 1.0, 'goldi': 1.35, 'foldi': 0.98, 'ppiyak': 0.58,
                'maltese': 0.95, 'shiba': 1.12, 'corgi': 1.04, 'rusblue': 1.00, 'siamese': 1.00, 'pigcat': 1.08,
                'boston': 0.98, 'dachshund': 0.96, 'husky': 1.32, 'chihuahua': 0.86, 'angora': 1.00, 'munchkin': 0.90, 'ragdoll': 1.02}
EXPECT_NAME = {'boston': '보스턴', 'dachshund': '닥스', 'husky': '허스키', 'chihuahua': '치와와',
               'angora': '앙고라', 'munchkin': '먼치킨', 'ragdoll': '랙돌'}
EXPECT_PRICE = {'boston': 100, 'dachshund': 100, 'husky': 150, 'chihuahua': 90, 'angora': 120, 'munchkin': 110, 'ragdoll': 140}
EXPECT_KIND = {'boston': '강아지', 'dachshund': '강아지', 'husky': '강아지', 'chihuahua': '강아지',
               'angora': '고양이', 'munchkin': '고양이', 'ragdoll': '고양이'}
LEGACY18 = OLD[:18]
PET_H = 78
# v19·v20에서 보존해야 하는 기존 18종 유리 부비부비 — 기존 파일은 커밋 비교로 확인
LEGACY_GLASS_IDS = OLD


def font(sz, bold=False):
    fp = FONT_B if bold and os.path.exists(FONT_B) else FONT_KR
    return ImageFont.truetype(fp, sz) if os.path.exists(fp) else ImageFont.load_default()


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
    if "const C = 'mongeul-v23';" not in sw:
        fail.append('sw.js 캐시 버전이 mongeul-v23이 아님')
    for old in ('mongeul-v15', 'mongeul-v16', 'mongeul-v17', 'mongeul-v18', 'mongeul-v19', 'mongeul-v20', 'mongeul-v21', 'mongeul-v22'):
        if old in sw:
            fail.append('sw.js에 %s가 남아 있음' % old)
    for pid in IDS:
        if "./glass_%s.png" % pid not in sw:
            fail.append('sw.js precache에 glass_%s.png 없음' % pid)
        if pid in NEW and "./i5_%s.png" % pid not in sw:
            fail.append('sw.js precache에 i5_%s.png 없음' % pid)
    if '(v23)' not in html:
        fail.append('설정 화면 (v23) 표기 없음')
    if "기록은 이 기기 안에만 저장돼요. (v22)" in html:
        fail.append('설정 화면 표기가 아직 (v22)')
    for key in ('mongeul_gift_v16_500', 'v16Gift', '쿠키 500개 선물'):
        if key not in html:
            fail.append('v16 쿠키 선물 코드가 사라짐: %s' % key)
    for key in ('const ALL_PET_IDS = PET_IDS.slice();', "localStorage.getItem('mongeul_unlock_all_v22')",
                "localStorage.setItem('mongeul_unlock_all_v22', '1')", 'v22Unlock', 'S.cookies = Math.max(Number(S.cookies)||0, 5000);',
                '🎁 모든 친구 ${ALL_PET_IDS.length}종을 바로 만나볼 수 있어요!'):
        if key not in html:
            fail.append('v22 해금 코드 누락: %s' % key)
    for key in ("localStorage.getItem('mongeul_unlock_all_v23')", "localStorage.setItem('mongeul_unlock_all_v23', '1')",
                'let v23Unlock = false;', 'if(v23Unlock)', '🎁 새 친구 7종이 모두 찾아왔어요! (총 ${ALL_PET_IDS.length}종)'):
        if key not in html:
            fail.append('v23 자동 해금 코드 누락: %s' % key)
    if 'let v23Unlock' in html:
        v23_block = html.split('let v23Unlock', 1)[1].split('let saveT', 1)[0]
        if 'cookies' in v23_block:
            fail.append('v23 해금 블록에서 쿠키를 건드리면 안 됨(잔액 보존)')
        if 'v22Unlock' in v23_block:
            fail.append('v23 해금 블록이 v22 플래그를 건드리면 안 됨')
        if 'hadSave' not in v23_block or 'ALL_PET_IDS' not in v23_block:
            fail.append('v23 해금 블록에 hadSave/ALL_PET_IDS 조건 누락')
    for key in ('chickIdleTick', 'chickWaddleTilt', 'chickIdleCol', 'chickBeep', "picks:['삐약! 높아!'"):
        if key not in html:
            fail.append('v20 삐약 전용 코드 누락: %s' % key)
    if 'const PET_BASE_H = 78;' not in html:
        fail.append('PET_BASE_H 78 아님')
    if 'const BASE_SCALE = PET_BASE_H/108;' not in html:
        fail.append('BASE_SCALE 변경됨')
    m_pets = re.search(r'const PETS = \{(.*?)\n\};', html, re.S)
    n_pets = len(re.findall(r"^  [a-z]+:\{name:'", m_pets.group(1), re.M)) if m_pets else 0
    if n_pets != 25:
        fail.append('PETS 항목 수 %d (기대 25)' % n_pets)
    for pid, want in EXPECT_SCALE.items():
        mm = re.search(r"%s:\{name:'([^']+)',kind:'([^']+)',price:(\d+),toy:'([^']+)',accent:'#[0-9a-f]+',sizeScale:([0-9.]+),desc:'([^']+)'" % pid, html)
        if not mm:
            fail.append('%s PETS 항목을 못 찾음' % pid); continue
        if abs(float(mm.group(5)) - want) > 1e-6:
            fail.append('%s sizeScale %s (기대 %s)' % (pid, mm.group(5), want))
        if pid in NEW:
            if mm.group(1) != EXPECT_NAME[pid]:
                fail.append('%s 이름 %s (기대 %s)' % (pid, mm.group(1), EXPECT_NAME[pid]))
            if mm.group(2) != EXPECT_KIND[pid]:
                fail.append('%s 종류 %s (기대 %s)' % (pid, mm.group(2), EXPECT_KIND[pid]))
            if int(mm.group(3)) != EXPECT_PRICE[pid]:
                fail.append('%s 가격 %s (기대 %s)' % (pid, mm.group(3), EXPECT_PRICE[pid]))
            if not (90 <= int(mm.group(3)) <= 150):
                fail.append('%s 가격 %s 이 90~150 범위 밖' % (pid, mm.group(3)))
    if "ppiyak:{name:'삐약',kind:'병아리',price:70" not in html:
        fail.append('삐약 이름/가격(70) 설정 변경됨')
    meta = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))
    for pid in IDS:
        if pid not in meta:
            fail.append('spr.json에 %s 없음' % pid); continue
        S = meta[pid]
        sheet = Image.open(os.path.join(ROOT, 'spr_%s.png' % pid)).convert('RGBA')
        if sheet.size != (S['cw'] * 4, S['ch'] * 6):
            fail.append('spr_%s.png 크기 %s (4×6 격자 아님 %s)' % (pid, sheet.size, (S['cw'] * 4, S['ch'] * 6)))
        i5 = Image.open(os.path.join(ROOT, 'i5_%s.png' % pid)).convert('RGBA')
        m = re.search(r"%s:\[(\d+),(\d+)\]" % pid, html)
        if not m or (int(m.group(1)), int(m.group(2))) != i5.size:
            fail.append('THUMB_DIM.%s %s ≠ i5_%s.png %s' % (pid, m.groups() if m else None, pid, i5.size))
        gi = Image.open(os.path.join(ROOT, 'glass_%s.png' % pid))
        if gi.size != (1024, 1024) or gi.mode not in ('RGBA', 'P'):
            fail.append('glass_%s.png %s %s (1024×1024 RGBA/팔레트 투명 기대)' % (pid, gi.size, gi.mode))
        if gi.convert('RGBA').split()[3].getbbox() is None:
            fail.append('glass_%s.png 가 비어 있음' % pid)
    for pid in NEW:
        for f in ('%s_sheet.png' % pid, '%s_down.png' % pid):
            if not os.path.exists(os.path.join(ROOT, 'art_src_v15', f)):
                fail.append('art_src_v15/%s 없음' % f)
    return meta


# ------------------------------------------------------------------ ② sheet measurements
def face_side(pid, S, r, c):
    """얼굴이 보이는 행(0·2·5)의 방향: 실루엣 안쪽의 짙은 얼굴 특징(눈·코·입) 무게중심 x − 몸통 중심 x (+ = 오른쪽)."""
    from scipy import ndimage
    im = Image.open(os.path.join(ROOT, 'spr_%s.png' % pid)).convert('RGBA')
    cw, ch = S['cw'], S['ch']
    cell = np.asarray(im).astype(int)[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
    al = cell[:, :, 3] > 40
    ys, xs = np.where(al)
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    h, w = y1 - y0, x1 - x0
    dark = (cell[:, :, :3].max(axis=2) < 105) & al
    lab, n = ndimage.label(dark)
    comps = []
    for k in range(1, n + 1):
        yy, xx = np.where(lab == k)
        if len(yy) < 25 or len(yy) > 1200:
            continue
        if yy.min() <= y0 + 1 or yy.max() >= y1 - 1 or xx.min() <= x0 + 1 or xx.max() >= x1 - 1:
            continue
        if yy.mean() > y0 + h * 0.62:
            continue
        comps.append((xx.mean(), len(yy)))
    if not comps:
        return None
    tw = sum(s for _, s in comps)
    cx = sum(x * s for x, s in comps) / tw
    return round(float((cx - (x0 + x1) / 2.0) / w), 3)


def front_metric(pid, S, r, c):
    """정면 판정: 머리(위 36%) 중심 x − 몸 전체 실루엣 중심 x. 0에 가까우면 정면(좌우 치우침 없음).
    (v23: 털 많은 고양이는 꼬리가 아래 한쪽으로 뻗어 무게중심이 쏠려서 머리 vs 전체로 판정한다.)"""
    im = Image.open(os.path.join(ROOT, 'spr_%s.png' % pid)).convert('RGBA')
    cw, ch = S['cw'], S['ch']
    cell = np.asarray(im).astype(int)[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
    al = cell[:, :, 3] > 40
    ys, xs = np.where(al)
    h = ys.max() - ys.min()
    top = xs[ys < ys.min() + h * 0.36]
    return round(float((top.mean() - xs.mean()) / cw), 3)


def sheet_metrics(pid, S):
    im = Image.open(os.path.join(ROOT, 'spr_%s.png' % pid)).convert('RGBA')
    a = np.asarray(im)
    cw, ch = S['cw'], S['ch']
    out = {}
    for r in range(6):
        row = []
        for c in range(4):
            cell = a[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
            al = cell[:, :, 3] > 40
            ys, xs = np.where(al)
            if len(xs) < 500:
                row.append(None); continue
            h = ys.max() - ys.min()
            top = ys < ys.min() + h * 0.36
            bot = ys > ys.max() - h * 0.22
            corners = [cell[0, 0, 3], cell[0, -1, 3], cell[-1, 0, 3], cell[-1, -1, 3]]
            row.append({'dir': round(float(xs[top].mean() - xs[bot].mean()) / cw, 3),
                        'fill': round(float(al.sum()) / (cw * ch), 3),
                        'bbox_h': int(h), 'corner_a': int(max(corners)),
                        'opaque_white': round(float((al & (cell[:, :, :3].min(axis=2) >= 250)).sum()) / al.sum(), 3)})
        out[r] = row
    return out, im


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


PROBE_JS = """async () => {
  MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010);
  await new Promise(r=>setTimeout(r,350));
  const dirs=[['→',0,0,200,0],['↘',45,1,140,140],['↓',90,2,0,160],['↙',135,3,-140,140],['←',180,4,-200,0],['↖',225,5,-140,-140],['↑',270,6,0,-170],['↗',315,7,140,-140]];
  const out={};
  for(const [nm,deg,slot,dx,dy] of dirs){
    MP.stopAll(); MP.teleport(560,1010); MP.setAngle(deg*Math.PI/180);
    MP.goTo(560+dx,1010+dy,150);
    await new Promise(r=>setTimeout(r,560));
    const frames=await MP.probe(460,60);
    const an=MP.animState();
    out[nm]={row:an.row,col:an.col,mirror:!!an.mirror,rows:[...new Set(frames.map(f=>f.row))],
             cols:frames.map(f=>f.col), cute:frames.some(f=>f.row===3&&f.col>0)};
  }
  MP.stopAll(); MP.teleport(560,1010); await new Promise(r=>setTimeout(r,450));
  const idle=MP.animState();
  const idleUrl=document.querySelector('#petcv').toDataURL('image/png');
  MP.showCute(900); await new Promise(r=>setTimeout(r,320));
  const cute=MP.animState();
  const cuteUrl=document.querySelector('#petcv').toDataURL('image/png');
  MP.stopCute(); await new Promise(r=>setTimeout(r,200));
  MP.toggleSleep(); await new Promise(r=>setTimeout(r,320));
  const sleep=MP.animState();
  const sleepUrl=document.querySelector('#petcv').toDataURL('image/png');
  MP.toggleSleep(); await new Promise(r=>setTimeout(r,200));
  return {dirs:out, idle, cute, sleep, idleUrl, cuteUrl, sleepUrl, canvasUrlLen:idleUrl.length, diag:MP.state().diag};
}"""

CAPTURE_WALK_JS = """async ({dx,dy,deg,n,step}) => {
  MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010);
  MP.setAngle(deg);
  await new Promise(r=>setTimeout(r,150));
  MP.goTo(560+dx,1010+dy,150);
  const out=[];
  for(let i=0;i<n;i++){
    await new Promise(r=>setTimeout(r, step));
    const a=MP.animState(); const st=MP.state();
    out.push({url:document.querySelector('#petcv').toDataURL('image/png'), row:a.row, col:a.col, mirror:!!a.mirror,
              ring:st.ring, sc:st.sizeScale, px:Math.round(st.px), py:Math.round(st.py)});
  }
  MP.stopAll();
  return out;
}"""

RING_EXPECT = {'→': (0, False), '↘': (5, False), '↓': (4, False), '↙': (5, True),
               '←': (0, True), '↖': (1, True), '↑': (1, False), '↗': (1, False)}

SEED = {
    'v': 3, 'cookies': 2000, 'hearts': 7, 'cur': 'mong',
    'pets': {'mong': {'id': 'mong', 'name': '몽실', 'hunger': 70, 'fun': 80, 'energy': 90, 'xp': 35, 'lv': 3,
                      'sleeping': False, 't': 0, 'bond': 25, 'born': 0, 'stage': 0}},
    'decor': {'wall': 'peach', 'floor': 'wood', 'props': ['plant'], 'ownW': ['peach', 'pink'], 'ownF': ['wood'], 'ownP': ['plant']},
    'att': {'last': '', 'streak': 2, 'total': 5},
    'daily': {'date': '', 'c': {}}, 'missions': {'date': '', 'list': [], 'claim': {}, 'bonus': False, 'notified': ''},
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
    st.lastSeen = now - 30000; st.first = now - 86400000*4;
    localStorage.setItem('mongeul_v1', JSON.stringify(st));
  } catch (e) {}
})();
""" % json.dumps(SEED)


def hide_overlays(pg):
    pg.evaluate("""()=>{ const t=document.querySelector('#toast'); if(t) t.classList.remove('on');
      const b=document.querySelector('#bubble'); if(b) b.classList.remove('on');
      const p=document.querySelector('#petwrap'); if(p) p.style.visibility='visible'; }""")


# ------------------------------------------------------------------ v23 자동 해금 검증 helpers
def pet_rec(id, name, lv=1, xp=0, bond=0, hunger=80, fun=80, energy=90):
    return {'id': id, 'name': name, 'hunger': hunger, 'fun': fun, 'energy': energy, 'xp': xp, 'lv': lv,
            'sleeping': False, 't': 0, 'bond': bond, 'born': 0, 'stage': 0}


def make_seed(pets, cookies, v16_flag=True, v22_flag=True):
    st = {
        'v': 3, 'cookies': cookies, 'hearts': 7, 'cur': next(iter(pets)), 'pets': pets,
        'decor': {'wall': 'peach', 'floor': 'wood', 'props': ['plant'], 'ownW': ['peach', 'pink'], 'ownF': ['wood'], 'ownP': ['plant']},
        'att': {'last': '', 'streak': 2, 'total': 5},
        'daily': {'date': '', 'c': {}}, 'missions': {'date': '', 'list': [], 'claim': {}, 'bonus': False, 'notified': ''},
        'stats': {'treasures': 3, 'best': 0, 'throws': 0, 'strokes': 0, 'plays': 0, 'feeds': 0, 'days': 4, 'games': 0},
        'sound': False, 'lastSeen': 0, 'first': 0, 'installed': False,
    }
    sets = []
    sets.append("localStorage.setItem('mongeul_gift_v16_500', '1700000000000');" if v16_flag else "localStorage.removeItem('mongeul_gift_v16_500');")
    if v22_flag:
        sets.append("localStorage.setItem('mongeul_unlock_all_v22', '1');")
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
""" % ('\n    '.join(sets), json.dumps(st, ensure_ascii=False))


def collect_toasts(pg, ms):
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
    ctx = b.new_context(viewport={'width': VW, 'height': VH}, device_scale_factor=2, is_mobile=True, has_touch=True,
                        user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
    if init_js:
        ctx.add_init_script(init_js)
    return ctx


def friends_info(pg):
    return pg.evaluate("""()=>{ const cards=[...document.querySelectorAll('#sheet .card')];
        const imgs=[...document.querySelectorAll('#sheet .card img[data-pid]')];
        return {n:cards.length, broken:imgs.filter(i=>!i.complete||!i.naturalWidth).map(i=>i.dataset.pid),
          sub:(document.querySelector('#sheet .sub')||{}).textContent||'',
          cards:cards.map(cd=>({t:(cd.querySelector('.t')?.textContent||'').trim(),
            pill:(cd.querySelector('.pill')?.textContent||'').trim(), locked:cd.classList.contains('locked'),
            gray:cd.querySelector('.pill').classList.contains('gray'), id:cd.querySelector('.pill').dataset.id})) }; }""")


def run_unlock_tests(b, url):
    """v23 자동 해금: A(v22 저장 기기) · B(v22 이전 저장 기기) · C(새 기기)."""
    rep = {}
    all_name = {pid: (EXPECT_NAME.get(pid) or re.search(r"%s:\{name:'([^']+)'" % pid, open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()).group(1)) for pid in IDS}

    def snap(pg):
        return pg.evaluate("""()=>{ const S=MP.S; const q=id=>S.pets[id]; const p=id=>q(id)?{name:q(id).name,lv:q(id).lv,xp:q(id).xp,bond:q(id).bond,hunger:Math.round(q(id).hunger)}:null;
            return {pets:Object.keys(S.pets).length, ids:Object.keys(S.pets), cookies:S.cookies, cur:S.cur,
              f16:localStorage.getItem('mongeul_gift_v16_500'), f22:localStorage.getItem('mongeul_unlock_all_v22'), f23:localStorage.getItem('mongeul_unlock_all_v23'),
              mong:p('mong'), byeol:p('byeol'), pigcat:p('pigcat'), boston:p('boston'), husky:p('husky'), ragdoll:p('ragdoll'),
              decor:S.decor, treasures:S.stats.treasures, diag:MP.state().diag }; }""")

    # ---- A: v22까지 적용된 기기 (18종 보유, 쿠키 3,200원 그대로, 기존 펫 레벨/호감도 보존)
    logs = []
    pets = {}
    pets['mong'] = pet_rec('mong', '몽실', lv=3, xp=35, bond=25, hunger=70)
    for pid in LEGACY18:
        if pid not in pets:
            pets[pid] = pet_rec(pid, all_name[pid])
    pets['byeol'] = pet_rec('byeol', '별이', lv=2, xp=12, bond=8)
    pets['pigcat'] = pet_rec('pigcat', '돼냥이', lv=4, xp=80, bond=40)
    ctx = new_ctx(b, make_seed(pets, 3200, v16_flag=True, v22_flag=True))
    pg = ctx.new_page()
    pg.on('console', lambda m: logs.append('[%s] %s' % (m.type, m.text)) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))
    pg.goto(url, wait_until='load')
    ta = collect_toasts(pg, 3600)
    sa = snap(pg)
    rep['A'] = {'toasts': ta, 'after': sa}
    if sa['pets'] != 25 or sorted(sa['ids']) != sorted(IDS):
        fail.append('A: 25종 전부 보유 아님: %s' % sorted(set(IDS) - set(sa['ids'])))
    if sa['cookies'] != 3200:
        fail.append('A: 쿠키 잔액이 보존되지 않음: %s (기대 3200)' % sa['cookies'])
    if sa['f23'] != '1' or sa['f22'] != '1' or not sa['f16']:
        fail.append('A: 플래그 이상 f16=%s f22=%s f23=%s' % (sa['f16'], sa['f22'], sa['f23']))
    if sa['cur'] != 'mong':
        fail.append('A: cur %s (기대 mong)' % sa['cur'])
    if (sa['mong']['name'], sa['mong']['lv'], sa['mong']['xp'], sa['mong']['bond']) != ('몽실', 3, 35, 25) or sa['mong']['hunger'] < 65:
        fail.append('A: 기존 몽실 보존 이상: %s' % sa['mong'])
    if (sa['byeol']['lv'], sa['byeol']['xp'], sa['byeol']['bond']) != (2, 12, 8) or (sa['pigcat']['lv'], sa['pigcat']['xp'], sa['pigcat']['bond']) != (4, 80, 40):
        fail.append('A: 기존 별이/돼냥이 보존 이상: %s %s' % (sa['byeol'], sa['pigcat']))
    if any(sa[k] is None or sa[k]['lv'] != 1 or sa[k]['bond'] != 0 for k in ('boston', 'husky', 'ragdoll')):
        fail.append('A: 신규 7종 초기 상태 이상: %s %s %s' % (sa['boston'], sa['husky'], sa['ragdoll']))
    if sa['decor']['props'] != ['plant'] or sa['treasures'] != 3:
        fail.append('A: 방/기록 보존 이상')
    if ta.count(TOAST_V23) != 1:
        fail.append('A: v23 해금 토스트 1회 아님: %s' % ta)
    if TOAST_V22 in ta or TOAST_V16 in ta:
        fail.append('A: 이미 받은 v16/v22 토스트가 다시 떴음: %s' % ta)
    if sa['diag']:
        fail.append('A: diag %s' % sa['diag'])
    print('A v22 기기 로드:', {k: sa[k] for k in ('pets', 'cookies', 'f23', 'cur')}, '· toasts', ta)

    # 친구들 탭 25장 전부 해금 상태
    pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.openAdopt(); }")
    pg.wait_for_timeout(1100)
    fi = friends_info(pg)
    rep['A']['friends'] = {k: fi[k] for k in ('n', 'broken', 'sub')}
    if fi['n'] != 25 or fi['broken']:
        fail.append('A: 친구들 탭 카드/썸네일 이상: n=%s broken=%s' % (fi['n'], fi['broken']))
    if '모은 친구 25/25' not in fi['sub']:
        fail.append('A: 친구들 탭 부제 이상: %s' % fi['sub'])
    for c in fi['cards']:
        want = '함께 있는 중' if c['id'] == 'mong' else '만나러 가기'
        if c['pill'] != want or c['locked'] or c['gray'] or '입양' in c['pill'] or '필요' in c['pill']:
            fail.append('A: 카드 상태 이상 %s: pill=%r locked=%s gray=%s' % (c['id'], c['pill'], c['locked'], c['gray']))
    print('A 친구들 탭:', rep['A']['friends'], '· pill:', sorted(set(c['pill'] for c in fi['cards'])))
    hide_overlays(pg)
    pg.evaluate("()=>{ document.querySelector('#sheet').scrollTop=0; }")
    pg.wait_for_timeout(400)
    pg.screenshot(path=os.path.join(LOCAL, 'friends_top.png'))
    pg.evaluate("()=>{ const s=document.querySelector('#sheet'); const c=document.querySelectorAll('#sheet .card'); s.scrollTop += (c[18].getBoundingClientRect().top - s.getBoundingClientRect().top) - 120; }")
    pg.wait_for_timeout(500)
    hide_overlays(pg)
    pg.screenshot(path=os.path.join(LOCAL, 'friends_bottom.png'))
    pg.evaluate("()=>{ document.querySelector('#sheet').scrollTop=0; }")
    pg.wait_for_timeout(250)

    # 새로 해금된 친구(허스키) 클릭 → 바로 선택, 쿠키 차감 없음
    pg.evaluate("()=>{ const b=document.querySelector('#sheet .card .pill[data-id=\"husky\"]'); b.click(); }")
    pg.wait_for_timeout(650)
    pk = pg.evaluate("()=>({cur:MP.S.cur, cookies:MP.S.cookies})")
    rep['A']['picked'] = pk
    if pk['cur'] != 'husky' or pk['cookies'] != 3200:
        fail.append('A: 허스키 선택 실패/쿠키 변화: %s' % pk)
    hide_overlays(pg)
    pg.wait_for_timeout(300)
    pg.screenshot(path=os.path.join(LOCAL, 'room_husky.png'))

    # 재로드: 중복 실행 없음 · 토스트 다시 안 뜸 · 보존 유지
    pg.reload(wait_until='load')
    ta2 = collect_toasts(pg, 3200)
    sa2 = snap(pg)
    rep['A']['reload'] = {'toasts': ta2, 'after': sa2}
    if sa2['pets'] != 25 or sa2['cookies'] != 3200 or sa2['cur'] != 'husky':
        fail.append('A: 재로드 후 상태 이상: %s' % {k: sa2[k] for k in ('pets', 'cookies', 'cur')})
    if TOAST_V23 in ta2 or TOAST_V22 in ta2 or TOAST_V16 in ta2:
        fail.append('A: 재로드 때 토스트가 다시 떴음: %s' % ta2)
    if (sa2['mong']['lv'], sa2['mong']['xp'], sa2['mong']['bond']) != (3, 35, 25):
        fail.append('A: 재로드 후 기존 친구 보존 이상: %s' % sa2['mong'])
    if sa2['diag']:
        fail.append('A: 재로드 diag %s' % sa2['diag'])
    print('A 재로드:', {k: sa2[k] for k in ('pets', 'cookies', 'cur', 'f23')}, '· toasts', ta2)
    if logs:
        fail.append('A: 콘솔 에러 %d건: %s' % (len(logs), logs[:3]))
    rep['A']['errors'] = logs[:]
    ctx.close()

    # ---- B: v22 이전 기기 (1종·쿠키 120·v16 수령済·v22/v23 플래그 없음) → v22(18종·5000) 다음 v23(25종)
    logs = []
    ctx = new_ctx(b, make_seed({'mong': pet_rec('mong', '몽실', lv=3, xp=35, bond=25, hunger=70)}, 120, v16_flag=True, v22_flag=False))
    pg = ctx.new_page()
    pg.on('console', lambda m: logs.append('[%s] %s' % (m.type, m.text)) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))
    pg.goto(url, wait_until='load')
    tb = collect_toasts(pg, 6200)
    sb = snap(pg)
    rep['B'] = {'toasts': tb, 'after': sb}
    if sb['pets'] != 25 or sorted(sb['ids']) != sorted(IDS):
        fail.append('B: 25종 전부 보유 아님: %s' % sorted(set(IDS) - set(sb['ids'])))
    if sb['cookies'] != 5000:
        fail.append('B: 쿠키 %s (기대 5000 — v22에서 5,000 도달 후 v23은 변동 없음)' % sb['cookies'])
    if sb['f22'] != '1' or sb['f23'] != '1':
        fail.append('B: 플래그 이상 f22=%s f23=%s' % (sb['f22'], sb['f23']))
    if (sb['mong']['lv'], sb['mong']['xp'], sb['mong']['bond']) != (3, 35, 25):
        fail.append('B: 기존 친구 보존 이상: %s' % sb['mong'])
    if TOAST_V22 not in tb or TOAST_V23 not in tb or tb.index(TOAST_V22) > tb.index(TOAST_V23):
        fail.append('B: 토스트 순서(v22→v23) 이상: %s' % tb)
    if tb.count(TOAST_V23) != 1:
        fail.append('B: v23 토스트 1회 아님: %s' % tb)
    if sb['diag']:
        fail.append('B: diag %s' % sb['diag'])
    print('B v22 이전 기기:', {k: sb[k] for k in ('pets', 'cookies', 'f22', 'f23')}, '· toasts', tb)
    pg.reload(wait_until='load')
    tb2 = collect_toasts(pg, 3000)
    sb2 = snap(pg)
    rep['B']['reload'] = {'toasts': tb2, 'after': {k: sb2[k] for k in ('pets', 'cookies', 'f22', 'f23')}}
    if sb2['pets'] != 25 or sb2['cookies'] != 5000 or any(t in tb2 for t in (TOAST_V22, TOAST_V23, TOAST_V16)):
        fail.append('B: 재로드 이상: %s %s' % (rep['B']['reload'], tb2))
    if logs:
        fail.append('B: 콘솔 에러 %d건: %s' % (len(logs), logs[:3]))
    ctx.close()

    # ---- C: 저장 없는 새 기기 → 첫 친구 선택 → 다음 로드에서 25종
    logs = []
    ctx = new_ctx(b, "")
    pg = ctx.new_page()
    pg.on('console', lambda m: logs.append('[%s] %s' % (m.type, m.text)) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))
    pg.goto(url, wait_until='load')
    pg.wait_for_timeout(1400)
    s0 = pg.evaluate("()=>({starter:!!document.querySelector('#sheet.on'), f22:localStorage.getItem('mongeul_unlock_all_v22'), f23:localStorage.getItem('mongeul_unlock_all_v23'), cur:MP.S.cur})")
    pg.evaluate("()=>{ const b=document.querySelector('#sheet .card .pill[data-id]'); b.click(); }")
    pg.wait_for_timeout(1300)
    s1 = pg.evaluate("()=>({pets:Object.keys(MP.S.pets).length, cookies:MP.S.cookies, cur:MP.S.cur, f22:localStorage.getItem('mongeul_unlock_all_v22'), f23:localStorage.getItem('mongeul_unlock_all_v23')})")
    pg.reload(wait_until='load')
    tc = collect_toasts(pg, 6200)
    sc = snap(pg)
    rep['C'] = {'start': s0, 'picked': s1, 'reload': {'toasts': tc, 'pets': sc['pets'], 'cookies': sc['cookies'], 'f22': sc['f22'], 'f23': sc['f23']}}
    if not s0['starter'] or s0['f23'] is not None:
        fail.append('C: 새 기기 시작 상태 이상: %s' % s0)
    if s1['pets'] != 1 or s1['f23'] is not None:
        fail.append('C: 첫 친구 선택 직후 이상: %s' % s1)
    if sc['pets'] != 25 or sc['cookies'] != 5000 or sc['f23'] != '1' or sc['f22'] != '1' or TOAST_V22 not in tc or TOAST_V23 not in tc:
        fail.append('C: 새 기기 다음 로드 해금 이상: %s toasts=%s' % (rep['C']['reload'], tc))
    if sc['diag']:
        fail.append('C: diag %s' % sc['diag'])
    print('C 새 기기:', rep['C'])
    if logs:
        fail.append('C: 콘솔 에러 %d건: %s' % (len(logs), logs[:3]))
    ctx.close()
    return rep


def dir_sign(png_bytes):
    im = Image.open(io.BytesIO(png_bytes)).convert('RGBA')
    a = np.asarray(im.split()[3]) > 40
    h = a.shape[0]
    ty, tx = np.where(a[:int(h * 0.38), :])
    by, bx = np.where(a[int(h * 0.72):, :])
    if len(tx) == 0 or len(bx) == 0:
        return 0.0
    return float((tx.mean() - bx.mean()) / im.width)


# v23: 꼬리 털이 크고 높은 장모 고양이(앙고라·랙돌)는 꼬리가 실루엣 위쪽 무게중심을 왼쪽으로 당겨
# 실루엣(머리−발) 부호가 약해진다. 이 두 종은 얼굴 특징(파란 눈동자 → 없으면 짙은 눈·코)의 x 무게중심−박스 중심으로 방향을 판정한다.
SIGN_MODE = {'angora': 'face', 'ragdoll': 'face'}
WALK_WIN = (3, 15)   # CAPTURE n=16 중 처음 3프레임(턴·크로스페이드) 이후의 정착 프레임 12장


def face_sign(png_bytes):
    from scipy import ndimage
    im = Image.open(io.BytesIO(png_bytes)).convert('RGBA')
    a = np.asarray(im).astype(int)
    al = a[:, :, 3] > 40
    ys, xs = np.where(al)
    if len(xs) == 0:
        return 0.0
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    h, w = y1 - y0, x1 - x0
    rgb = a[:, :, :3]
    R, G, B = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    def centroid(mask, min_a, max_a):
        lab, n = ndimage.label(mask)
        cs = []
        for k in range(1, n + 1):
            yy, xx = np.where(lab == k)
            if len(yy) < min_a or len(yy) > max_a:
                continue
            if yy.mean() > y0 + h * 0.62:
                continue
            cs.append((xx.mean(), len(yy)))
        if not cs:
            return None
        tw = sum(s for _, s in cs)
        return sum(x * s for x, s in cs) / tw
    cx = centroid((B > R + 25) & (B > 118) & (G > 70) & al, 8, 600)   # 파란 눈동자
    if cx is None:
        cx = centroid((rgb.max(axis=2) < 105) & al, 12, 1500)          # 짙은 눈·코·입
    if cx is None:
        return 0.0
    return float((cx - (x0 + x1) / 2.0) / max(1, w))


def get_visible_size_from_canvas(png_bytes):
    im = Image.open(io.BytesIO(png_bytes)).convert('RGBA')
    a = np.asarray(im.split()[3]) > 60
    ys, xs = np.where(a)
    if len(ys) == 0:
        return 0.0, 0.0
    return float(ys.max() - ys.min() + 1), float(xs.max() - xs.min() + 1)


# ------------------------------------------------------------------ compose helpers
def bg_img(w, h, col=(24, 22, 26)):
    return Image.new('RGB', (w, h), col)


def paste_fit(canvas, im, box, bg=(226, 204, 174)):
    x, y, w, h = box
    tile = Image.new('RGB', (w, h), bg)
    im = im.convert('RGBA')
    sc = min((w - 8) / im.width, (h - 8) / im.height)
    r = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.LANCZOS)
    tile.paste(r, ((w - r.width) // 2, (h - r.height) // 2), r)
    canvas.paste(tile, (x, y))
    return (x, y, w, h)


def text(d, xy, s, sz=20, col=(235, 232, 228), bold=False, anchor=None):
    d.text(xy, s, font=font(sz, bold), fill=col, anchor=anchor)


def compose_01(meta, out_path):
    """신규 7종 한눈에 보기: 대기 · 옆모습 걷기 → · 정면 걷기 ↓ · 애교(c1) · 환호(c3) · 썸네일 · 유리 부비부비."""
    W, H = 1780, 1930
    im = bg_img(W, H, (26, 24, 28))
    d = ImageDraw.Draw(im)
    text(d, (34, 22), '몽글펫 v23 — 헬로펫 2차 7종 (신규 7종 × 24컷 시트 · 썸네일 · 유리 부비부비)', 30, (255, 224, 120), True)
    text(d, (34, 62), '플랫 2D 통일 스타일 · images로 새로 제작(원본 픽셀 복사 없음) · 기존 18종 유지 → 총 25종 · PET_BASE_H 78 그대로', 16, (185, 180, 172))
    cols = [('대기 (3,0)', 3, 0, 190), ('옆모습 걷기 → (0,1)', 0, 1, 190), ('정면 걷기 ↓ (4,1)', 4, 1, 190),
            ('3/4 걷기 ↘ (5,1)', 5, 1, 190), ('애교 (3,1)', 3, 1, 170), ('환호 (3,3)', 3, 3, 170), ('썸네일', None, None, 120), ('유리 부비부비', None, None, 150)]
    x0 = 230
    xs = []
    x = x0
    for lab, r, c, w in cols:
        xs.append((x, w))
        text(d, (x + 4, 100), lab, 15, (210, 205, 198), True)
        x += w + 12
    rowh = 238
    y = 132
    for pid in NEW:
        S = meta[pid]
        sheet = Image.open(os.path.join(ROOT, 'spr_%s.png' % pid)).convert('RGBA')
        cw, ch = S['cw'], S['ch']
        text(d, (34, y + 40), EXPECT_NAME[pid], 26, (255, 224, 120), True)
        text(d, (34, y + 78), '%s · %s' % (pid, EXPECT_KIND[pid]), 15, (190, 210, 235))
        text(d, (34, y + 104), '%d쿠키 · sizeScale %.2f' % (EXPECT_PRICE[pid], EXPECT_SCALE[pid]), 15, (200, 225, 195))
        for (cx, w), (lab, r, c, _) in zip(xs, cols):
            if r is not None:
                cell = sheet.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch))
                paste_fit(im, cell, (cx, y, w, rowh - 10), (222, 198, 166))
            elif lab == '썸네일':
                th = Image.open(os.path.join(ROOT, 'i5_%s.png' % pid)).convert('RGBA')
                paste_fit(im, th, (cx, y, w, rowh - 10), (255, 250, 242))
            else:
                gl = Image.open(os.path.join(ROOT, 'glass_%s.png' % pid)).convert('RGBA')
                paste_fit(im, gl, (cx, y, w, rowh - 10), (120, 170, 210))
        y += rowh + 10
    text(d, (34, H - 40), '시트 4×6: 0행 옆모습 걷기→ · 1행 3/4 뒷모습↗ · 2행 달리기→ · 3행 정면 대기+애교 · 4행 정면 걷기↓ · 5행 정면 3/4 걷기↘', 15, (175, 200, 175))
    im.save(out_path)
    print('saved', out_path, im.size)


def compose_03(metrics, out_path, local_dir=None):
    """방 안 크기 비교: 신규 7종 + 기준(폴디·삐약·골디)."""
    local_dir = local_dir or LOCAL
    sc = metrics['scale']
    order = NEW + ['foldi', 'ppiyak', 'goldi']
    cols = 5
    tile_w, tile_h = 300, 270
    rows = (len(order) + cols - 1) // cols
    W, H = 30 + cols * (tile_w + 14), 150 + rows * (tile_h + 96)
    im = bg_img(W, H, (26, 24, 28))
    d = ImageDraw.Draw(im)
    text(d, (30, 20), '몽글펫 v23 — 방 안에서 신규 7종 크기 비교 (라이브 390×844 · 같은 자리 · 실측 CSS px)', 28, (255, 224, 120), True)
    text(d, (30, 62), '측정: 라이브 페이지 390×844(dpr2) · 같은 좌표(560,1010) · 캔버스 불투명 픽셀(보이는 몸) 실측 · petH = 78 × sizeScale · 기준: 폴디(0.98)·삐약(0.58)·골디(1.35)', 15, (185, 180, 172))
    for i, pid in enumerate(order):
        r, c = i // cols, i % cols
        x = 30 + c * (tile_w + 14)
        y = 108 + r * (tile_h + 96)
        fp = os.path.join(local_dir, 'scale_%s.png' % pid)
        if os.path.exists(fp):
            shot = Image.open(fp).convert('RGB')
            # 방 화면 위쪽(상태바)과 아래쪽은 줄여 펫 중심 크게: 가운데 390×560 영역 크롭
            crop = shot.crop((0, 900, 780, 1560))  # dpr2: y 450~780 CSS (펫 주변)
            crop = crop.resize((tile_w, int(tile_w * crop.height / crop.width)), Image.LANCZOS)
            im.paste(crop, (x, y))
            used_h = crop.height
        else:
            used_h = 0
        info = sc[pid]
        isnew = pid in NEW
        nm = EXPECT_NAME[pid] if pid in EXPECT_NAME else {'foldi': '폴디', 'ppiyak': '삐약', 'goldi': '골디'}[pid]
        text(d, (x, y + used_h + 8), '%s · %s' % (nm, '신규' if isnew else '기준'), 18, (255, 224, 120) if isnew else (180, 200, 230), True)
        text(d, (x, y + used_h + 34), 'sizeScale %.2f · petH %.1f' % (info['sizeScale'], info['petH']), 15, (236, 232, 226), True)
        text(d, (x, y + used_h + 58), '보이는 몸 %d×%d px · 터치 %d×%d' % (round(info['visible_w']), round(info['visible_h']), info['touch']['w'], info['touch']['h']), 13, (196, 192, 186))
    im.save(out_path)
    print('saved', out_path, im.size)


def compose_05(metrics, walk, out_path):
    """걷기 →/← 방향 검증 스트립(요약): 신규 7종 × (오른쪽 8프레임 · 왼쪽 8프레임)."""
    W, H = 1720, 1920
    im = bg_img(W, H, (26, 24, 28))
    d = ImageDraw.Draw(im)
    text(d, (30, 20), '몽글펫 v23 — 신규 7종 걷기 방향 검증 (라이브 390×844 실제 캔버스 프레임)', 28, (255, 224, 120), True)
    text(d, (30, 62), '→ row0 · mirror=false · 오른쪽(+) / ← row0 · mirror=true · 왼쪽(−) · 좌우 번갈기 없음(전 프레임 같은 부호)', 15, (185, 180, 172))
    text(d, (30, 84), '방향 부호: 보스턴·닥스·허스키·치와와·먼치킨=머리(위)−발(아래) 실루엣 중심 / 앙고라·랙돌=얼굴 특징(파란 눈동자) 중심−박스 중심(꼬리 털이 높아 실루엣이 쏠림)', 13, (170, 178, 170))
    fs = 104
    y = 122
    for pid in NEW:
        nm = EXPECT_NAME[pid]
        wr = walk[pid]['right']; wl = walk[pid]['left']
        text(d, (30, y + 8), nm, 22, (255, 224, 120), True)
        text(d, (30, y + 38), pid, 14, (180, 200, 230))
        signs_r = [f['sign'] for f in wr[WALK_WIN[0]:WALK_WIN[1]]]
        signs_l = [f['sign'] for f in wl[WALK_WIN[0]:WALK_WIN[1]]]
        text(d, (30, y + 62), '→ c%s' % ''.join(str(f['col']) for f in wr[WALK_WIN[0]:WALK_WIN[0] + 8]), 13, (200, 225, 195))
        text(d, (30, y + 80), '  sign %+.2f~%+.2f' % (min(signs_r), max(signs_r)), 13, (200, 225, 195))
        text(d, (30, y + 98), '← c%s' % ''.join(str(f['col']) for f in wl[WALK_WIN[0]:WALK_WIN[0] + 8]), 13, (235, 205, 205))
        text(d, (30, y + 116), '  sign %+.2f~%+.2f' % (min(signs_l), max(signs_l)), 13, (235, 205, 205))
        for k, f in enumerate(wr[WALK_WIN[0]:WALK_WIN[0] + 8]):
            raw = base64.b64decode(f['url'].split(',', 1)[1])
            cellim = Image.open(io.BytesIO(raw)).convert('RGBA')
            tile = Image.new('RGB', (fs, fs), (222, 196, 160))
            rr = cellim.resize((fs - 4, int(cellim.height * (fs - 4) / cellim.width)), Image.LANCZOS)
            tile.paste(rr, (2, fs - rr.height - 2), rr)
            xx = 200 + k * (fs + 8)
            im.paste(tile, (xx, y))
            text(d, (xx + 4, y + fs + 1), 'c%d %+.2f' % (f['col'], f['sign']), 11, (180, 176, 170))
        yy = y + fs + 22
        for k, f in enumerate(wl[WALK_WIN[0]:WALK_WIN[0] + 8]):
            raw = base64.b64decode(f['url'].split(',', 1)[1])
            cellim = Image.open(io.BytesIO(raw)).convert('RGBA')
            tile = Image.new('RGB', (fs, fs), (205, 186, 172))
            rr = cellim.resize((fs - 4, int(cellim.height * (fs - 4) / cellim.width)), Image.LANCZOS)
            tile.paste(rr, (2, fs - rr.height - 2), rr)
            xx = 200 + k * (fs + 8)
            im.paste(tile, (xx, yy))
            text(d, (xx + 4, yy + fs + 1), 'c%d %+.2f' % (f['col'], f['sign']), 11, (180, 176, 170))
        # arrow labels
        text(d, (200 + 8 * (fs + 8) + 10, y + 36), '→ 이동', 20, (160, 230, 170), True)
        text(d, (200 + 8 * (fs + 8) + 10, yy + 36), '← 이동', 20, (240, 170, 170), True)
        y += fs * 2 + 44
    im.save(out_path)
    print('saved', out_path, im.size)


def main():
    meta = static_checks()
    metrics = {'dirs': {}, 'new': NEW, 'links': {}, 'petH': {}, 'walk': {}, 'glass': {}, 'friends': {}, 'scale': {}}

    # ---- 시트 실측
    print('시트 방향 실측(머리−발 x 무게중심, + = 오른쪽):')
    for pid in IDS:
        m, sheet = sheet_metrics(pid, meta[pid])
        metrics['dirs'][pid] = m
        for r in range(6):
            for c in range(4):
                v = m[r][c]
                if v is None or v['fill'] < 0.08:
                    fail.append('%s row%d col%d 컷이 비어 있음' % (pid, r, c)); continue
                if v['corner_a'] > 0:
                    fail.append('%s row%d col%d 모서리에 배경 잔여물(alpha=%d)' % (pid, r, c, v['corner_a']))
        if pid in NEW:
            print('  %s' % pid, {r: [None if v is None else v['dir'] for v in m[r]] for r in range(6)})
            fs = {r: [face_side(pid, meta[pid], r, c) for c in range(4)] for r in (0, 2, 5)}
            metrics.setdefault('face_side', {})[pid] = fs
            print('    얼굴 특징 x(안쪽 짙은 눈·코·입):', fs)
            for r in (0, 2, 5):
                for c in range(4):
                    v = fs[r][c]
                    if v is None or v <= 0.02:
                        fail.append('%s row%d col%d 얼굴 방향 실측 %s (오른쪽을 봐야 함)' % (pid, r, c, v))
            # 1행(뒷모습)은 얼굴이 안 보여 실루엣 위-아래 무게중심으로 판정
            for c in range(4):
                v = m[1][c]['dir'] if m[1][c] else None
                if v is None or v <= 0.02:
                    fail.append('%s row1 col%d 방향 실측 %s (오른쪽 위를 봐야 함)' % (pid, c, v))
            fm = {r: [front_metric(pid, meta[pid], r, c) for c in range(4)] for r in (3, 4)}
            metrics.setdefault('front_metric', {})[pid] = fm
            print('    정면 판정(머리−전체 x):', fm)
            for c in range(4):
                v = fm[4][c]
                if abs(v) > 0.05:
                    fail.append('%s row4 col%d 정면 걷기가 정면이 아님 %s' % (pid, c, v))
            v30 = fm[3][0]
            if abs(v30) > 0.05:
                fail.append('%s row3 col0 정면 대기가 정면이 아님 %s' % (pid, v30))

    srv, port = serve(ROOT)
    url = 'http://127.0.0.1:%d/index.html' % port
    logs = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': VW, 'height': VH}, device_scale_factor=2, is_mobile=True, has_touch=True,
                            user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
        ctx.add_init_script(SEED_JS)
        pg = ctx.new_page()
        pg.on('console', lambda m: logs.append('[%s] %s' % (m.type, m.text)) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))
        pg.goto(url, wait_until='load')
        pg.wait_for_timeout(1500)
        if pg.evaluate("!window.MP || !MP.P()"):
            pg.evaluate("()=>{const b=document.querySelector('#sheet .card .pill[data-id]'); if(b) b.click();}")
            pg.wait_for_timeout(1200)
        pg.evaluate("()=>{ MP.adoptAll(); MP.setState({cookies:2000, hearts:20, cur:'maltese'}); }")
        pg.wait_for_timeout(300)
        pg.reload(wait_until='load')
        pg.wait_for_timeout(1200)

        # ---- 25종 petH
        for pid in IDS:
            pg.evaluate("(id)=>{ MP.setState({cur:id}); }", pid)
            pg.wait_for_timeout(120)
            pg.reload(wait_until='load')
            pg.wait_for_timeout(650)
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); }")
            pg.wait_for_timeout(220)
            st = pg.evaluate("()=>MP.state()")
            metrics['petH'][pid] = {'petH': round(st['petH'], 2), 'sizeScale': st['sizeScale']}
            if abs(st['petH'] - PET_H * EXPECT_SCALE[pid]) > 0.05:
                fail.append('%s petH %.2f (기대 %.2f)' % (pid, st['petH'], PET_H * EXPECT_SCALE[pid]))
            if st['diag']:
                fail.append('%s diag %s' % (pid, st['diag']))
        print('25종 petH:', {k: v['petH'] for k, v in metrics['petH'].items()})

        # ---- 친구들 탭 25종 썸네일
        pg.evaluate("()=>{ MP.closeSheet&&0; MP.openAdopt(); }")
        pg.wait_for_timeout(1000)
        finfo = pg.evaluate("""()=>{ const imgs=[...document.querySelectorAll('#sheet .card img[data-pid]')];
            return {n:imgs.length, ids:imgs.map(i=>i.dataset.pid), broken:imgs.filter(i=>!i.complete||!i.naturalWidth).map(i=>i.dataset.pid)}; }""")
        metrics['friends'] = finfo
        if finfo['n'] != 25 or finfo['broken']:
            fail.append('친구들 탭 썸네일 이상: %s' % finfo)
        pg.evaluate("()=>{ const s=document.querySelector('#sheet'); s.scrollTop=s.scrollHeight; }")
        pg.wait_for_timeout(500)
        pg.screenshot(path=os.path.join(LOCAL, 'friends_bottom.png'))
        pg.evaluate("()=>{ const s=document.querySelector('#sheet'); s.scrollTop=0; }")
        pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(LOCAL, 'friends_top.png'))
        pg.evaluate("()=>{ document.querySelector('#sx').click(); }")
        pg.wait_for_timeout(350)
        print('친구들 탭:', finfo['n'], '장 · broken', finfo['broken'])

        # ---- 신규 7종: 8방향 · 걷기 · 유리 부비부비 · 크기
        for pid in NEW:
            pg.evaluate("(id)=>{ MP.setState({cur:id}); }", pid)
            pg.wait_for_timeout(120)
            pg.reload(wait_until='load')
            pg.wait_for_timeout(1000)
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(100000); MP.teleport(560,1010); MP.stopCute(); }")
            pg.wait_for_timeout(300)
            hide_overlays(pg)
            pr = pg.evaluate(PROBE_JS)
            for nm, (erow, emir) in RING_EXPECT.items():
                d0 = pr['dirs'][nm]
                if d0['row'] != erow or bool(d0['mirror']) != emir:
                    fail.append('%s/%s 방향 row%d mirror%s (기대 row%d mirror%s)' % (pid, nm, d0['row'], d0['mirror'], erow, emir))
                if d0['cute']:
                    fail.append('%s/%s: 걷는데 애교 컷이 나옴' % (pid, nm))
            if pr['idle']['row'] != 3 or pr['idle']['col'] != 0:
                fail.append('%s 대기 컷이 row3 col0 아님: %s' % (pid, pr['idle']))
            if not (pr['cute']['row'] == 3 and pr['cute']['col'] in (1, 2, 3)):
                fail.append('%s 애교 컷이 안 나옴: %s' % (pid, pr['cute']))
            if pr['sleep']['row'] != 3 or pr['sleep']['col'] != 2:
                fail.append('%s 잠 컷이 row3 col2 아님: %s' % (pid, pr['sleep']))
            if pr['canvasUrlLen'] < 2000:
                fail.append('%s 캔버스가 비어 보임 (%d)' % (pid, pr['canvasUrlLen']))
            for key, save in (('idleUrl', 'canvas_%s_idle.png' % pid), ('cuteUrl', 'canvas_%s_cute.png' % pid)):
                open(os.path.join(LOCAL, save), 'wb').write(base64.b64decode(pr[key].split(',', 1)[1]))

            # 걷기 → / ←
            walk = {}
            for key, (dx, dy, deg) in (('right', (360, 0, 0.0)), ('left', (-360, 0, 3.14159265))):
                fr = pg.evaluate(CAPTURE_WALK_JS, {'dx': dx, 'dy': dy, 'deg': deg, 'n': 16, 'step': 55})
                for i, f in enumerate(fr):
                    raw = base64.b64decode(f['url'].split(',', 1)[1])
                    open(os.path.join(LOCAL, 'walk_%s_%s_%02d.png' % (pid, key, i)), 'wb').write(raw)
                    f['sign'] = round((face_sign(raw) if SIGN_MODE.get(pid) == 'face' else dir_sign(raw)), 3)
                walk[key] = fr
                W0, W1 = WALK_WIN
                mirrors = set(bool(f['mirror']) for f in fr[W0:W1])
                rows = set(f['row'] for f in fr[W0:W1])
                signs = [f['sign'] for f in fr[W0:W1]]
                if rows != {0}:
                    fail.append('%s 걷기 %s 행이 row0 아님: %s' % (pid, key, sorted(rows)))
                if mirrors != {(key == 'left')}:
                    fail.append('%s 걷기 %s mirror 이상: %s' % (pid, key, sorted(mirrors)))
                if len(set(f['col'] for f in fr[W0:W1])) < 4:
                    fail.append('%s 걷기 %s 프레임이 4컷 모두 안 나옴: %s' % (pid, key, [f['col'] for f in fr[W0:W1]]))
                if key == 'right' and min(signs) <= 0.01:
                    fail.append('%s 걷기 → 프레임이 오른쪽을 안 봄 %s' % (pid, signs))
                if key == 'left' and max(signs) >= -0.01:
                    fail.append('%s 걷기 ← 프레임이 왼쪽을 안 봄 %s' % (pid, signs))
                # 좌우 번갈기 없음: 모든 프레임 부호가 같은 방향
                if key == 'right' and any(s <= 0 for s in signs):
                    fail.append('%s 걷기 → 좌우 번갈기 %s' % (pid, signs))
                if key == 'left' and any(s >= 0 for s in signs):
                    fail.append('%s 걷기 ← 좌우 번갈기 %s' % (pid, signs))
            metrics['walk'][pid] = {'right': [{'row': f['row'], 'col': f['col'], 'mirror': f['mirror'], 'sign': f['sign']} for f in walk['right']],
                                    'left': [{'row': f['row'], 'col': f['col'], 'mirror': f['mirror'], 'sign': f['sign']} for f in walk['left']]}
            print('걷기 %s: → cols=%s sign %+.2f~%+.2f / ← cols=%s sign %+.2f~%+.2f' % (
                pid, [f['col'] for f in walk['right'][WALK_WIN[0]:WALK_WIN[0] + 8]], min(f['sign'] for f in walk['right'][WALK_WIN[0]:WALK_WIN[1]]), max(f['sign'] for f in walk['right'][WALK_WIN[0]:WALK_WIN[1]]),
                [f['col'] for f in walk['left'][WALK_WIN[0]:WALK_WIN[0] + 8]], min(f['sign'] for f in walk['left'][WALK_WIN[0]:WALK_WIN[1]]), max(f['sign'] for f in walk['left'][WALK_WIN[0]:WALK_WIN[1]])))
            metrics['_walk_raw_' + pid] = walk

            # 유리 부비부비
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.stopCute(); MP.glassClose(); MP.glassReset(); }")
            pg.wait_for_timeout(300)
            pg.evaluate("()=>{ MP.stroke(); }")
            pg.wait_for_timeout(80)
            if not pg.evaluate("()=>MP.glass()"):
                pg.evaluate("()=>{ MP.stroke(); }")
            pg.wait_for_timeout(760)
            ginfo = pg.evaluate("""()=>{ const img=document.querySelector('#glassfx .gchar img');
                const w=document.querySelector('#glassfx .gwrap'); const st=w?getComputedStyle(w):null; const ch=document.querySelector('#glassfx .gchar');
                const anim=[...document.querySelectorAll('#glassfx .gchar, #glassfx .gwrap')].map(e=>getComputedStyle(e).transform);
                return {on:MP.glass(), id:MP.glassInfo().id, src:img&&img.getAttribute('src'), complete:img&&img.complete, nw:img&&img.naturalWidth,
                        nh:img&&img.naturalHeight, tf:anim}; }""")
            pg.screenshot(path=os.path.join(LOCAL, 'glass_%s.png' % pid))
            pg.wait_for_timeout(400)
            tf2 = pg.evaluate("()=>{ return [...document.querySelectorAll('#glassfx .gchar, #glassfx .gwrap')].map(e=>getComputedStyle(e).transform); }")
            ginfo['moving'] = (tf2 != ginfo['tf'])
            metrics['glass'][pid] = ginfo
            print('유리 부비부비 %s: %s' % (pid, {k: ginfo[k] for k in ('on', 'id', 'src', 'complete', 'nw', 'moving')}))
            if not ginfo['on'] or ginfo['id'] != pid or ginfo['src'] != 'glass_%s.png' % pid or not ginfo['complete'] or ginfo['nw'] != 1024:
                fail.append('%s 유리 부비부비 로드/발동 이상: %s' % (pid, ginfo))
            if not ginfo['moving']:
                notes.append('%s 유리 부비부비 흔들림(transform 변화) 미관측' % pid)
            pg.evaluate("()=>{ MP.glassClose(); MP.glassReset(); }")
            pg.wait_for_timeout(400)

        # ---- 방 안 크기(신규 6 + 기준 3)
        for pid in NEW + ['foldi', 'ppiyak', 'goldi']:
            pg.evaluate("(id)=>{ MP.setState({cur:id}); }", pid)
            pg.wait_for_timeout(120)
            pg.reload(wait_until='load')
            pg.wait_for_timeout(900)
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.stopCute(); }")
            pg.wait_for_timeout(500)
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.stopCute(); }")
            pg.wait_for_timeout(260)
            hide_overlays(pg)
            pg.screenshot(path=os.path.join(LOCAL, 'scale_%s.png' % pid))
            r = pg.evaluate("()=>{ const w=document.querySelector('#petwrap').getBoundingClientRect(); const st=MP.state(); const rc=MP.rect(); return {wrap:{x:Math.round(w.x),y:Math.round(w.y),w:Math.round(w.width),h:Math.round(w.height)}, petH:st.petH, sizeScale:st.sizeScale, touch:{w:Math.round(rc.r-rc.l),h:Math.round(rc.b-rc.t)}}; }")
            url2 = pg.evaluate("()=>document.querySelector('#petcv').toDataURL('image/png')")
            raw2 = base64.b64decode(url2.split(',', 1)[1])
            cim = Image.open(io.BytesIO(raw2))
            hpx, wpx = get_visible_size_from_canvas(raw2)
            kcss = r['wrap']['w'] / float(cim.width)
            metrics['scale'][pid] = {'wrap': r['wrap'], 'petH': round(r['petH'], 2), 'sizeScale': r['sizeScale'],
                                     'visible_h': round(hpx * kcss, 1), 'visible_w': round(wpx * kcss, 1), 'touch': r['touch']}
            if r['touch']['w'] < 88 or r['touch']['h'] < 88:
                fail.append('%s 터치 판정 88×88 CSS px 미만: %s' % (pid, r['touch']))
            print('크기 %s: %s' % (pid, metrics['scale'][pid]))
        metrics['unlock_v23'] = run_unlock_tests(b, url)
        b.close()

    if logs:
        fail.append('콘솔 에러 %d건: %s' % (len(logs), logs[:3]))
    metrics['console_errors'] = len(logs)
    metrics['generated'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    walk = {pid: metrics.pop('_walk_raw_' + pid) for pid in NEW}
    json.dump(metrics, open(os.path.join(OUT, 'metrics.json'), 'w'), ensure_ascii=False, indent=1, default=str)

    # ---- 산출물 (01 · 03 · 05)
    compose_01(meta, os.path.join(OUT, '01-new7-roster-compare.png'))
    compose_03(metrics, os.path.join(OUT, '03-new7-room-scale.png'))
    compose_05(metrics, walk, os.path.join(OUT, '05-new7-walk-check.png'))

    print('\n' + '=' * 60)
    if fail:
        print('QA 실패 %d건' % len(fail))
        for f in fail:
            print(' -', f)
        sys.exit(1)
    print('QA PASS — v23 신규 7종: 정적·시트 방향·25종 petH·친구들 탭 25종·8방향 링·걷기 →/← 일관·유리 부비부비 7종·크기 실측·자동 해금 25/25(재로드 중복 없음)·콘솔 에러 0')
    for n in notes:
        print('  note:', n)


if __name__ == '__main__':
    main()
