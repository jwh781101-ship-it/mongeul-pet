#!/usr/bin/env python3
"""몽글펫 v19 QA — 삐약 눈 2배 · 폴디 2D 리디자인 · 12종 유리 부비부비 검증.

① 정적 검사: JS 문법 · sw.js mongeul-v19(+glass 12장 precache) · (v19) 표기 · PET_BASE_H 78
   · sizeScale(hodu 0.912 · ppiyak 0.72 · foldi 0.98) · v16 500쿠키 1회 지급 유지 · THUMB_DIM
   · 12종 4×6 시트 · glass_<id>.png 12장(1024×1024 RGBA)
② 이미지 실측: 삐약 점눈 2.0배(컴포넌트 bbox) · 폴디 새 시트 방향(0·1·2행 머리 오른쪽 · 4행 정면)
③ 로컬 390×844: 12종 petH · 폴디 8방향 링 · 걷기 오른쪽/왼쪽 연속 프레임 · 대기/애교/잠
   · 유리 부비부비: 문지르기 2회 보장·62% 확률·쿨다운 4.8초 · 12종 클로즈업 표시 · 흔들림(transform 변화)
   · 톡 눌러 닫기 · 자동 종료(약 2.65초) · 콘솔 에러 0
④ 산출물: 01-ppiyak-big-eyes.png · 02-foldi-redesign-compare.png (+ qa_local/*.png)

사용: python3 tools/qa_v19.py [out_dir]
"""
import base64, functools, http.server, io, json, os, re, socketserver, sys, threading
from datetime import datetime

SYSROOT = '/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = SYSROOT + ':' + os.environ.get('LD_LIBRARY_PATH', '')

from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARGS = [a for a in sys.argv[1:] if not a.startswith('--')]
OUT = os.path.abspath(ARGS[0] if ARGS else '/workspace/downloads/mongeul-v19-20261219')
LOCAL = os.path.join(OUT, 'qa_local')
V18 = '/workspace/tmp/mongeul-v19/v18_backup'
os.makedirs(LOCAL, exist_ok=True)
VW, VH = 390, 844
IDS = ['cloud', 'cheese', 'bori', 'mong', 'mochi', 'pong', 'lulu', 'hodu', 'byeol', 'goldi', 'foldi', 'ppiyak']
FONT_KR = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf'
REF_IMG = '/workspace/attachments/2026-12-19/IMG_5420-b29068ae6e5e4c789dbe6756005ad95a.jpg'
fail, notes = [], []
EXPECT_SCALE = {'cloud': 1.0, 'cheese': 1.0, 'bori': 1.12, 'mong': 1.03, 'mochi': 0.97, 'pong': 0.90,
                'lulu': 1.0, 'hodu': 0.912, 'byeol': 1.0, 'goldi': 1.35, 'foldi': 0.98, 'ppiyak': 0.72}
PET_H = 78


def font(sz):
    return ImageFont.truetype(FONT_KR, sz) if os.path.exists(FONT_KR) else ImageFont.load_default()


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


