#!/usr/bin/env python3
"""몽글펫 v20 QA — 헬로펫 병아리 리서치 반영 삐약(ppiyak) 외형·크기·전용 행동·유리 부비부비 검증.

① 정적: JS 문법 · sw.js mongeul-v20 · (v20) 표기 · PET_BASE_H 78 · 다른 11종 sizeScale 유지
   · ppiyak sizeScale 0.58 · v16 500쿠키 1회 지급 유지 · THUMB_DIM.ppiyak = i5 크기
   · spr_ppiyak.png 4×6 · glass_ppiyak.png 1024×1024 RGBA · art_src_v15/ppiyak_*.png
② 시트 실측: 24컷 비어있지 않음 · 0·1·2·5행 부리(오른쪽/우상향/우하향) 방향 일관성
③ 로컬 390×844: 12종 petH · 삐약 8방향 링 · 걷기 →/← 연속 프레임(방향·좌우 번갈기 없음)
   · 뒤뚱 보행(틸트·바운스 실측, 폴디 대비) · 가만히 아이들 리액션(쪼기·삐약!·뿅!) · 잠/깜빡임
   · 유리 부비부비 발동 · 콘솔 에러 0
④ 산출물: 01-research-summary-compare.png · 02-ppiyak-sheet-v20.png · 03-ppiyak-room-scale.png · 04-ppiyak-live-behavior.png

사용: python3 tools/qa_v20.py [out_dir]
"""
import base64, functools, http.server, io, json, os, re, socketserver, subprocess, sys, threading
from datetime import datetime

SYSROOT = '/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = SYSROOT + ':' + os.environ.get('LD_LIBRARY_PATH', '')

from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARGS = [a for a in sys.argv[1:] if not a.startswith('--')]
OUT = os.path.abspath(ARGS[0] if ARGS else '/workspace/downloads/mongeul-v20-20261219')
LOCAL = os.path.join(OUT, 'qa_local')
TMP = '/workspace/tmp/mongeul-v20'
os.makedirs(LOCAL, exist_ok=True)
VW, VH = 390, 844
IDS = ['cloud', 'cheese', 'bori', 'mong', 'mochi', 'pong', 'lulu', 'hodu', 'byeol', 'goldi', 'foldi', 'ppiyak']
FONT_KR = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf'
FONT_B = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Bold.ttf'
fail, notes = [], []
EXPECT_SCALE = {'cloud': 1.0, 'cheese': 1.0, 'bori': 1.12, 'mong': 1.03, 'mochi': 0.97, 'pong': 0.90,
                'lulu': 1.0, 'hodu': 0.912, 'byeol': 1.0, 'goldi': 1.35, 'foldi': 0.98, 'ppiyak': 0.58}
PET_H = 78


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
    if "const C = 'mongeul-v20';" not in sw:
        fail.append('sw.js 캐시 버전이 mongeul-v20가 아님')
    for old in ('mongeul-v15', 'mongeul-v16', 'mongeul-v17', 'mongeul-v18', 'mongeul-v19'):
        if old in sw:
            fail.append('sw.js에 %s가 남아 있음' % old)
    for pid in IDS:
        if "./glass_%s.png" % pid not in sw:
            fail.append('sw.js precache에 glass_%s.png 없음' % pid)
    if '(v20)' not in html:
        fail.append('설정 화면 (v20) 표기 없음')
    for key in ('mongeul_gift_v16_500', 'v16Gift', '쿠키 500개 선물'):
        if key not in html:
            fail.append('v16 쿠키 선물 코드가 사라짐: %s' % key)
    for pid, want in EXPECT_SCALE.items():
        mm = re.search(r"%s:\{name:'[^']+',kind:'[^']+',price:\d+,toy:'[^']+',accent:'#[0-9a-f]+',sizeScale:([0-9.]+)" % pid, html)
        if not mm:
            fail.append('%s sizeScale 항목을 못 찾음' % pid)
        elif abs(float(mm.group(1)) - want) > 1e-6:
            fail.append('%s sizeScale %s (기대 %s)' % (pid, mm.group(1), want))
    if 'const PET_BASE_H = 78;' not in html:
        fail.append('PET_BASE_H 78 아님')
    if "ppiyak:{name:'삐약',kind:'병아리',price:70" not in html:
        fail.append('삐약 이름/가격(70) 설정 변경됨')
    for key in ('chickIdleTick', 'chickWaddleTilt', 'chickIdleCol', 'chickBeep', "picks:['삐약! 높아!'"):
        if key not in html:
            fail.append('v20 삐약 전용 코드 누락: %s' % key)
    # spread: 다른 11종 동작 파라미터 불변 확인(대표 상수)
    for key in ("const ROAM_TURN=2.9;", "const PET_BASE_H = 78;", "const BASE_SCALE = PET_BASE_H/108;"):
        if key not in html:
            fail.append('기존 모션 상수 변경: %s' % key)
    meta = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))
    S = meta['ppiyak']
    sheet = Image.open(os.path.join(ROOT, 'spr_ppiyak.png')).convert('RGBA')
    if sheet.size != (S['cw'] * 4, S['ch'] * 6):
        fail.append('spr_ppiyak.png 크기 %s (4×6 격자 아님 %s)' % (sheet.size, (S['cw'] * 4, S['ch'] * 6)))
    i5 = Image.open(os.path.join(ROOT, 'i5_ppiyak.png')).convert('RGBA')
    m = re.search(r"ppiyak:\[(\d+),(\d+)\]", html)
    if not m or (int(m.group(1)), int(m.group(2))) != i5.size:
        fail.append('THUMB_DIM.ppiyak %s ≠ i5_ppiyak.png %s' % (m.groups() if m else None, i5.size))
    gi = Image.open(os.path.join(ROOT, 'glass_ppiyak.png'))
    if gi.size != (1024, 1024) or gi.mode != 'RGBA':
        fail.append('glass_ppiyak.png %s %s (1024×1024 RGBA 기대)' % (gi.size, gi.mode))
    if gi.convert('RGBA').split()[3].getbbox() is None:
        fail.append('glass_ppiyak.png 가 비어 있음')
    for f in ('ppiyak_sheet.png', 'ppiyak_down.png'):
        if not os.path.exists(os.path.join(ROOT, 'art_src_v15', f)):
            fail.append('art_src_v15/%s 없음' % f)
    return S, sheet, i5


