#!/usr/bin/env python3
"""몽글펫 v18 QA — 삐약(ppiyak) 2D 만화풍 통통 병아리 리디자인 검증.

① 정적 검사: JS 문법 · sw.js 캐시 mongeul-v18 · (v18) 표기 · PET_BASE_H 78 · 삐약 sizeScale 0.72
   · v16 500쿠키 1회 지급 로직 유지 · 12종 시트 4×6 격자
   · 삐약 시트 방향 실측(0·1·2·5행 부리가 모두 오른쪽, 4행·3행 col0 정면 중앙)
② 로컬 390×844: 삐약 크기 실측(petH 56.16 = 78×0.72) · 터치 88×88 · 8방향 링 매핑
   · 걷기 오른쪽/왼쪽 연속 프레임(row0, mirror) 캔버스 실측 · 대기/애교/잠 컷 · 콘솔 에러 0
③ 산출물: 01-ppiyak-before-after.png · 02-ppiyak-sheet-v18.png (+ qa_local/*.png)
   (03-ppiyak-live-walk.png · 04-friends-thumb-v18.png 는 라이브 캡처 tools/live_v18_capture.py)

사용: python3 tools/qa_v18.py [out_dir] [--before PATH]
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
OUT = os.path.abspath(ARGS[0] if ARGS else '/workspace/downloads/mongeul-v18-20261219')
BEFORE = '/workspace/tmp/mongeul-v18/old_src/spr_ppiyak.png'
for i, a in enumerate(sys.argv):
    if a == '--before' and i + 1 < len(sys.argv):
        BEFORE = sys.argv[i + 1]
LOCAL = os.path.join(OUT, 'qa_local')
os.makedirs(LOCAL, exist_ok=True)
VW, VH = 390, 844
IDS = ['cloud', 'cheese', 'bori', 'mong', 'mochi', 'pong', 'lulu', 'hodu', 'byeol', 'goldi', 'foldi', 'ppiyak']
FONT_KR = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf'
REF_IMG = '/workspace/attachments/2026-12-19/IMG_5419-09517c3c85ed4585bc1ad7020541720c.jpg'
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
    if "const C = 'mongeul-v18';" not in sw:
        fail.append('sw.js 캐시 버전이 mongeul-v18가 아님')
    for old in ("mongeul-v15", "mongeul-v16", "mongeul-v17"):
        if old in sw:
            fail.append('sw.js에 %s가 남아 있음' % old)
    if '(v18)' not in html:
        fail.append('설정 화면 (v18) 표기 없음')
    for key in ('mongeul_gift_v16_500', 'v16Gift', '쿠키 500개 선물'):
        if key not in html:
            fail.append('v16 쿠키 선물 코드가 사라짐: %s' % key)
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
    if 'ppiyak:[195,217]' not in html:
        fail.append('THUMB_DIM.ppiyak 이 195×217 이 아님')
    spr = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))
    for pid in IDS:
        S = spr.get(pid)
        if not S:
            fail.append('spr.json에 %s 없음' % pid); continue
        im = Image.open(os.path.join(ROOT, S['sheet']))
        if im.size != (S['cw'] * 4, S['ch'] * 6):
            fail.append('%s 시트 크기 %s (4×6 격자 아님)' % (pid, im.size))
    # 폴디 v17 반전 규칙 유지 확인(시트 방향 실측)
    foldi_f = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))['foldi']
    fim = Image.open(os.path.join(ROOT, 'spr_foldi.png')).convert('RGBA')
    for row in (0, 1, 5):
        vals = []
        for c in range(4):
            a = np.asarray(fim.crop((c * foldi_f['cw'], row * foldi_f['ch'], (c + 1) * foldi_f['cw'], (row + 1) * foldi_f['ch'])).split()[3]) > 40
            h = a.shape[0]
            ty, tx = np.where(a[:int(h * 0.38), :]); by, bx = np.where(a[int(h * 0.72):, :])
            vals.append(round(float(tx.mean() - bx.mean()) / foldi_f['cw'], 3))
        if any(v < 0.04 for v in vals):
            fail.append('폴디 v17 보정이 깨짐: %d행 %s' % (row, vals))


def ppiyak_direction_check():
    """삐약 시트 방향 실측: 위쪽 절반의 주황 부리 무게중심 − 몸 전체 무게중심 (오른쪽이면 +)."""
    S = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))['ppiyak']
    im = Image.open(os.path.join(ROOT, 'spr_ppiyak.png')).convert('RGBA')
    cw, ch = S['cw'], S['ch']
    a = np.asarray(im).astype(int)
    out = {}
    for r in range(6):
        vals = []
        for c in range(4):
            cell = a[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
            al = cell[:, :, 3] > 40
            ys, xs = np.where(al)
            if len(xs) < 500:
                fail.append('삐약 시트 r%dc%d 컷이 비어 있음' % (r, c)); vals.append(None); continue
            R, G, B = cell[:, :, 0], cell[:, :, 1], cell[:, :, 2]
            orange = al & (R > 200) & (G > 120) & (G < 190) & (B < 120)
            oy, ox = np.where(orange)
            sel = oy < (ys.min() + (ys.max() - ys.min()) * 0.55)
            bx = ox[sel].mean() if sel.sum() else xs.mean()
            vals.append(round(float((bx - xs.mean()) / cw), 3))
        out[r] = vals
    for r in (0, 1, 2, 5):
        if any(v is None or v < 0.015 for v in out[r]):
            fail.append('삐약 시트 %d행 컷이 오른쪽을 보지 않음: %s' % (r, out[r]))
    for c in range(4):
        if out[4][c] is None or abs(out[4][c]) > 0.03:
            fail.append('삐약 시트 4행(정면 걷기) col%d 이 정면이 아님: %s' % (c, out[4][c]))
    if out[3][0] is None or abs(out[3][0]) > 0.03:
        fail.append('삐약 대기 컷(3행 col0)이 정면이 아님: %s' % out[3][0])
    return out


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve(root):
    h = functools.partial(Quiet, directory=root)
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), h)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


MEASURE_JS = """() => {
  const wrap=document.querySelector('#petwrap'), sh=document.querySelector('#petshadow'), bub=document.querySelector('#bubble');
  const r=wrap.getBoundingClientRect(), sr=sh.getBoundingClientRect(), br=bub.getBoundingClientRect();
  const hit=MP.rect(); const st=MP.state();
  return {cur:st.cur, sizeScale:st.sizeScale, petH:st.petH, size:st.size,
    cssW:+r.width.toFixed(1), cssH:+r.height.toFixed(1),
    cell:MP.cellSize(),
    shadow:{w:+(parseFloat(sh.style.width)||0).toFixed(1), h:+(parseFloat(sh.style.height)||0).toFixed(1)},
    hit:{w:+(hit.r-hit.l).toFixed(1), h:+(hit.b-hit.t).toFixed(1)},
    bubbleGap:+(r.top-br.bottom).toFixed(1), bodyH:+st.petH.toFixed(1), diag:st.diag};
}"""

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
    return float((tx.mean() - bx.mean()) / im.width)


def on_bg(cell, bg, pad=0, size=None):
    """RGBA 컷을 배경 위에 합성해 정사각 타일에 넣는다."""
    c = cell.copy()
    if size:
        sc = min((size[0] - 8) / c.width, (size[1] - 8) / c.height)
        c = c.resize((max(1, int(c.width * sc)), max(1, int(c.height * sc))), Image.LANCZOS)
    tile = Image.new('RGBA', (c.width + pad * 2, c.height + pad * 2), bg + (255,))
    tile.alpha_composite(c, (pad, pad))
    return tile.convert('RGB')


def compose_before_after():
    before = Image.open(BEFORE).convert('RGBA')
    new = Image.open(os.path.join(ROOT, 'spr_ppiyak.png')).convert('RGBA')
    S = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))['ppiyak']
    cw, ch = S['cw'], S['ch']
    bcw, bch = before.size[0] // 4, before.size[1] // 6
    ref = Image.open(REF_IMG).convert('RGB')
    ref_crop = ref.crop((315, 1205, 610, 1540)).resize((520, 590), Image.LANCZOS)

    pan_w, pan_h, head_h = 520, 590, 156
    W = 3 * pan_w + 4 * 20
    H = head_h + pan_h + 210 + 20
    out = Image.new('RGB', (W, H), (32, 29, 27))
    d = ImageDraw.Draw(out)
    d.text((20, 14), '몽글펫 v18 — 삐약(ppiyak) 2D 만화풍 통통 병아리 리디자인: 참조 이미지 · v17(기존) · v18(새) 비교', fill=(255, 238, 214), font=font(28))
    d.text((20, 58), '원희 님 요청: "삐약이를 지금처럼 진짜 병아리 모양이 아니라 이미지처럼 퐁실퐁실하게 만화나오는것처럼 2d 이미지 통통한 즉 첨부 이미지랑 똑같이 만들어줘"',
           fill=(170, 220, 180), font=font(16))
    d.text((20, 86), 'v18: 한 덩어리 물방울·삼각주먹밥 실루엣 · 버터 노랑 플랫 색 · 얇은 올리브갈색 외곽선 · 까만 점눈 + 짧은 주황 부리 · 앙증맞은 주황 발 2개',
           fill=(170, 220, 180), font=font(16))

    labels = ['참조 이미지 (원희 님 첨부 사진)', 'v17 — 기존 삐약 (실사풍 깃털 병아리)', 'v18 — 새 삐약 (2D 만화풍 통통 병아리)']
    cols = [(255, 214, 150), (255, 150, 150), (150, 220, 170)]
    for i in range(3):
        x = 20 + i * (pan_w + 20)
        d.text((x + 4, head_h - 30), labels[i], fill=cols[i], font=font(21))
    # 1) reference photo
    out.paste(ref_crop, (20 + (pan_w - 520) // 2, head_h))
    # 2) v17 before: row3 col0 (대기 정면) on mid tone
    b_idle = before.crop((0, 3 * bch, bcw, 4 * bch))
    bb = b_idle.split()[3].getbbox(); b_idle = b_idle.crop(bb)
    out.paste(on_bg(b_idle, (222, 196, 160), size=(pan_w, pan_h)), (20 + (pan_w + 20), head_h))
    # 3) v18 new: row3 col0 (대기 정면)
    n_idle = new.crop((0, 3 * ch, cw, 4 * ch))
    bb = n_idle.split()[3].getbbox(); n_idle = n_idle.crop(bb)
    out.paste(on_bg(n_idle, (222, 196, 160), size=(pan_w, pan_h)), (20 + 2 * (pan_w + 20), head_h))

    # 아래 띠: v17 vs v18 대표 컷 (정면·옆걸음·달리기·애교)
    y = head_h + pan_h + 12
    row_defs = [('정면 대기', 3, 0), ('옆모습 걷기 →', 0, 0), ('달리기 →', 2, 1), ('애교 (하트)', 3, 3)]
    # v17 strip (left half) and v18 strip (right half)
    d.text((20, y), 'v17 대표 컷', fill=(255, 150, 150), font=font(18))
    d.text((20 + 6 * 98 + 30, y), 'v18 대표 컷', fill=(150, 220, 170), font=font(18))
    ty = y + 28
    for k, (nm, r, c) in enumerate(row_defs):
        for j, (im, w0, h0, x0) in enumerate(((before, bcw, bch, 20), (new, cw, ch, 20 + 6 * 98 + 30))):
            cell = im.crop((c * w0, r * h0, (c + 1) * w0, (r + 1) * h0))
            tile = on_bg(cell, (222, 196, 160), size=(92, 92))
            out.paste(tile, (x0 + k * 98, ty))
    out.save(os.path.join(OUT, '01-ppiyak-before-after.png'))
    print('saved 01-ppiyak-before-after.png', out.size)


def compose_sheet():
    S = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))['ppiyak']
    im = Image.open(os.path.join(ROOT, 'spr_ppiyak.png')).convert('RGBA')
    cw, ch = S['cw'], S['ch']
    row_labels = ['0행 · 옆모습 걷기  → (오른쪽)', '1행 · 뒷모습 3/4 걷기  ↗ (오른쪽 위)',
                  '2행 · 달리기/통통 뛰기  → (오른쪽)', '3행 · 정면 앉기(col0) · 애교/표정(col1~3)',
                  '4행 · 정면 걷기  ↓', '5행 · 정면 3/4 걷기  ↘ (오른쪽 아래)']
    left_w, pad, head = 330, 8, 100
    tile_w, tile_h = cw, ch
    W = left_w + 4 * (tile_w + pad) + pad
    H = head + 6 * (tile_h + pad) + 16
    out = Image.new('RGB', (W, H), (30, 28, 27))
    d = ImageDraw.Draw(out)
    d.text((16, 10), '몽글펫 v18 — spr_ppiyak.png 전체 4×6(24컷) 시트 · 누끼 품질 / 방향 일관성 확인', fill=(255, 238, 214), font=font(26))
    d.text((16, 46), '왼쪽 절반 어두운 배경 · 오른쪽 절반 중간 톤 배경 위에 합성 — 흰 테두리·배경 잔여물 없음', fill=(170, 220, 180), font=font(15))
    d.text((16, 68), '모든 보행 행(0·1·2·5)이 오른쪽을 보고, 4행·3행 col0은 정면 · cw %d × ch %d · acc %.4f, %.4f' % (cw, ch, S['acc'][0], S['acc'][1]),
           fill=(170, 220, 180), font=font(15))
    for r in range(6):
        y = head + r * (tile_h + pad)
        d.text((10, y + tile_h // 2 - 10), row_labels[r], fill=(255, 214, 150), font=font(16))
        for c in range(4):
            cell = im.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch))
            x = left_w + c * (tile_w + pad)
            bg = (52, 50, 48) if c < 2 else (150, 148, 140)
            tile = Image.new('RGBA', (tile_w, tile_h), bg + (255,))
            tile.alpha_composite(cell, (0, 0))
            out.paste(tile.convert('RGB'), (x, y))
            d.rectangle([x, y, x + tile_w - 1, y + tile_h - 1], outline=(110, 104, 96), width=1)
            d.text((x + 6, y + 4), 'c%d' % c, fill=(255, 255, 255) if c < 2 else (40, 40, 40), font=font(13))
    out.save(os.path.join(OUT, '02-ppiyak-sheet-v18.png'))
    print('saved 02-ppiyak-sheet-v18.png', out.size)


def main():
    nblocks = js_syntax_check()
    static_checks()
    pp_dirs = ppiyak_direction_check()
    print('삐약 시트 방향 실측(부리−몸 중심, + = 오른쪽):')
    for r in range(6):
        print('  row%d %s' % (r, pp_dirs[r]))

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
        pg.evaluate("()=>{ MP.adoptAll(); MP.setState({cookies:600, hearts:20, cur:'ppiyak'}); }")
        pg.wait_for_timeout(300)
        pg.reload(wait_until='load')
        pg.wait_for_timeout(1200)
        pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); }")
        pg.wait_for_timeout(500)
        hide_overlays(pg)

        m = pg.evaluate(MEASURE_JS)
        print('삐약 실측:', {k: m[k] for k in ('cur', 'sizeScale', 'petH', 'cssW', 'cssH', 'shadow', 'hit', 'bubbleGap')})
        if m['cur'] != 'ppiyak' or abs(m['sizeScale'] - 0.72) > 1e-6 or abs(m['petH'] - 78 * 0.72) > 0.05:
            fail.append('삐약 크기 기준 이상: %s' % m)
        if m['hit']['w'] < 88 or m['hit']['h'] < 88:
            fail.append('터치 판정이 88×88 미만: %s' % m['hit'])
        if m['diag']:
            fail.append('삐약 diag: %s' % m['diag'])
        pg.screenshot(path=os.path.join(LOCAL, 'room_ppiyak_idle.png'))

        pr = pg.evaluate(PROBE_JS)
        for nm, (erow, emir) in RING_EXPECT.items():
            d0 = pr['dirs'][nm]
            if d0['row'] != erow or bool(d0['mirror']) != emir:
                fail.append('삐약/%s 방향 row%d mirror%s (기대 row%d mirror%s)' % (nm, d0['row'], d0['mirror'], erow, emir))
            if d0['cute']:
                fail.append('삐약/%s: 걷는데 애교 컷이 나옴' % nm)
        if pr['idle']['row'] != 3 or pr['idle']['col'] != 0:
            fail.append('삐약 대기 컷이 row3 col0 아님: %s' % pr['idle'])
        if not (pr['cute']['row'] == 3 and pr['cute']['col'] in (1, 2, 3)):
            fail.append('삐약 애교 컷이 안 나옴: %s' % pr['cute'])
        if pr['sleep']['row'] != 3 or pr['sleep']['col'] != 2:
            fail.append('삐약 자는 컷이 row3 col2 아님: %s' % pr['sleep'])
        if pr['canvasUrlLen'] < 2000:
            fail.append('삐약 캔버스가 비어 보임 (%d)' % pr['canvasUrlLen'])
        if pr['diag']:
            fail.append('삐약 probe diag %s' % pr['diag'])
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
        # 8방향 캔버스 실측 방향
        dir_shots = {}
        for di, (nm, deg) in enumerate((('→', 0), ('↘', 45), ('↓', 90), ('↙', 135), ('←', 180), ('↖', 225), ('↑', 270), ('↗', 315))):
            pg.evaluate("(d)=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.setAngle(d*Math.PI/180); }", deg)
            pg.wait_for_timeout(120)
            pg.evaluate("(d)=>{ MP.goTo(560+Math.cos(d*Math.PI/180)*150, 1010+Math.sin(d*Math.PI/180)*150, 150); }", deg)
            pg.wait_for_timeout(420)
            u = pg.evaluate("()=>document.querySelector('#petcv').toDataURL('image/png')")
            raw = base64.b64decode(u.split(',', 1)[1])
            open(os.path.join(LOCAL, 'dir_%d.png' % di), 'wb').write(raw)
            dir_shots[nm] = raw
        pg.evaluate("()=>{ MP.stopAll(); MP.teleport(560,1010); }")
        pg.wait_for_timeout(400)
        hide_overlays(pg)

        # 친구들 탭(로컬 확인)
        pg.evaluate("()=>{ MP.adoptAll(); MP.setState({cookies:600}); MP.openAdopt(); }")
        pg.wait_for_timeout(1300)
        hide_overlays(pg)
        thumbs = pg.evaluate("""()=>[...document.querySelectorAll('#sheet img[data-pid]')].map(i=>({id:i.dataset.pid, ok:i.complete&&i.naturalWidth>0, nw:i.naturalWidth, nh:i.naturalHeight}))""")
        badth = [t['id'] for t in thumbs if not t['ok']]
        if len(thumbs) != 12 or badth:
            fail.append('친구들 썸네일 문제: %d장, 빈 것 %s' % (len(thumbs), badth))
        print('친구들 썸네일:', len(thumbs), '장 · 삐약', [t for t in thumbs if t['id'] == 'ppiyak'])
        pg.screenshot(path=os.path.join(LOCAL, 'friends_viewport.png'))
        ctx.close()
        b.close()
    srv.shutdown()

    compose_before_after()
    compose_sheet()
    if logs:
        fail.append('콘솔 에러 %d건: %s' % (len(logs), logs[:3]))

    report = {'generated': datetime.now().isoformat(timespec='seconds'), 'url': url,
              'ppiyakSheetDir': pp_dirs, 'measure': m, 'probe': {k: pr[k] for k in ('dirs', 'idle', 'cute', 'sleep')},
              'walk': {k: [{kk: vv for kk, vv in f.items() if kk != 'url'} for f in v] for k, v in cap.items()},
              'thumbs': thumbs, 'consoleErrors': logs, 'fail': fail}
    json.dump(report, open(os.path.join(OUT, 'metrics.json'), 'w'), ensure_ascii=False, indent=1)
    print('\n===== 결과 =====')
    if fail:
        print('실패 %d건' % len(fail))
        for f in fail:
            print(' -', f)
        sys.exit(1)
    print('PASS v18: 삐약 2D 통통 병아리 시트·8방향·걷기 방향 일관·대기/애교/잠·썸네일 12장·콘솔 에러 0건')


if __name__ == '__main__':
    main()