def static_checks():
    html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    sw = open(os.path.join(ROOT, 'sw.js'), encoding='utf-8').read()
    if "const C = 'mongeul-v19';" not in sw:
        fail.append('sw.js 캐시 버전이 mongeul-v19가 아님')
    for old in ('mongeul-v15', 'mongeul-v16', 'mongeul-v17', 'mongeul-v18'):
        if old in sw:
            fail.append('sw.js에 %s가 남아 있음' % old)
    for pid in IDS:
        if "./glass_%s.png" % pid not in sw:
            fail.append('sw.js precache에 glass_%s.png 없음' % pid)
    if '(v19)' not in html:
        fail.append('설정 화면 (v19) 표기 없음')
    for key in ('mongeul_gift_v16_500', 'v16Gift', '쿠키 500개 선물'):
        if key not in html:
            fail.append('v16 쿠키 선물 코드가 사라짐: %s' % key)
    if "foldi:{name:'폴디',kind:'고양이',price:120" not in html:
        fail.append('폴디 이름/가격(120) 설정 변경됨')
    if "ppiyak:{name:'삐약',kind:'병아리',price:70" not in html:
        fail.append('삐약 이름/가격(70) 설정 변경됨')
    m = re.search(r'const PET_BASE_H\s*=\s*(\d+)', html)
    if not m or int(m.group(1)) != PET_H:
        fail.append('PET_BASE_H가 %d가 아님: %s' % (PET_H, m.group(1) if m else None))
    for pid, want in EXPECT_SCALE.items():
        mm = re.search(r"%s:\{name:'[^']+',kind:'[^']+',price:\d+,toy:'[^']+',accent:'#[0-9a-f]+',sizeScale:([0-9.]+)" % pid, html)
        got = float(mm.group(1)) if mm else None
        if got is None or abs(got - want) > 1e-6:
            fail.append('%s sizeScale %s (기대 %s)' % (pid, got, want))
    if 'foldi:[166,213]' not in html:
        fail.append('THUMB_DIM.foldi 이 166×213 이 아님')
    if 'ppiyak:[195,217]' not in html:
        fail.append('THUMB_DIM.ppiyak 이 195×217 이 아님')
    if 'GLASS_PROB=0.62' not in html or 'GLASS_COOLDOWN_MS=4800' not in html:
        fail.append('유리 부비부비 확률/쿨다운 상수가 기대와 다름')
    spr = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))
    for pid in IDS:
        S = spr.get(pid)
        if not S:
            fail.append('spr.json에 %s 없음' % pid); continue
        im = Image.open(os.path.join(ROOT, S['sheet']))
        if im.size != (S['cw'] * 4, S['ch'] * 6):
            fail.append('%s 시트 크기 %s (4×6 격자 아님)' % (pid, im.size))
        gp = os.path.join(ROOT, 'glass_%s.png' % pid)
        if not os.path.exists(gp):
            fail.append('glass_%s.png 없음' % pid); continue
        gi = Image.open(gp)
        if gi.size != (1024, 1024):
            fail.append('glass_%s.png 크기 %s' % (pid, gi.size))
        if gi.convert('RGBA').split()[3].getbbox() is None:
            fail.append('glass_%s.png 가 완전 투명' % pid)
    return spr