# ------------------------------------------------------------------ ② sheet measurements
def cell_dir_metrics(sheet, S):
    """각 컷의 위쪽 62% 안의 주황(부리) 무게중심 x − 몸통 중심 x (몸 너비로 정규화). + = 오른쪽."""
    cw, ch = S['cw'], S['ch']
    out = {}
    for r in range(6):
        row = []
        for c in range(4):
            cell = np.asarray(sheet.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch))).astype(int)
            a = cell[..., 3] > 60
            ys, xs = np.where(a)
            if len(xs) == 0:
                row.append(None); continue
            y0, y1 = ys.min(), ys.max(); x0, x1 = xs.min(), xs.max()
            orange = a & (cell[..., 0] > 200) & (cell[..., 1] > 120) & (cell[..., 1] < 200) & (cell[..., 2] < 110)
            top = orange & (np.arange(cell.shape[0])[:, None] < y0 + (y1 - y0) * 0.66)
            oy, ox = np.where(top)
            bx = (x0 + x1) / 2.0
            w = (x1 - x0)
            val = float((ox.mean() - bx) / w) if len(ox) else None
            row.append({'orange_x': val, 'fill': round(float(a.sum()) / (cw * ch), 3), 'bbox_w': int(w), 'bbox_h': int(y1 - y0)})
        out[r] = row
    return out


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

WADDLE_JS = """async () => {
  MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.stopCute();
  await new Promise(r=>setTimeout(r,200));
  MP.setAngle(0); MP.goTo(560+380,1010,150);
  const out=[];
  const el=document.querySelector('#motion');
  for(let i=0;i<22;i++){
    await new Promise(r=>setTimeout(r,45));
    let tilt=0, ty=0, sy=1;
    try{ const m=new DOMMatrix(el.style.transform); tilt=Math.atan2(m.b,m.a)*180/Math.PI; ty=m.f; sy=m.d; }catch(e){}
    out.push({row:MP.animState().row, col:MP.animState().col, tilt:+tilt.toFixed(2), ty:+ty.toFixed(2), sy:+sy.toFixed(4)});
  }
  MP.stopAll();
  return out;
}"""

RING_EXPECT = {'→': (0, False), '↘': (5, False), '↓': (4, False), '↙': (5, True),
               '←': (0, True), '↖': (1, True), '↑': (1, False), '↗': (1, False)}