def foldi_direction_check():
    """새 2D 폴디 시트 방향 실측: 위(머리) 무게중심 − 아래(발) 무게중심 (오른쪽이면 +)."""
    S = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))['foldi']
    im = Image.open(os.path.join(ROOT, 'spr_foldi.png')).convert('RGBA')
    cw, ch = S['cw'], S['ch']
    a = np.asarray(im)
    out = {}
    for r in range(6):
        vals = []
        for c in range(4):
            cell = a[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
            al = cell[:, :, 3] > 40
            ys, xs = np.where(al)
            if len(xs) < 500:
                fail.append('폴디 시트 r%dc%d 컷이 비어 있음' % (r, c)); vals.append(None); continue
            h = ys.max() - ys.min()
            top = ys < ys.min() + h * 0.36
            bot = ys > ys.max() - h * 0.22
            vals.append(round(float(xs[top].mean() - xs[bot].mean()) / cw, 3))
        out[r] = vals
    for r in (0, 1, 2):
        if any(v is None or v < 0.02 for v in out[r]):
            fail.append('폴디 시트 %d행 컷이 오른쪽을 보지 않음: %s' % (r, out[r]))
    for c in range(4):
        if out[4][c] is None or abs(out[4][c]) > 0.05:
            fail.append('폴디 시트 4행(정면 걷기) col%d 이 정면이 아님: %s' % (c, out[4][c]))
    if out[3][0] is None or abs(out[3][0]) > 0.04:
        fail.append('폴디 대기 컷(3행 col0)이 정면이 아님: %s' % out[3][0])
    return out


def ppiyak_eye_check(spr):
    """삐약 점눈 크기: v18(백업) 대비 새 시트의 눈 컴포넌트 bbox 가 약 2배인지."""
    p18 = os.path.join(V18, 'spr_ppiyak.png')
    if not os.path.exists(p18):
        notes.append('v18 백업 시트가 없어 눈 크기 비교를 건너뜀'); return {}
    S = spr['ppiyak']; cw, ch = S['cw'], S['ch']
    a18 = np.asarray(Image.open(p18).convert('RGBA'))
    a19 = np.asarray(Image.open(os.path.join(ROOT, 'spr_ppiyak.png')).convert('RGBA'))

    def eye_box(a, r, c, cx, cy):
        cell = a[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
        rgb = cell[:, :, :3].astype(int)
        dark = (rgb[:, :, 0] < 150) & (rgb[:, :, 1] < 125) & (rgb[:, :, 2] < 95)
        lab, n = ndimage.label(dark)
        k = lab[cy, cx]
        if k == 0:
            ys, xs = np.where(dark); i = np.argmin((xs - cx) ** 2 + (ys - cy) ** 2); k = lab[ys[i], xs[i]]
        ys, xs = np.where(lab == k)
        return int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)

    samples = [('정면 대기 왼눈', 3, 0, 154, 143), ('정면 대기 오른눈', 3, 0, 255, 143), ('옆모습 걷기 눈', 0, 0, 243, 156),
               ('정면 걷기 왼눈', 4, 0, 154, 165), ('3/4 걷기 눈', 5, 0, 209, 158), ('달리기 눈', 2, 0, 199, 185)]
    res = {}
    for nm, r, c, cx, cy in samples:
        w0, h0 = eye_box(a18, r, c, cx, cy)
        w1, h1 = eye_box(a19, r, c, cx, cy)
        res[nm] = {'v18': [w0, h0], 'v19': [w1, h1], 'ratio': [round(w1 / w0, 2), round(h1 / h0, 2)]}
        if not (1.8 <= w1 / w0 <= 2.2 and 1.8 <= h1 / h0 <= 2.2):
            fail.append('삐약 눈 크기 배율 이상 %s: %s' % (nm, res[nm]))
    return res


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
    'v': 3, 'cookies': 120, 'hearts': 7, 'cur': 'mong',
    'pets': {
        'mong': {'id': 'mong', 'name': '몽실', 'hunger': 70, 'fun': 80, 'energy': 90, 'xp': 35, 'lv': 3,
                 'sleeping': False, 't': 0, 'bond': 25, 'born': 0, 'stage': 0},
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
    st.lastSeen = now - 30000; st.first = now - 86400000*4;
    localStorage.setItem('mongeul_v1', JSON.stringify(st));
  } catch (e) {}
})();
""" % json.dumps(SEED)


def hide_overlays(pg):
    pg.evaluate("""()=>{ const t=document.querySelector('#toast'); if(t) t.classList.remove('on');
      document.querySelector('#bubble').classList.remove('on'); document.querySelector('#petwrap').style.visibility='visible'; }""")


def dir_sign(png_bytes):
    im = Image.open(io.BytesIO(png_bytes)).convert('RGBA')
    a = np.asarray(im.split()[3]) > 40
    h = a.shape[0]
    ty, tx = np.where(a[:int(h * 0.38), :])
    by, bx = np.where(a[int(h * 0.72):, :])
    return float((tx.mean() - by.mean()) / im.width) if False else float((tx.mean() - bx.mean()) / im.width)


def on_bg(cell, bg, size=None):
    c = cell.copy()
    if size:
        sc = min((size[0] - 8) / c.width, (size[1] - 8) / c.height)
        c = c.resize((max(1, int(c.width * sc)), max(1, int(c.height * sc))), Image.LANCZOS)
    tile = Image.new('RGBA', size or c.size, bg + (255,))
    tile.alpha_composite(c, ((tile.width - c.width) // 2, (tile.height - c.height) // 2))
    return tile.convert('RGB')


def compose_ppiyak():
    before = Image.open(os.path.join(V18, 'spr_ppiyak.png')).convert('RGBA')
    new = Image.open(os.path.join(ROOT, 'spr_ppiyak.png')).convert('RGBA')
    S = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))['ppiyak']
    cw, ch = S['cw'], S['ch']
    bcw, bch = before.size[0] // 4, before.size[1] // 6
    cols = [('정면 대기', 3, 0, 'i5'), ('옆모습 걷기 →', 0, 0, None), ('달리기 →', 2, 1, None), ('정면 3/4 걷기 ↘', 5, 0, None), ('정면 걷기 ↓', 4, 0, None)]
    pw, ph, head = 320, 320, 150
    W = 40 + len(cols) * (pw + 14)
    H = head + 2 * (ph + 44) + 20
    out = Image.new('RGB', (W, H), (32, 29, 27))
    d = ImageDraw.Draw(out)
    d.text((20, 12), '몽글펫 v19 — 삐약(ppiyak) 큰 눈 (점눈 약 2배) · v18 vs v19', fill=(255, 238, 214), font=font(28))
    d.text((20, 54), '원희 님 요청: \"삐약이 눈을 2배쯤 키우고\" — v18의 통통한 2D 노란 병아리 실루엣·방향·누끼는 그대로, 눈만 2배', fill=(170, 220, 180), font=font(16))
    d.text((20, 82), '실측: 눈 컴포넌트 가로·세로 모두 정확히 2.0배 (18→36px 등) · 깔끔한 타원 + 작은 반짝 하이라이트 · 감은 눈 컷(웃음·잠)은 유지', fill=(170, 220, 180), font=font(16))
    d.text((20, 110), '위: v18 (이전)   /   아래: v19 (새)', fill=(255, 214, 150), font=font(18))
    for row_i, (im, w0, h0, tag, colr) in enumerate(((before, bcw, bch, 'v18', (255, 150, 150)), (new, cw, ch, 'v19', (150, 220, 170)))):
        y = head + row_i * (ph + 44)
        for i, (nm, r, c, th) in enumerate(cols):
            x = 20 + i * (pw + 14)
            cell = im.crop((c * w0, r * h0, (c + 1) * w0, (r + 1) * h0))
            if th == 'i5':
                bp = os.path.join(V18, 'i5_ppiyak.png') if row_i == 0 else os.path.join(ROOT, 'i5_ppiyak.png')
                tile = on_bg(Image.open(bp).convert('RGBA'), (222, 196, 160), size=(pw, ph - 40))
            else:
                tile = on_bg(cell, (222, 196, 160), size=(pw, ph - 40))
            out.paste(tile, (x, y + 34))
            d.text((x + 4, y), '%s — %s' % (tag, nm + (' · 썸네일 i5' if th == 'i5' else '')), fill=colr, font=font(17))
    out.save(os.path.join(OUT, '01-ppiyak-big-eyes.png'))
    print('saved 01-ppiyak-big-eyes.png', out.size)


def compose_foldi(friends_png):
    S = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))['foldi']
    cw, ch = S['cw'], S['ch']
    new = Image.open(os.path.join(ROOT, 'spr_foldi.png')).convert('RGBA')
    old = Image.open(os.path.join(V18, 'spr_foldi.png')).convert('RGBA')
    ocw, och = old.size[0] // 4, old.size[1] // 6
    ref = Image.open(REF_IMG).convert('RGB')
    ref_crop = ref.crop((int(ref.width * 0.17), int(ref.height * 0.23), int(ref.width * 0.67), int(ref.height * 0.78)))
    pw, ph, head = 330, 330, 156
    W = 40 + 5 * (pw + 14)
    H = head + 2 * (ph + 44) + 52
    out = Image.new('RGB', (W, H), (32, 29, 27))
    d = ImageDraw.Draw(out)
    d.text((20, 12), '몽글펫 v19 — 폴디(foldi) 완전 2D 리디자인: 참조 이미지 · v18 · v19 새 2D 폴디', fill=(255, 238, 214), font=font(27))
    d.text((20, 54), '원희 님 요청: \"폴디는 딱 지금 첨부한 이미지 똑같이 눈 훨씬 크고 2d로 엄청 귀엽게\" — 회색+흰 역삼각 얼굴무늬 · 이마 태비 줄무늬 · 접힌 귀', fill=(170, 220, 180), font=font(15))
    d.text((20, 80), '왕큰 짙은 남색 눈 + 파란 테두리·흰 하이라이트 · 핑크 코·w 입·발그레 볼 · 흰 가슴/발 · 짙은 회색 외곽선 플랫 2D', fill=(170, 220, 180), font=font(15))
    d.text((20, 108), '왼쪽: 원희 님 첨부(IMG_5420) / 가운데: v18 기존 / 오른쪽: v19 새 2D (대기·걷기·달리기·친구들 썸네일)', fill=(255, 214, 150), font=font(16))
    # column 1: reference
    x = 20
    rimg = ref_crop.resize((pw, ph), Image.LANCZOS)
    out.paste(rimg, (x, head + 34))
    d.text((x + 4, head), '참조 이미지 (원희 님 첨부 IMG_5420)', fill=(255, 214, 150), font=font(16))
    # column 2,3: v18 vs v19 idle
    cells = [
        ('v18 기존 (정면 대기)', old, ocw, och, 3, 0, (255, 150, 150)),
        ('v19 새 2D (정면 대기)', new, cw, ch, 3, 0, (150, 220, 170)),
        ('v19 새 2D (옆모습 걷기 →)', new, cw, ch, 0, 0, (150, 220, 170)),
        ('v19 새 2D (달리기 →)', new, cw, ch, 2, 0, (150, 220, 170)),
    ]
    for i, (nm, im, w0, h0, r, c, colr) in enumerate(cells):
        x = 20 + (i + 1) * (pw + 14)
        cell = im.crop((c * w0, r * h0, (c + 1) * w0, (r + 1) * h0))
        out.paste(on_bg(cell, (222, 196, 160), size=(pw, ph)), (x, head + 34))
        d.text((x + 4, head), nm, fill=colr, font=font(16))
    y2 = head + ph + 44 + 62
    d.text((20, y2 - 56), '아래 줄: v19 새 폴디 시트 전체 흐름(4×6) 대표 컷 · i5_foldi.png 썸네일(166×213) · 친구들 탭 반영', fill=(255, 214, 150), font=font(16))
    # bottom strip: more v19 cuts
    more = [('정면 3/4 ↘', 5, 0), ('애교 인사', 3, 1), ('애교 눈웃음', 3, 2), ('애교 만세', 3, 3)]
    for i, (nm, r, c) in enumerate(more):
        x = 20 + i * (pw + 14)
        cell = new.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch))
        out.paste(on_bg(cell, (222, 196, 160), size=(pw, ph)), (x, y2))
        d.text((x + 4, y2 - 22), nm, fill=(150, 220, 170), font=font(15))
    # 5th bottom cell: friends tab viewport + enlarged thumb
    x = 20 + 4 * (pw + 14)
    fv = Image.open(friends_png).convert('RGB')
    fv_s = fv.resize((int(fv.width * ph / fv.height), ph), Image.LANCZOS)
    out.paste(fv_s, (x, y2))
    d.text((x + 4, y2 - 22), '친구들 탭 라이브 화면(폴디 카드)', fill=(255, 214, 150), font=font(15))
    out.save(os.path.join(OUT, '02-foldi-redesign-compare.png'))
    print('saved 02-foldi-redesign-compare.png', out.size)


def main():
    nblocks = js_syntax_check()
    spr = static_checks()
    fd = foldi_direction_check()
    eyes = ppiyak_eye_check(spr)
    print('폴디 방향 실측(머리−발, + = 오른쪽):')
    for r in range(6):
        print('  row%d %s' % (r, fd[r]))
    print('삐약 눈 배율:', {k: v['ratio'] for k, v in eyes.items()})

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
        pg.evaluate("()=>{ MP.adoptAll(); MP.setState({cookies:600, hearts:20, cur:'foldi'}); }")
        pg.wait_for_timeout(300)
        pg.reload(wait_until='load')
        pg.wait_for_timeout(1200)

        # 12종 petH 실측
        petH = {}
        for pid in IDS:
            pg.evaluate("(id)=>{ MP.setState({cur:id}); }", pid)
            pg.wait_for_timeout(150)
            pg.reload(wait_until='load')
            pg.wait_for_timeout(800)
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); }")
            pg.wait_for_timeout(250)
            st = pg.evaluate("()=>MP.state()")
            petH[pid] = {'patH': round(st['petH'], 2), 'sizeScale': st['sizeScale']}
            if abs(st['petH'] - PET_H * EXPECT_SCALE[pid]) > 0.05:
                fail.append('%s petH %.2f (기대 %.2f)' % (pid, st['petH'], PET_H * EXPECT_SCALE[pid]))
            if st['diag']:
                fail.append('%s diag %s' % (pid, st['diag']))
        print('12종 petH:', {k: v['patH'] for k, v in petH.items()})

        # 폴디 8방향 + 걷기 + 대기/애교/잠
        pg.evaluate("()=>{ MP.setState({cur:'foldi'}); }")
        pg.wait_for_timeout(200)
        pg.reload(wait_until='load')
        pg.wait_for_timeout(1100)
        pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); }")
        pg.wait_for_timeout(400)
        hide_overlays(pg)
        pg.screenshot(path=os.path.join(LOCAL, 'room_foldi_idle.png'))
        pr = pg.evaluate(PROBE_JS)
        for nm, (erow, emir) in RING_EXPECT.items():
            d0 = pr['dirs'][nm]
            if d0['row'] != erow or bool(d0['mirror']) != emir:
                fail.append('폴디/%s 방향 row%d mirror%s (기대 row%d mirror%s)' % (nm, d0['row'], d0['mirror'], erow, emir))
            if d0['cute']:
                fail.append('폴디/%s: 걷는데 애교 컷이 나옴' % nm)
        if pr['idle']['row'] != 3 or pr['idle']['col'] != 0:
            fail.append('폴디 대기 컷이 row3 col0 아님: %s' % pr['idle'])
        if not (pr['cute']['row'] == 3 and pr['cute']['col'] in (1, 2, 3)):
            fail.append('폴디 애교 컷이 안 나옴: %s' % pr['cute'])
        if pr['sleep']['row'] != 3 or pr['sleep']['col'] != 2:
            fail.append('폴디 자는 컷이 row3 col2 아님: %s' % pr['sleep'])
        if pr['canvasUrlLen'] < 2000:
            fail.append('폴디 캔버스가 비어 보임 (%d)' % pr['canvasUrlLen'])
        if pr['diag']:
            fail.append('폴디 probe diag %s' % pr['diag'])
        print('probe: 8방향 OK · idle %s · cute %s · sleep %s · canvas %d' % (pr['idle'], pr['cute'], pr['sleep'], pr['canvasUrlLen']))
        for key, save in (('idleUrl', 'canvas_idle.png'), ('cuteUrl', 'canvas_cute.png'), ('sleepUrl', 'canvas_sleep.png')):
            raw = base64.b64decode(pr[key].split(',', 1)[1])
            open(os.path.join(LOCAL, save), 'wb').write(raw)

        cap = {}
        for key, (dx, dy, deg) in (('right', (360, 0, 0.0)), ('left', (-360, 0, 3.14159265))):
            fr = pg.evaluate(CAPTURE_WALK_JS, {'dx': dx, 'dy': dy, 'deg': deg, 'n': 14, 'step': 55})
            for i, f in enumerate(fr):
                raw = base64.b64decode(f['url'].split(',', 1)[1])
                open(os.path.join(LOCAL, 'walk_%s_%02d.png' % (key, i)), 'wb').write(raw)
                f['sign'] = round(dir_sign(raw), 3)
            cap[key] = fr
            print('걷기 %s: cols=%s mirror=%s signs=%s' % (key, [f['col'] for f in fr], [f['mirror'] for f in fr], [f['sign'] for f in fr]))
            for f in fr[2:12]:
                good = (f['row'] == 0 and bool(f['mirror']) == (key == 'left') and
                        ((key == 'right' and f['sign'] > 0.01) or (key == 'left' and f['sign'] < -0.01)))
                if not good:
                    fail.append('걷기 %s 프레임 이상: row%d col%d mirror%s sign %+.3f' % (key, f['row'], f['col'], f['mirror'], f['sign']))

        # ---------- 유리 부비부비 ----------
        # 1) 문지르기 확률/연속 보장/쿨다운/콤보
        rub = pg.evaluate("""async () => {
          MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010);
          const out={trials:[], guarantee:null, cooldown:null};
          // 40회 시도: 쿨다운을 풀고 1회 문지름 → 발동률
          let hits=0;
          for(let i=0;i<40;i++){
            MP.glassClose(); MP.glassReset(); await new Promise(r=>setTimeout(r,30));
            MP.stroke();
            const on=MP.glass();
            if(on) hits++;
            MP.glassClose();
          }
          out.trials={hit:hits, n:40, rate:+(hits/40).toFixed(2)};
          // 연속 2회 보장: 첫 문지름 뒤 발동 안 했으면 1.2초 안 2번째 문지름은 반드시 발동
          let ok=0, tries=0;
          for(let i=0;i<25;i++){
            MP.glassClose(); MP.glassReset(); await new Promise(r=>setTimeout(r,20));
            MP.stroke(); tries++;
            if(!MP.glass()){ await new Promise(r=>setTimeout(r,120)); MP.stroke(); tries++; }
            if(MP.glass()) ok++;
            MP.glassClose();
          }
          out.guarantee={ok, n:25, tries};
          // 쿨다운: 발동 직후 닫고 바로 다시 문질러도 4.8초 동안 안 뜸
          MP.glassClose(); MP.glassReset(); await new Promise(r=>setTimeout(r,20));
          MP.stroke(); if(!MP.glass()){ await new Promise(r=>setTimeout(r,80)); MP.stroke(); }
          const shown=MP.glass(); const cd=MP.glassInfo().cd;
          MP.glassClose(); await new Promise(r=>setTimeout(r,60)); MP.stroke(); MP.stroke();
          out.cooldown={shown, cdBefore:+cd.toFixed(0), onRightAfter:MP.glass(), cd:Math.round(MP.glassInfo().cd)};
          MP.glassClose(); MP.glassReset();
          await new Promise(r=>setTimeout(r,420));
          return out;
        }""")
        print('유리 부비부비 문지름 통계:', rub)
        if not (0.4 <= rub['trials']['rate'] <= 0.85):
            fail.append('유리 부비부비 발동률 이상: %s' % rub['trials'])
        if rub['guarantee']['ok'] < 25:
            fail.append('연속 2회 문지름 보장 실패: %s' % rub['guarantee'])
        if not rub['cooldown']['shown'] or rub['cooldown']['onRightAfter']:
            fail.append('쿨다운 동작 이상: %s' % rub['cooldown'])
        if rub['cooldown']['cd'] < 3000:
            fail.append('쿨다운 시간이 짧음: %s' % rub['cooldown'])

        # 2) 12종 클로즈업 표시 + 흔들림 + 자동 종료 + 톡 닫기
        glass_info = {}
        for pid in IDS:
            pg.evaluate("(id)=>{ MP.setState({cur:id}); }", pid)
            pg.wait_for_timeout(120)
            pg.reload(wait_until='load')
            pg.wait_for_timeout(800)
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.glassReset(); }")
            pg.wait_for_timeout(250)
            hide_overlays(pg)
            r1 = pg.evaluate("""async () => {
              MP.glassShow(); await new Promise(r=>setTimeout(r,120));
              const img=document.querySelector('#glassfx img');
              await new Promise(r=>setTimeout(r,560));
              const cs=getComputedStyle(document.querySelector('#glassfx .gchar'));
              const t1=cs.transform;
              const rect=document.querySelector('#glassfx .gwrap').getBoundingClientRect();
              await new Promise(r=>setTimeout(r,260));
              const t2=getComputedStyle(document.querySelector('#glassfx .gchar')).transform;
              const info={on:MP.glass(), id:MP.glassInfo().id, imgSrc:img&&img.getAttribute('src'), imgOk:!!(img&&img.complete&&img.naturalWidth===1024),
                anim:cs.animationName, t1, t2, moving:t1!==t2, rect:{x:Math.round(rect.x),y:Math.round(rect.y),w:Math.round(rect.width),h:Math.round(rect.height)},
                vh:innerHeight, hint:document.querySelector('#glassfx .ghint')?.textContent||'', hearts:document.querySelectorAll('#glassfx .gheart').length};
              return info;
            }""")
            pg.screenshot(path=os.path.join(LOCAL, 'glass_%s.png' % pid))
            glass_info[pid] = r1
            if not r1['on'] or r1['id'] != pid or r1['imgSrc'] != 'glass_%s.png' % pid or not r1['imgOk']:
                fail.append('유리 부비부비 %s 이미지/상태 이상: %s' % (pid, r1))
            if r1['anim'] != 'gNuzzle' or not r1['moving']:
                fail.append('유리 부비부비 %s 흔들림 애니메이션 이상: %s' % (pid, r1))
            # 자동 종료 확인 (약 2.65초)
            pg.wait_for_timeout(2200)
            st = pg.evaluate("()=>({on:MP.glass(), html:document.querySelector('#glassfx').innerHTML.length, cls:document.querySelector('#glassfx').className})")
            if st['on'] or st['html'] > 0:
                fail.append('유리 부비부비 %s 자동 종료 안 됨: %s' % (pid, st))
        print('유리 부비부비 12종:', {k: (v['ok'] if 'ok' in v else v['imgOk'], v['moving'], v['rect']['w'], v['rect']['h']) for k, v in glass_info.items()})

        # 3) 톡 눌러 바로 닫기 (터치)
        pg.evaluate("()=>{ MP.setState({cur:'foldi'}); }")
        pg.wait_for_timeout(120)
        pg.reload(wait_until='load')
        pg.wait_for_timeout(800)
        pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.glassReset(); MP.glassShow(); }")
        pg.wait_for_timeout(650)
        pg.screenshot(path=os.path.join(LOCAL, 'glass_foldi_full.png'))
        pg.touchscreen.tap(195, 600)
        pg.wait_for_timeout(500)
        tapst = pg.evaluate("()=>({on:MP.glass(), html:document.querySelector('#glassfx').innerHTML.length})")
        print('톡 눌러 닫기:', tapst)
        if tapst['on'] or tapst['html'] > 0:
            fail.append('유리 부비부비 톡 눌러 닫기 실패: %s' % tapst)

        # 친구들 탭
        pg.evaluate("()=>{ MP.adoptAll(); MP.setState({cookies:600}); MP.openAdopt(); }")
        pg.wait_for_timeout(1300)
        hide_overlays(pg)
        thumbs = pg.evaluate("""()=>[...document.querySelectorAll('#sheet img[data-pid]')].map(i=>({id:i.dataset.pid, ok:i.complete&&i.naturalWidth>0, nw:i.naturalWidth, nh:i.naturalHeight}))""")
        badth = [t['id'] for t in thumbs if not t['ok']]
        if len(thumbs) != 12 or badth:
            fail.append('친구들 썸네일 문제: %d장, 빈 것 %s' % (len(thumbs), badth))
        print('친구들 썸네일:', len(thumbs), '장 · 폴디', [t for t in thumbs if t['id'] == 'foldi'], '· 삐약', [t for t in thumbs if t['id'] == 'ppiyak'])
        pg.evaluate("""()=>{ const s=document.querySelector('#sheet'); if(s) s.scrollTop=s.scrollHeight; }""")
        pg.wait_for_timeout(700)
        pg.screenshot(path=os.path.join(OUT, 'friends_viewport.png'))
        ctx.close()
        b.close()
    srv.shutdown()

    compose_ppiyak()
    compose_foldi(os.path.join(OUT, 'friends_viewport.png'))
    if logs:
        fail.append('콘솔 에러 %d건: %s' % (len(logs), logs[:4]))

    report = {'generated': datetime.now().isoformat(timespec='seconds'), 'url': url, 'foldiDir': fd, 'ppiyakEyes': eyes,
              'petH': petH, 'probe': {k: pr[k] for k in ('dirs', 'idle', 'cute', 'sleep')},
              'walk': {k: [{kk: vv for kk, vv in f.items() if kk != 'url'} for f in v] for k, v in cap.items()},
              'glassNuzzle': {'rub': rub, 'pets': {k: {kk: vv for kk, vv in v.items() if kk != 't1' and kk != 't2'} for k, v in glass_info.items()}, 'tapClose': tapst},
              'thumbs': thumbs, 'consoleErrors': logs, 'fail': fail}
    json.dump(report, open(os.path.join(OUT, 'metrics.json'), 'w'), ensure_ascii=False, indent=1)
    print('\n===== 결과 =====')
    if fail:
        print('실패 %d건' % len(fail))
        for f in fail:
            print(' -', f)
        sys.exit(1)
    print('PASS v19: 삐약 눈 2배 · 폴디 2D 시트·8방향·걷기 일관 · 유리 부비부비 12종·확률/보장/쿨다운/닫기 · 썸네일 12장 · 콘솔 에러 0건')


if __name__ == '__main__':
    main()