SEED = {
    'v': 3, 'cookies': 120, 'hearts': 7, 'cur': 'mong',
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
      document.querySelector('#bubble').classList.remove('on'); const p=document.querySelector('#petwrap'); p.style.visibility='visible'; }""")


def dir_sign(png_bytes):
    im = Image.open(io.BytesIO(png_bytes)).convert('RGBA')
    a = np.asarray(im.split()[3]) > 40
    h = a.shape[0]
    ty, tx = np.where(a[:int(h * 0.38), :])
    by, bx = np.where(a[int(h * 0.72):, :])
    if len(tx) == 0 or len(bx) == 0:
        return 0.0
    return float((tx.mean() - bx.mean()) / im.width)


def dir_sign_color(png_bytes):
    im = Image.open(io.BytesIO(png_bytes)).convert('RGBA')
    cell = np.asarray(im).astype(int)
    a = cell[..., 3] > 60
    ys, xs = np.where(a)
    if len(xs) == 0:
        return 0.0, 0.0
    y0, y1 = ys.min(), ys.max(); x0, x1 = xs.min(), xs.max()
    orange = a & (cell[..., 0] > 200) & (cell[..., 1] > 120) & (cell[..., 1] < 200) & (cell[..., 2] < 110)
    top = orange & (np.arange(cell.shape[0])[:, None] < y0 + (y1 - y0) * 0.66)
    oy, ox = np.where(top)
    if len(ox) == 0:
        return 0.0, 0.0
    bx = (x0 + x1) / 2.0; w = (x1 - x0)
    return float((ox.mean() - bx) / w), float(w / im.width)


def blob_height_css(pg):
    """petwrap 스크린샷에서 실제 몸(불투명 픽셀) 높이(CSS px) 실측"""
    raw = pg.evaluate("""()=>{ const r=document.querySelector('#petwrap').getBoundingClientRect();
        return {x:r.x,y:r.y,w:r.width,h:r.height}; }""")
    clip = {'x': max(0, raw['x'] - 20), 'y': max(0, raw['y'] - 20), 'width': raw['w'] + 40, 'height': raw['h'] + 40}
    shot = pg.screenshot(clip=clip)
    im = Image.open(io.BytesIO(shot)).convert('RGB')
    a = np.asarray(im).astype(int)
    # 배경(따뜻한 베이지/붉은 벽지 등)과 구별: 삐약 = 노랑/주황/짙은올리브, 폴디=회색/흰/남색
    # 대신 캔버스 반투명 사각 대신 drop-shadow를 배제하기 위해 'petwrap의 #petcv 캔버스'만 캡처
    return raw, im


def get_visible_height_from_canvas(png_bytes, kind='yellow'):
    im = Image.open(io.BytesIO(png_bytes)).convert('RGBA')
    a = np.asarray(im.split()[3]) > 60
    ys, xs = np.where(a)
    if len(ys) == 0:
        return 0.0, 0.0
    return float(ys.max() - ys.min() + 1), float(xs.max() - xs.min() + 1)


# ------------------------------------------------------------------ compose helpers
def bg_img(w, h, col=(24, 22, 26)):
    return Image.new('RGB', (w, h), col)


def paste_fit(canvas, im, box, bg=(222, 196, 160), radius=10):
    x, y, w, h = box
    tile = Image.new('RGB', (w, h), bg)
    im = im.convert('RGBA')
    sc = min(w / im.width, h / im.height)
    r = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.LANCZOS)
    tile.paste(r, ((w - r.width) // 2, (h - r.height) // 2), r)
    canvas.paste(tile, (x, y))
    return (x, y, w, h)


def text(d, xy, s, sz=20, col=(235, 232, 228), bold=False, anchor=None):
    d.text(xy, s, font=font(sz, bold), fill=col, anchor=anchor)


def compose_01(S, sheet, i5, out_path):
    """헬로펫 병아리 리서치 요약 + v19 vs v20 비교."""
    v19 = os.path.join(TMP, 'v19_backup')
    os.makedirs(v19, exist_ok=True)
    for f in ('spr_ppiyak.png', 'i5_ppiyak.png', 'glass_ppiyak.png'):
        if not os.path.exists(os.path.join(v19, f)):
            raw = subprocess.check_output(['git', '-C', ROOT, 'show', 'HEAD:' + f])
            open(os.path.join(v19, f), 'wb').write(raw)
    spr19 = Image.open(os.path.join(v19, 'spr_ppiyak.png')).convert('RGBA')
    m19 = json.loads(subprocess.check_output(['git', '-C', ROOT, 'show', 'HEAD:spr.json']).decode())['ppiyak']
    cw19, ch19 = m19['cw'], m19['ch']

    def c19(r, c):
        return spr19.crop((c * cw19, r * ch19, (c + 1) * cw19, (r + 1) * ch19))

    def c20(r, c):
        return sheet.crop((c * S['cw'], r * S['ch'], (c + 1) * S['cw'], (r + 1) * S['ch']))

    W, H = 1600, 1900
    im = bg_img(W, H, (26, 24, 28))
    d = ImageDraw.Draw(im)
    text(d, (40, 30), '몽글펫 v20 — 헬로펫(Hello Pet) 병아리 리서치 요약 & v19 → v20 삐약 비교', 34, (255, 224, 120), True)
    text(d, (40, 80), '출처: :3 Hellopet 공식 유튜브 “10분 내에 헬로펫 병아리 100개 알까기 | Hatch 100 Hellopet Eggs in 10 minutes”(영상 썸네일·자동 스틸 3장) · 사용자 제공 IMG_5419 · 나무위키/공식 앱 소개', 17, (180, 176, 170))

    y = 120
    text(d, (40, y), '① 실제 헬로펫 병아리 모습 (공식 영상 프레임)', 24, (255, 224, 120), True)
    y += 40
    # --- research reference crops
    ref1 = Image.open(os.path.join(TMP, 't_6tpChDt_148_maxresdefault.jpg'))
    ref2 = Image.open(os.path.join(TMP, 'v_maxres3.jpg'))
    rc1 = ref1.crop((900, 40, 1280, 400)).resize((380, 360), Image.LANCZOS)      # 옆모습 노랑 + 정면 검정
    rc2 = ref2.crop((470, 235, 650, 345)).resize((450, 275), Image.LANCZOS)      # 옆모습 노랑·하양 3마리
    rc3 = ref2.crop((500, 305, 660, 530)).resize((256, 360), Image.LANCZOS)      # 부화 직후 검정 클로즈업
    rc4 = ref1.crop((470, 520, 860, 700)).resize((390, 180), Image.LANCZOS)      # 전체뷰: 달걀·하양·검정·노랑
    im.paste(rc1, (40, y)); im.paste(rc2, (440, y)); im.paste(rc3, (910, y)); im.paste(rc4, (1186, y))
    text(d, (40, y + 364), '확대컷: 노랑 옆모습 · 검정 정면 · 점눈·다이아 부리', 13, (190, 186, 180))
    text(d, (440, y + 279), '옆모습: 점눈 1개 · 부리 돌출 · 몸통 안쪽 U자 날개선 · 3발가락 발', 13, (190, 186, 180))
    text(d, (910, y + 364), '부화 클로즈업: 흰 하이라이트 점눈 · 주황 사각 부리', 13, (190, 186, 180))
    text(d, (1186, y + 184), '전체뷰(420×720 화면): 병아리 35px = 높이 4.9%', 13, (190, 186, 180))
    # pig on bench for ratio
    pig = Image.open(os.path.join(TMP, 'f2_bench_area.png')).resize((330, 289), Image.LANCZOS)
    im.paste(pig, (1186, y + 210))
    text(d, (1186, y + 504), '앉은 돼냥이 58px → 병아리 = 0.60배', 13, (190, 186, 180))

    y += 480
    text(d, (40, y), '② 리서치에서 확인한 특징 → v20 구현', 24, (255, 224, 120), True)
    y += 40
    lines = [
        '• 실루엣: 머리·몸통이 하나로 이어진 달걀/물방울형(배가 가장 넓음), 정수리에 작은 깃털 솔 → v20 24컷 전부 동일 실루엣 + 작은 솔',
        '• 눈: 얼굴 위쪽의 작은 검은 점눈 + 왼쪽 위 흰 하이라이트, 간격 ≈ 몸 너비의 1/3 (큰 눈·속눈썹 없음) → 점눈 지름 0.092 단위(몸 높이=1)로 재현',
        '• 부리: 눈 사이 아래 작은 주황 다이아몬드(입 벌린 컷은 아래가 벌어짐) · 볼터치 없음 → #F2A424 다이아 부리, 볼터치 제거',
        '• 날개/발: 옆모습은 몸 안쪽 U자(갈고리) 선 하나, 정면은 날개 없음, 발은 주황 3발가락의 짧은 발 2개 → 그대로 반영',
        '• 색·외곽선: 플랫한 버터 노랑 #FCE06C + 짙은 올리브 외곽선 #6A5618 (얇게), 그림자 최소 → 플랫 2D로 새로 그림(원본 픽셀 복사 없음)',
        '• 전체 방 크기: 9:16 화면 720px 중 병아리 35px(4.9%), 앉은 돼냥이 58px의 0.60배 → 삐약 sizeScale 0.72 → 0.58 (폴디 0.98의 약 0.6배, 터치 판정 88×88 유지)',
    ]
    for s in lines:
        text(d, (44, y), s, 18, (228, 226, 222)); y += 30

    # --- v19 vs v20 comparison
    y += 16
    text(d, (40, y), '③ v19(이전) vs v20(새 헬로펫 병아리) — 정면 대기 · 옆모습 걷기 · 정면 걷기 · 썸네일 · 유리 부비부비', 24, (255, 224, 120), True)
    y += 46
    rows = [
        ('정면 대기 (row3 c0)', c19(3, 0), c20(3, 0)),
        ('옆모습 걷기 → (row0 c1)', c19(0, 1), c20(0, 1)),
        ('정면 걷기 ↓ (row4 c1)', None, c20(4, 1)),
        ('썸네일 i5_ppiyak.png', Image.open(os.path.join(v19, 'i5_ppiyak.png')), i5),
        ('유리 부비부비 glass_ppiyak.png', Image.open(os.path.join(v19, 'glass_ppiyak.png')), Image.open(os.path.join(ROOT, 'glass_ppiyak.png'))),
    ]
    tw, th = 250, 260
    for i, (label, a, b) in enumerate(rows):
        cx = 40 + i * 310
        text(d, (cx, y), label, 16, (200, 196, 190), True)
        text(d, (cx, y + 24), 'v19', 15, (160, 156, 150)); text(d, (cx + 125, y + 24), 'v20', 15, (255, 224, 120))
        if a is not None:
            paste_fit(im, a, (cx, y + 46, 120, th), (214, 190, 158))
        else:
            tile = Image.new('RGB', (120, th), (214, 190, 158)); im.paste(tile, (cx, y + 46)); text(d, (cx + 34, y + 150), '세로 걷기\n없음', 14, (120, 100, 80))
        paste_fit(im, b, (cx + 128, y + 46, 120, th), (214, 190, 158))

    # footer notes
    y2 = y + 46 + th + 22
    text(d, (40, y2), 'v20 핵심: 점눈(작게)+다이아 부리+플랫 노랑+올리브 외곽선 · 옆모습 U자 날개선 · 꼬리·솔 재현 · 정면 3/4 걷기(row5)도 새로 벡터 드로잉 · 유리 부비부비도 같은 디자인으로 교체', 17, (190, 220, 180))
    text(d, (40, y2 + 30), '삐약 전용 행동(v20): 통통 스킵 + 좌우 뒤뚱 보행(틸트 ±5.4°, 바운스 ±5.2% 몸높이, 1.18배 빠른 보폭) · 가만히 있을 때 “콕콕 쪼기” · “삐약!” 날개파닥 · “뿅!” 제자리 점프', 17, (190, 220, 180))
    # crop bottom
    im = im.crop((0, 0, W, max(1100, y2 + 70)))
    im.save(out_path)
    print('saved', out_path, im.size)


def compose_02(S, sheet, out_path):
    cw, ch = S['cw'], S['ch']
    LM = 330
    W = LM + cw * 4 + 30
    H = ch * 6 + 110
    im = bg_img(W, H, (30, 27, 28))
    d = ImageDraw.Draw(im)
    text(d, (24, 18), '몽글펫 v20 삐약(ppiyak) spr_ppiyak.png — 4×6 = 24컷 (헬로펫 병아리 스타일, 벡터 드로잉)', 25, (255, 224, 120), True)
    rows = [('0행', '옆모습 걷기 →', 'col0→3 · 오른쪽'),
            ('1행', '3/4 뒷모습 ↗', '오른쪽 위 · 뒤통수'),
            ('2행', '달리기·점프 →', 'col0→3 · 오른쪽'),
            ('3행', '정면 대기·애교', 'c0 대기 c1 삐약 c2 눈감음 c3 환호'),
            ('4행', '정면 걷기 ↓', '아래 · 좌우 뒤뚱'),
            ('5행', '정면 3/4 걷기 ↘', '오른쪽 아래 3/4')]
    for r in range(6):
        y = 76 + r * ch
        dark = (r % 2 == 0)
        bgc = (58, 47, 40) if dark else (150, 122, 96)
        for c in range(4):
            x = LM + c * cw
            tile = Image.new('RGB', (cw - 8, ch - 8), bgc)
            cellc = sheet.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch))
            sc = min((cw - 12) / cw, (ch - 12) / ch)
            cc = cellc.resize((int(cw * sc), int(ch * sc)), Image.LANCZOS)
            tile.paste(cc, ((cw - 8 - cc.width) // 2, (ch - 8 - cc.height) // 2), cc)
            im.paste(tile, (x + 4, y + 4))
        text(d, (20, y + 150), rows[r][0], 26, (255, 224, 120), True)
        text(d, (20, y + 186), rows[r][1], 21, (240, 236, 228), True)
        text(d, (20, y + 216), rows[r][2], 14, (170, 166, 160))
    text(d, (24, H - 32), 'cw=%d ch=%d bh=%d · acc=(%.4f, %.4f) · 흰 배경 누끼 제거(투명) · 0·1·2·5행 모두 오른쪽/오른쪽 위·아래를 봄 · 짝수 행 어두운 배경 / 홀수 행 중간 배경으로 누끼 확인' % (cw, ch, S['bh'], S['acc'][0], S['acc'][1]), 15, (170, 200, 170))
    im.save(out_path)
    print('saved', out_path, im.size)


def main():
    S, sheet, i5 = static_checks()
    dirs_m = cell_dir_metrics(sheet, S)
    print('시트 방향 실측(주황 부리 무게중심 x − 몸 중심, + = 오른쪽):')
    for r in range(6):
        print('  row%d %s' % (r, [None if v is None else round(v['orange_x'], 3) if v['orange_x'] is not None else None for v in dirs_m[r]]))
    # 24컷 비어있지 않음
    for r in range(6):
        for c in range(4):
            if dirs_m[r][c] is None or dirs_m[r][c]['fill'] < 0.12:
                fail.append('row%d col%d 컷이 비어 있음 %s' % (r, c, dirs_m[r][c]))
    # 방향: 0·2행 = 오른쪽(+), 1행 = 오른쪽(+), 5행 = 오른쪽 아래(3/4 정면 오른쪽 +), 4행·3행 c0 = 정면(0 근처)
    for r in (0, 1, 2, 5):
        for c in range(4):
            v = dirs_m[r][c]['orange_x'] if dirs_m[r][c] else None
            if v is None or v <= 0.015:
                fail.append('row%d col%d 방향 실측 %s (오른쪽을 봐야 함)' % (r, c, v))
    for c in range(4):
        v = dirs_m[4][c]['orange_x']
        if v is None or abs(v) > 0.06:
            fail.append('row4 col%d 정면 걷기 부리 중심이 정면이 아님 %s' % (c, v))
    v30 = dirs_m[3][0]['orange_x']
    if v30 is None or abs(v30) > 0.05:
        fail.append('row3 col0 정면 대기 부리 중심이 정면이 아님 %s' % v30)

    srv, port = serve(ROOT)
    url = 'http://127.0.0.1:%d/index.html' % port
    logs = []
    metrics = {}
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
        pg.evaluate("()=>{ MP.adoptAll(); MP.setState({cookies:600, hearts:20, cur:'ppiyak'}); }")
        pg.wait_for_timeout(300)
        pg.reload(wait_until='load')
        pg.wait_for_timeout(1200)

        # ---- 12종 petH
        petH = {}
        for pid in IDS:
            pg.evaluate("(id)=>{ MP.setState({cur:id}); }", pid)
            pg.wait_for_timeout(120)
            pg.reload(wait_until='load')
            pg.wait_for_timeout(700)
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); }")
            pg.wait_for_timeout(250)
            st = pg.evaluate("()=>MP.state()")
            petH[pid] = {'petH': round(st['petH'], 2), 'sizeScale': st['sizeScale']}
            if abs(st['petH'] - PET_H * EXPECT_SCALE[pid]) > 0.05:
                fail.append('%s petH %.2f (기대 %.2f)' % (pid, st['petH'], PET_H * EXPECT_SCALE[pid]))
            if st['diag']:
                fail.append('%s diag %s' % (pid, st['diag']))
        metrics['petH'] = petH
        print('12종 petH:', {k: v['petH'] for k, v in petH.items()})

        # ---- ppiyak probe (8방향 / 대기 / 애교 / 잠)
        pg.evaluate("()=>{ MP.setState({cur:'ppiyak'}); }")
        pg.wait_for_timeout(150)
        pg.reload(wait_until='load')
        pg.wait_for_timeout(1000)
        pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.stopCute(); }")
        pg.wait_for_timeout(300)
        hide_overlays(pg)
        pg.screenshot(path=os.path.join(LOCAL, 'room_ppiyak_idle.png'))
        pr = pg.evaluate(PROBE_JS)
        for nm, (erow, emir) in RING_EXPECT.items():
            d0 = pr['dirs'][nm]
            if d0['row'] != erow or bool(d0['mirror']) != emir:
                fail.append('삐약/%s 방향 row%d mirror%s (기대 row%d mirror%s)' % (nm, d0['row'], d0['mirror'], erow, emir))
            if d0['cute']:
                fail.append('삐약/%s: 걷는데 애교 컷이 나옴' % nm)
        if pr['idle']['row'] != 3 or pr['idle']['col'] not in (0, 1):
            fail.append('삐약 대기 컷이 row3 col0(또는 삐약 아이들 col1) 아님: %s' % pr['idle'])
        metrics['probe_idle'] = pr['idle']
        if not (pr['cute']['row'] == 3 and pr['cute']['col'] in (1, 2, 3)):
            fail.append('삐약 애교 컷이 안 나옴: %s' % pr['cute'])
        if pr['sleep']['row'] != 3 or pr['sleep']['col'] != 2:
            fail.append('삐약 잠 컷이 row3 col2 아님: %s' % pr['sleep'])
        if pr['canvasUrlLen'] < 2000:
            fail.append('삐약 캔버스가 비어 보임 (%d)' % pr['canvasUrlLen'])
        if pr['diag']:
            fail.append('삐약 probe diag %s' % pr['diag'])
        for key, save in (('idleUrl', 'canvas_idle.png'), ('cuteUrl', 'canvas_cute.png'), ('sleepUrl', 'canvas_sleep.png')):
            raw = base64.b64decode(pr[key].split(',', 1)[1])
            open(os.path.join(LOCAL, save), 'wb').write(raw)
        print('ppiyak probe: 8방향 OK · idle %s · cute %s · sleep %s' % (pr['idle'], pr['cute'], pr['sleep']))

        # ---- 걷기 →/← 연속 프레임
        cap = {}
        for key, (dx, dy, deg) in (('right', (360, 0, 0.0)), ('left', (-360, 0, 3.14159265))):
            fr = pg.evaluate(CAPTURE_WALK_JS, {'dx': dx, 'dy': dy, 'deg': deg, 'n': 14, 'step': 55})
            for i, f in enumerate(fr):
                raw = base64.b64decode(f['url'].split(',', 1)[1])
                open(os.path.join(LOCAL, 'walk_%s_%02d.png' % (key, i)), 'wb').write(raw)
                f['sign'] = round(dir_sign_color(raw)[0], 3)
            cap[key] = fr
            print('걷기 %s: cols=%s mirror=%s signs=%s' % (key, [f['col'] for f in fr], [f['mirror'] for f in fr], [f['sign'] for f in fr]))
            for f in fr[2:12]:
                good = (f['row'] == 0 and bool(f['mirror']) == (key == 'left') and
                        ((key == 'right' and f['sign'] > 0.01) or (key == 'left' and f['sign'] < -0.01)))
                if not good:
                    fail.append('걷기 %s 프레임 이상: row%d col%d mirror%s sign %+.3f' % (key, f['row'], f['col'], f['mirror'], f['sign']))
        metrics['walk_cols'] = {k: [f['col'] for f in v] for k, v in cap.items()}

        # ---- 뒤뚱 보행(틸트·바운스) 실측: 삐약 vs 폴디
        waddle = {}
        for pid in ('ppiyak', 'foldi'):
            pg.evaluate("(id)=>{ MP.setState({cur:id}); }", pid)
            pg.wait_for_timeout(120)
            pg.reload(wait_until='load')
            pg.wait_for_timeout(900)
            w = pg.evaluate(WADDLE_JS)
            walking = [x for x in w if x['row'] == 0]
            tilts = [abs(x['tilt']) for x in walking]
            tys = [x['ty'] for x in walking]
            waddle[pid] = {'n': len(walking), 'tilt_max': round(max(tilts) if tilts else 0, 2), 'tilt_mean': round(float(np.mean(tilts)) if tilts else 0, 2),
                           'bounce_pp': round((max(tys) - min(tys)) if tys else 0, 2)}
            print('뒤뚱 %s: %s' % (pid, waddle[pid]))
        metrics['waddle'] = waddle
        if waddle['ppiyak']['tilt_max'] < 2.0:
            fail.append('삐약 뒤뚱 틸트가 너무 작음 %s' % waddle['ppiyak'])
        if waddle['ppiyak']['bounce_pp'] <= waddle['foldi']['bounce_pp']:
            notes.append('삐약 바운스 %.2fpx vs 폴디 %.2fpx' % (waddle['ppiyak']['bounce_pp'], waddle['foldi']['bounce_pp']))

        # ---- 삐약 전용 아이들 리액션
        pg.evaluate("()=>{ MP.setState({cur:'ppiyak'}); }")
        pg.wait_for_timeout(120)
        pg.reload(wait_until='load')
        pg.wait_for_timeout(1000)
        pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.stopCute(); }")
        pg.wait_for_timeout(300)
        hide_overlays(pg)
        seen = {}
        shots = {}
        for rnd in range(9):
            pg.evaluate("()=>{ MP.stopAll(); MP.stopCute(); MP.roamHold(999999); MP.teleport(560,1010); MP.chickReset(); }")
            act = None; t0 = 0
            for _ in range(90):     # ~ 2.9초
                pg.wait_for_timeout(30)
                c = pg.evaluate("()=>{ const c=MP.chick(); const a=MP.animState(); const b=document.querySelector('#bubble'); return {act:c.act,col:c.col,row:a.row,acol:a.col,bub:b.classList.contains('on')?b.textContent:'',rig:MP.rig()}; }")
                if c['act'] and act is None:
                    act = c['act']; t0 = 0
                if c['act']:
                    t0 += 30
                    if act == 'peck' and 'peck_mid' not in shots and 120 <= t0 <= 260:
                        pg.screenshot(path=os.path.join(LOCAL, 'chick_peck.png'))
                        shots['peck_mid'] = True
                    if act == 'chirp' and 'chirp' not in shots and c['col'] == 1 and c['bub']:
                        pg.wait_for_timeout(180)
                        pg.screenshot(path=os.path.join(LOCAL, 'chick_chirp.png'))
                        shots['chirp'] = c['bub']
                    if act == 'hop' and 'hop' not in shots and c['col'] == 1 and c['bub']:
                        pg.wait_for_timeout(120)
                        pg.screenshot(path=os.path.join(LOCAL, 'chick_hop.png'))
                        shots['hop'] = c['bub']
                    seen.setdefault(act, {'col1': False, 'bub': '', 'rig_during': False})
                    if c['col'] == 1: seen[act]['col1'] = True
                    if c['bub']: seen[act]['bub'] = c['bub']
                    if any(v > 0 for v in c['rig']['clips'].values()): seen[act]['rig_during'] = True
                elif act is not None:
                    break
            if len(seen) >= 3 and all(v['rig_during'] for v in seen.values()):
                break
        metrics['chick_idle'] = seen
        print('삐약 아이들 리액션 관측:', seen, '| 캡처:', shots)
        for ty in ('peck', 'chirp', 'hop'):
            if ty not in seen:
                notes.append('아이들 리액션 %s 는 이번 실행에서 관측 안 됨(확률 선택)' % ty)
        for ty in ('chirp', 'hop'):
            if ty in seen and not seen[ty]['col1']:
                fail.append('%s 리액션에서 날개 파닥 컷(col1)이 안 나옴' % ty)
        if 'chirp' in seen and not seen['chirp']['bub']:
            fail.append('chirp 리액션에 말풍선이 없음')
        if 'peck' in seen and not seen['peck']['rig_during']:
            fail.append('peck 리액션에서 스프링 동작이 없음')

        # ---- 유리 부비부비 (삐약)
        pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.stopCute(); MP.glassClose(); MP.glassReset(); }")
        pg.wait_for_timeout(250)
        pg.evaluate("()=>{ MP.stroke(); }")
        pg.wait_for_timeout(80)
        if not pg.evaluate("()=>MP.glass()"):
            pg.evaluate("()=>{ MP.stroke(); }")
        pg.wait_for_timeout(700)
        ginfo = pg.evaluate("()=>{ const img=document.querySelector('#glassfx .gchar img'); return {on:MP.glass(), info:MP.glassInfo(), src:img&&img.getAttribute('src'), complete:img&&img.complete, nw:img&&img.naturalWidth, rect:(()=>{const r=document.querySelector('#glassfx .gwrap').getBoundingClientRect(); return {x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height)};})()}; }")
        pg.screenshot(path=os.path.join(LOCAL, 'glass_live.png'))
        metrics['glass'] = ginfo
        print('유리 부비부비:', ginfo)
        if not ginfo['on'] or not ginfo['complete'] or ginfo['nw'] != 1024:
            fail.append('유리 부비부비 발동/이미지 로드 이상: %s' % ginfo)
        pg.wait_for_timeout(1500)
        pg.evaluate("()=>{ MP.glassClose(); MP.glassReset(); }")
        pg.wait_for_timeout(400)

        # ---- 방 안 크기 비교용 스크린샷 (삐약·폴디·골디 같은 자리)
        scale_shots = {}
        for pid in ('ppiyak', 'foldi', 'goldi'):
            pg.evaluate("(id)=>{ MP.setState({cur:id}); }", pid)
            pg.wait_for_timeout(120)
            pg.reload(wait_until='load')
            pg.wait_for_timeout(900)
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.stopCute(); MP.toggleSleep&&0; }")
            pg.wait_for_timeout(500)
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.stopCute(); }")
            pg.wait_for_timeout(260)
            hide_overlays(pg)
            path = os.path.join(LOCAL, 'scale_%s.png' % pid)
            pg.screenshot(path=path)
            r = pg.evaluate("()=>{ const w=document.querySelector('#petwrap').getBoundingClientRect(); const cs=MP.cellSize(); const st=MP.state(); return {wrap:{x:Math.round(w.x),y:Math.round(w.y),w:Math.round(w.width),h:Math.round(w.height)}, cell:cs, petH:st.petH, rect:MP.rect()}; }")
            # 실제 보이는 몸 높이: 캔버스 픽셀 실측
            url2 = pg.evaluate("()=>document.querySelector('#petcv').toDataURL('image/png')")
            raw2 = base64.b64decode(url2.split(',', 1)[1])
            hpx, wpx = get_visible_height_from_canvas(raw2)
            cim = Image.open(io.BytesIO(raw2))
            kcss = r['wrap']['w'] / float(cim.width)       # 캔버스 px → 화면 CSS px (월드 Z·dpr 반영)
            vis_h_css = round(hpx * kcss, 1)
            vis_w_css = round(wpx * kcss, 1)
            scale_shots[pid] = {'wrap': r['wrap'], 'cell': r['cell'], 'petH': r['petH'], 'visible_h': vis_h_css, 'visible_w': vis_w_css, 'touch': {'w': r['rect']['r'] - r['rect']['l'], 'h': r['rect']['b'] - r['rect']['t']}}
            print('크기 %s: %s' % (pid, scale_shots[pid]))
        metrics['scale'] = scale_shots
        tw = scale_shots['ppiyak']['touch']
        if tw['w'] < 87.5 or tw['h'] < 87.5:
            fail.append('삐약 터치 판정이 88×88 CSS px 미만: %s' % tw)
        if abs(scale_shots['ppiyak']['petH'] - PET_H * 0.58) > 0.05:
            fail.append('삐약 petH %.2f (기대 %.2f)' % (scale_shots['ppiyak']['petH'], PET_H * 0.58))

        b.close()
    if logs:
        fail.append('콘솔 에러 %d건: %s' % (len(logs), logs[:3]))
    metrics['console_errors'] = len(logs)
    metrics['generated'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    metrics['dirs'] = dirs_m
    json.dump(metrics, open(os.path.join(OUT, 'metrics.json'), 'w'), ensure_ascii=False, indent=1, default=str)

    # ---- 산출물
    compose_01(S, sheet, i5, os.path.join(OUT, '01-research-summary-compare.png'))
    compose_02(S, sheet, os.path.join(OUT, '02-ppiyak-sheet-v20.png'))
    compose_03(metrics, os.path.join(OUT, '03-ppiyak-room-scale.png'))
    compose_04(metrics, cap, os.path.join(OUT, '04-ppiyak-live-behavior.png'))

    print('\n' + '=' * 60)
    if fail:
        print('QA 실패 %d건' % len(fail))
        for f in fail:
            print(' -', f)
        sys.exit(1)
    print('QA PASS — v20 삐약(헬로펫 병아리) 정적·시트·라이브 검증 통과')
    for n in notes:
        print('  note:', n)


def compose_03(metrics, out_path):
    sc = metrics['scale']
    names = (('ppiyak', '삐약 (sizeScale 0.58)', '헬로펫 병아리'), ('foldi', '폴디 (sizeScale 0.98)', '회색 아기 고양이'), ('goldi', '골디 (sizeScale 1.35)', '큰 황금 강아지'))
    shots = {pid: Image.open(os.path.join(LOCAL, 'scale_%s.png' % pid)).convert('RGB') for pid, _, _ in names}
    W, H = 1650, 1260
    im = bg_img(W, H, (26, 24, 28))
    d = ImageDraw.Draw(im)
    text(d, (36, 22), '몽글펫 v20 — 라이브 390×844 방 안에서 삐약 크기 비율 (폴디·골디와 같은 자리 비교)', 28, (255, 224, 120), True)
    text(d, (36, 64), '측정: 라이브 페이지 390×844(dpr2) · 같은 좌표(560,1010) · 실제 보이는 몸(캔버스 불투명 픽셀) 높이 CSS px · petH=78×sizeScale', 16, (185, 180, 172))
    x = 30
    for pid, nm, sub in names:
        s = shots[pid].resize((292, 632), Image.LANCZOS)
        im.paste(s, (x, 100))
        info = sc[pid]
        text(d, (x, 742), nm, 18, (255, 224, 120), True)
        text(d, (x, 768), '%s · 보이는 몸 %d×%d CSS px' % (sub, round(info['visible_w']), round(info['visible_h'])), 15, (236, 232, 226), True)
        text(d, (x, 792), 'petH %.1f · 터치 판정 %d×%d CSS px' % (info['petH'], info['touch']['w'], info['touch']['h']), 15, (200, 196, 190))
        # zoom crop around pet (device px 780×1688)
        w = info['wrap']
        cx, cy = (w['x'] + w['w'] / 2) * 2, (w['y'] + w['h'] / 2) * 2
        box = (int(max(0, cx - 170)), int(max(0, cy - 170)), int(min(780, cx + 170)), int(min(1688, cy + 170)))
        z = shots[pid].crop(box).resize((292, 292), Image.LANCZOS)
        im.paste(z, (x, 826))
        text(d, (x, 1124), '확대(같은 배율) — 위 크기 실측 기준', 13, (160, 156, 150))
        x += 310
    # right panel: ratios
    px = 30 + 310 * 3 + 10
    a = sc['ppiyak']; b = sc['foldi']; c = sc['goldi']
    text(d, (px, 104), '비율 정리', 22, (255, 224, 120), True)
    lines = [
        '삐약 / 폴디 = %.2f' % (a['visible_h'] / b['visible_h']),
        '삐약 / 골디 = %.2f' % (a['visible_h'] / c['visible_h']),
        '삐약 높이 = 화면(844)의 %.1f%%' % (a['visible_h'] / 844 * 100),
        '폴디 높이 = 화면의 %.1f%%' % (b['visible_h'] / 844 * 100),
        '',
        '헬로펫 공식 영상(420×720) 실측:',
        '· 병아리 35px = 화면 높이 4.9%',
        '· 앉은 돼냥이 58px → 병아리 0.60배',
        '· 강아지 55~65px → 병아리 0.55~0.64배',
        '',
        'v20: sizeScale 0.72 → 0.58',
        '(= 폴디 0.98의 0.59배, 골디 1.35의 0.43배)',
        '터치 판정 최소 88×88 CSS px 유지 ✓',
    ]
    yy = 144
    for ln in lines:
        text(d, (px, yy), ln, 16, (232, 228, 222)); yy += 26
    im.save(out_path)
    print('saved', out_path, im.size)


def compose_04(metrics, cap, out_path):
    # 걷기 연속 프레임 (오른쪽 12 + 왼쪽 12) + 아이들 리액션 + 유리 부비부비
    W, H = 1650, 1140
    im = bg_img(W, H, (26, 24, 28))
    d = ImageDraw.Draw(im)
    text(d, (36, 22), '몽글펫 v20 — 라이브 삐약 걷기(→/←) · 전용 아이들 리액션(삐약!/뿅!/콕콕) · 유리 부비부비', 27, (255, 224, 120), True)
    fs = 120
    for row, key, lab in ((0, 'right', '오른쪽 이동 → (row0 · mirror=false · 부리+발 실측 +)'), (1, 'left', '왼쪽 이동 ← (row0 · mirror=true · 부리+발 실측 −)')):
        y = 70 + row * 180
        text(d, (36, y), lab, 17, (235, 230, 222), True)
        for i, f in enumerate(cap[key][:12]):
            raw = base64.b64decode(f['url'].split(',', 1)[1])
            cellim = Image.open(io.BytesIO(raw)).convert('RGBA')
            tile = Image.new('RGB', (fs, fs), (222, 196, 160))
            r = cellim.resize((fs - 6, int(cellim.height * (fs - 6) / cellim.width)), Image.LANCZOS)
            tile.paste(r, (3, fs - r.height - 2), r)
            x = 36 + i * (fs + 10)
            im.paste(tile, (x, y + 26))
            text(d, (x + 4, y + 26 + fs + 2), 'c%d %+.2f' % (f['col'], f['sign']), 13, (180, 176, 170))
    # live shots: chirp / hop / peck / glass
    y = 450
    text(d, (36, y), '병아리 전용 아이들 리액션 & 유리 부비부비 (라이브 390×844 화면)', 21, (255, 224, 120), True)
    names = [('chick_chirp.png', '삐약! — 날개 파닥 + 말풍선', (120, 860, 660, 1340)), ('chick_hop.png', '뿅! — 제자리 통통 점프', (120, 860, 660, 1340)),
             ('chick_peck.png', '콕콕 — 고개 숙여 쪼기', (120, 900, 660, 1380)), ('glass_live.png', '유리 부비부비 — 새 디자인 클로즈업', (0, 930, 780, 1688))]
    x = 36
    for fn, lab, box in names:
        fp = os.path.join(LOCAL, fn)
        if os.path.exists(fp):
            sh = Image.open(fp).convert('RGB')
            crop = sh.crop(box)
            th = int(300 * crop.height / crop.width)
            crop = crop.resize((300, th), Image.LANCZOS)
            im.paste(crop, (x, y + 34))
            text(d, (x, y + 34 + th + 8), lab, 15, (230, 226, 220), True)
        else:
            text(d, (x, y + 34), '(캡처 없음)', 15, (200, 90, 90))
        x += 310
    # metrics summary
    ci = metrics.get('chick_idle', {})
    wd = metrics.get('waddle', {})
    lines = [
        '실측: 뒤뚱 보행 — 삐약 틸트 최대 %s°·평균 %s°, 상하 바운스 %s px  (폴디 틸트 최대 %s°·바운스 %s px)' % (wd.get('ppiyak', {}).get('tilt_max'), wd.get('ppiyak', {}).get('tilt_mean'), wd.get('ppiyak', {}).get('bounce_pp'), wd.get('foldi', {}).get('tilt_max'), wd.get('foldi', {}).get('bounce_pp')),
        '아이들 리액션 관측: %s   (말풍선: %s)' % (', '.join(ci.keys()), ', '.join('%s="%s"' % (k, v.get('bub', '')) for k, v in ci.items() if v.get('bub'))),
        '걷기 프레임: → %s / ← %s' % (metrics.get('walk_cols', {}).get('right', [])[:12], metrics.get('walk_cols', {}).get('left', [])[:12]),
        '터치 판정(최소 88×88 보장): %s' % metrics.get('scale', {}).get('ppiyak', {}).get('touch'),
    ]
    yy = 806
    for s in lines:
        text(d, (36, yy), s, 16, (200, 225, 195)); yy += 28
    im.save(out_path)
    print('saved', out_path, im.size)


if __name__ == '__main__':
    main()
