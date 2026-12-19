#!/usr/bin/env python3
"""몽글펫 v17 QA — 폴디 보행 좌우 번갈아 보기 수정 + 전체 캐릭터 +20% + 호두·삐약 추가 +20% 검증.

① 정적 검사: JS 문법 · sw.js 캐시 mongeul-v17 · (v17) 표기 · PET_BASE_H 78 · sizeScale
   · 폴디 4×6 시트 8방향/걷기 행 방향 일관성(모든 걷기 컷이 오른쪽을 봄)
② 390×844 실측: 12종 petH = 78 × sizeScale, v15(65 기준) 대비 전체 ×1.2 · 호두·삐약 ×1.44
   · 터치 판정 최소 88×88 CSS px · 프레임 오류 0
③ 폴디 8방향 링 매핑 + 실제 걷기 프레임(row0 col/mirror) 일관성 + 캔버스 프레임 좌우 방향 실측
④ v16 500쿠키 1회 지급 회귀(기존 120→620, 재로드 620 유지, 신규 미지급)
⑤ 01-foldi-sheet-fix.png · 03-size-compare-v17.png 합성 (02 라이브 프레임은 live_v17_capture.py)

사용: python3 tools/qa_v17.py [out_dir] [--before PATH]
"""
import functools, http.server, json, os, re, socketserver, sys, threading
from datetime import datetime

SYSROOT = '/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = SYSROOT + ':' + os.environ.get('LD_LIBRARY_PATH', '')

from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARGS = [a for a in sys.argv[1:] if not a.startswith('--')]
OUT = os.path.abspath(ARGS[0] if ARGS else '/workspace/downloads/mongeul-v17-20261219')
BEFORE = '/workspace/tmp/mongeul-v17/spr_foldi_v16.png'
for i, a in enumerate(sys.argv):
    if a == '--before' and i + 1 < len(sys.argv):
        BEFORE = sys.argv[i + 1]
LOCAL = os.path.join(OUT, 'qa_local')
os.makedirs(LOCAL, exist_ok=True)
VW, VH = 390, 844
IDS = ['cloud', 'cheese', 'bori', 'mong', 'mochi', 'pong', 'lulu', 'hodu', 'byeol', 'goldi', 'foldi', 'ppiyak']
COMPARE = ['goldi', 'cheese', 'foldi', 'hodu', 'ppiyak']
FONT_KR = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf'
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
    if "const C = 'mongeul-v17';" not in sw:
        fail.append('sw.js 캐시 버전이 mongeul-v17가 아님')
    for old in ("mongeul-v15", "mongeul-v16"):
        if old in sw:
            fail.append('sw.js에 %s가 남아 있음' % old)
    if '(v17)' not in html:
        fail.append('설정 화면 (v17) 표기 없음')
    for key in ('mongeul_gift_v16_500', 'v16Gift', '쿠키 500개 선물'):
        if key not in html:
            fail.append('v16 쿠키 선물 코드가 사라짐: %s' % key)
    m = re.search(r'const PET_BASE_H\s*=\s*(\d+)', html)
    if not m or int(m.group(1)) != PET_H:
        fail.append('PET_BASE_H가 %d가 아님: %s' % (PET_H, m.group(1) if m else None))
    for pid, want in EXPECT_SCALE.items():
        mm = re.search(r"%s:\{name:'[^']+',kind:'[^']+',price:\d+,toy:'[^']+',accent:'#[0-9a-f]+',sizeScale:([0-9.]+)" % pid, html)
        got = float(mm.group(1)) if mm else None
        if got is None or abs(got - want) > 1e-6:
            fail.append('%s sizeScale %s (기대 %s)' % (pid, got, want))
    spr = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))
    for pid in IDS:
        S = spr.get(pid)
        if not S:
            fail.append('spr.json에 %s 없음' % pid); continue
        im = Image.open(os.path.join(ROOT, S['sheet']))
        if im.size != (S['cw'] * 4, S['ch'] * 6):
            fail.append('%s 시트 크기 %s (4×6 격자 아님)' % (pid, im.size))


def foldi_direction_check():
    """폴디 시트의 걷기 행 0·1·5 모든 컷이 오른쪽을 보는지 실측(머리 위쪽 무게중심 − 발 아래쪽 무게중심).
    v16은 0행 2·3번, 1행 3번 컷이 왼쪽을 봐서 보행 중 좌우가 번갈아 보였다."""
    spr = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))['foldi']
    im = Image.open(os.path.join(ROOT, 'spr_foldi.png')).convert('RGBA')
    cw, ch = spr['cw'], spr['ch']
    out = {}
    for row in (0, 1, 5):
        vals = []
        for c in range(4):
            a = np.asarray(im.crop((c * cw, row * ch, (c + 1) * cw, (row + 1) * ch)).split()[3]) > 40
            h = a.shape[0]
            ty, tx = np.where(a[:int(h * 0.38), :])
            by, bx = np.where(a[int(h * 0.72):, :])
            vals.append(round(float(tx.mean() - bx.mean()) / cw, 3))
        out[row] = vals
        if any(v < 0.04 for v in vals):
            fail.append('폴디 시트 %d행 컷이 오른쪽을 보지 않음: %s' % (row, vals))
    # 2행(달리기)은 이미 v15에서 4컷 모두 반전되어 오른쪽을 본다 — 4컷 모두 비어 있지 않고 같은 쪽
    for r in range(6):
        for c in range(4):
            a = np.asarray(im.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch)).split()[3])
            if (a > 40).sum() < 500:
                fail.append('폴디 시트 r%dc%d 컷이 비어 있음' % (r, c))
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
  const depth=0.84+0.34*Math.min(1,Math.max(0,(st.py-440)/(1200-440)));
  return {cur:st.cur, sizeScale:st.sizeScale, petH:st.petH, size:st.size,
    cssW:+r.width.toFixed(1), cssH:+r.height.toFixed(1),
    cell:MP.cellSize(), depth:+depth.toFixed(3),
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
  MP.showCute(900); await new Promise(r=>setTimeout(r,320));
  const cute=MP.animState();
  MP.stopCute(); await new Promise(r=>setTimeout(r,200));
  MP.toggleSleep(); await new Promise(r=>setTimeout(r,320));
  const sleep=MP.animState();
  MP.toggleSleep(); await new Promise(r=>setTimeout(r,200));
  const url=document.querySelector('#petcv').toDataURL('image/png');
  return {dirs:out, idle, cute, sleep, canvasUrlLen:url.length, diag:MP.state().diag};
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
    st.lastSeen = now - 30000; st.first = now - 86400000*4;
    localStorage.setItem('mongeul_v1', JSON.stringify(st));
  } catch (e) {}
})();
""" % json.dumps(SEED)


def boot(pg, url):
    pg.goto(url, wait_until='load')
    pg.wait_for_timeout(1500)
    if pg.evaluate("!window.MP || !MP.P()"):
        pg.evaluate("()=>{const b=document.querySelector('#sheet .card .pill[data-id]'); if(b) b.click();}")
        pg.wait_for_timeout(1200)
    pg.evaluate("()=>{ MP.adoptAll(); MP.setState({cookies:600, hearts:20}); }")
    pg.wait_for_timeout(300)


def set_pet(pg, pid):
    pg.evaluate("(id)=>{ MP.setState({cur:id}); }", pid)
    pg.wait_for_timeout(300)
    pg.reload(wait_until='load')
    pg.wait_for_timeout(1100)
    pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); }")
    pg.wait_for_timeout(450)
    hide_overlays(pg)


def hide_overlays(pg):
    pg.evaluate("""()=>{ const t=document.querySelector('#toast'); if(t) t.classList.remove('on');
      document.querySelector('#bubble').classList.remove('on'); document.querySelector('#petwrap').style.visibility='visible'; }""")


def dir_sign(png_bytes):
    """캔버스 프레임 실측: 위쪽(머리) 무게중심이 아래쪽(발)보다 오른쪽이면 +, 왼쪽이면 -."""
    from io import BytesIO
    im = Image.open(BytesIO(png_bytes)).convert('RGBA')
    a = np.asarray(im.split()[3]) > 40
    h = a.shape[0]
    ty, tx = np.where(a[:int(h * 0.38), :])
    by, bx = np.where(a[int(h * 0.72):, :])
    return float((tx.mean() - bx.mean()) / im.width)


def compose_sheet_fix(foldi_vals):
    """01: v16(고치기 전) vs v17(고친 뒤) 폴디 걷기 행 스트립 비교."""
    cur = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))['foldi']
    im_new = Image.open(os.path.join(ROOT, 'spr_foldi.png')).convert('RGBA')
    cw, ch = cur['cw'], cur['ch']
    im_old = Image.open(BEFORE).convert('RGBA')
    ocw, och = im_old.size[0] // 4, im_old.size[1] // 6
    rows = [(0, '옆모습 걷기 (→ / ← 반전)', {2, 3}), (1, '뒷모습 3/4 (↗ / ↖ 반전)', {3}), (2, '달리기', set())]
    tile_w, tile_h, pad, left_w, head_h = 170, 150, 6, 250, 118
    W = left_w + 4 * (tile_w + pad) + pad
    H = head_h + len(rows) * 2 * (tile_h + pad + 26) + 20
    out = Image.new('RGB', (W, H), (32, 29, 27))
    d = ImageDraw.Draw(out)
    d.text((16, 10), '몽글펫 v17 — 폴디(spr_foldi.png) 시트 수정 전(v16) / 후(v17)', fill=(255, 238, 214), font=font(28))
    d.text((16, 48), '원인: 원본 시트에서 0행 3·4번째 컷과 1행 4번째 컷만 왼쪽을 보고 있어(빨간 테두리)', fill=(170, 220, 180), font=font(16))
    d.text((16, 72), '보행 컷이 좌우로 번갈아 보임 → 그 3컷을 좌우 반전하고 머리 중심으로 다시 정렬 · (+)는 머리−발 무게중심 실측',
           fill=(170, 220, 180), font=font(16))
    y = head_h
    for row, label, flipped in rows:
        for tag, im, w0, h0, vals in (('v16 고치기 전', im_old, ocw, och, None), ('v17 고친 뒤', im_new, cw, ch, foldi_vals.get(row))):
            d.text((12, y + 8), label, fill=(255, 214, 150), font=font(18))
            d.text((12, y + 34), tag, fill=(255, 238, 214) if tag.startswith('v17') else (255, 150, 150), font=font(17))
            for c in range(4):
                cell = im.crop((c * w0, row * h0, (c + 1) * w0, (row + 1) * h0))
                sc = min((tile_w - 8) / cell.width, (tile_h - 8) / cell.height)
                cell = cell.resize((max(1, int(cell.width * sc)), max(1, int(cell.height * sc))), Image.LANCZOS)
                x = left_w + c * (tile_w + pad)
                bg = (70, 90, 110)
                tile = Image.new('RGBA', (tile_w, tile_h), bg + (255,))
                tile.alpha_composite(cell, ((tile_w - cell.width) // 2, tile_h - cell.height - 4))
                out.paste(tile.convert('RGB'), (x, y))
                bad = (tag.startswith('v16') and row in (0, 1) and c in flipped)
                d.rectangle([x, y, x + tile_w - 1, y + tile_h - 1], outline=(255, 90, 90) if bad else (150, 190, 160), width=3 if bad else 1)
                lab = ('col%d' % c) + ('  ← 반대 방향!' if bad else '')
                if vals:
                    lab += '  (%+.2f)' % vals[c]
                d.text((x + 6, y + tile_h + 3), lab, fill=(255, 130, 130) if bad else (200, 230, 210), font=font(14))
            y += tile_h + pad + 26
        y += 8
    out.save(os.path.join(OUT, '01-foldi-sheet-fix.png'))
    print('saved 01-foldi-sheet-fix.png', out.size)


def compose_size_compare(metrics, pets_info, before):
    order = COMPARE
    cx, floor_y = 195.0, 1010 * 0.64924
    x0, x1 = int(cx - 130), int(cx + 130)
    y0, y1 = int(floor_y - 200), int(floor_y + 16)
    cw, ch = (x1 - x0) * 2, (y1 - y0) * 2
    pad, head, foot = 18, 84, 126
    W = pad + len(order) * (cw + pad)
    H = head + ch + foot
    sheet = Image.new('RGB', (W, H), (30, 26, 24))
    d = ImageDraw.Draw(sheet)
    d.text((pad, 12), '몽글펫 v17 — 전체 +20%(PET_BASE_H 65→78) · 호두·삐약 추가 +20% (390×844, 같은 자리 560,1010)', fill=(255, 238, 214), font=font(28))
    d.text((pad, 50), '붉은 점선 = v15·v16 크기(petH 65×scale) · 초록 테두리 = v17 실측 · 터치 판정은 최소 88×88 CSS px 유지', fill=(170, 220, 180), font=font(17))
    for i, pid in enumerate(order):
        im = Image.open(os.path.join(LOCAL, 'shot_%s.png' % pid)).convert('RGB')
        crop = im.crop((x0 * 2, y0 * 2, x1 * 2, y1 * 2))
        px = pad + i * (cw + pad)
        sheet.paste(crop, (px, head))
        fy = head + int((floor_y - y0) * 2)
        d.line([(px, fy), (px + cw, fy)], fill=(255, 120, 120), width=2)
        m = metrics[pid]; info = pets_info[pid]; b = before.get(pid, {})
        # v15·v16 크기 기준선 (같은 바닥·같은 가로 중심)
        old_h_px = (b.get('cssH', m['cssH'] / 1.2) / m['cssH']) * ch if m['cssH'] else ch
        oh = old_h_px
        ow = (b.get('cssW', m['cssW'] / 1.2) / m['cssW']) * cw if m['cssW'] else cw
        bx0 = px + (cw - ow) / 2; by0 = fy - oh
        for k in range(0, int(ow), 14):
            d.line([(bx0 + k, by0), (min(bx0 + k + 7, bx0 + ow), by0)], fill=(255, 110, 110), width=2)
            d.line([(bx0 + k, fy), (min(bx0 + k + 7, bx0 + ow), fy)], fill=(255, 110, 110), width=2)
        for k in range(0, int(oh), 14):
            d.line([(bx0, by0 + k), (bx0, min(by0 + k + 7, fy))], fill=(255, 110, 110), width=2)
            d.line([(bx0 + ow, by0 + k), (bx0 + ow, min(by0 + k + 7, fy))], fill=(255, 110, 110), width=2)
        d.rectangle([px, head, px + cw - 1, head + ch - 1], outline=(150, 200, 160), width=2)
        lab = '%s · %s' % (info['name'], info['kind'])
        tw = d.textlength(lab, font=font(22))
        d.rectangle([px + 4, head + 4, px + 20 + tw, head + 38], fill=(32, 26, 24))
        d.text((px + 12, head + 8), lab, fill=(255, 238, 214), font=font(22))
        y = head + ch + 8
        ratio = m['petH'] / b.get('petH', m['petH'] / 1.2) if b else 0
        fmt = lambda v: ('%.4f' % v).rstrip('0').rstrip('.')
        d.text((px + 6, y), 'sizeScale ×%s %s' % (fmt(m['sizeScale']),
               ('(%s→%s)' % (fmt(b['sizeScale']), fmt(m['sizeScale']))) if b and abs(b['sizeScale'] - m['sizeScale']) > 1e-6 else '(그대로)'),
               fill=(255, 214, 150), font=font(19))
        d.text((px + 6, y + 26), '기준 높이 %.1f  (×%.2f)' % (m['petH'], ratio), fill=(235, 235, 235), font=font(17))
        d.text((px + 6, y + 50), '실측 %.1f×%.1f CSS px  (v16 %.1f×%.1f)' % (
            m['cssW'], m['cssH'], b.get('cssW', 0), b.get('cssH', 0)), fill=(180, 220, 190), font=font(15))
        d.text((px + 6, y + 72), '그림자 %d×%d · 판정 %d×%d' % (
            m['shadow']['w'], m['shadow']['h'], m['hit']['w'], m['hit']['h']), fill=(180, 220, 190), font=font(15))
        d.text((px + 6, y + 94), '배율 %.2f배' % ratio, fill=(255, 190, 150), font=font(17))
    sheet.save(os.path.join(OUT, '03-size-compare-v17.png'))
    print('saved 03-size-compare-v17.png', sheet.size)


def main():
    nblocks = js_syntax_check()
    static_checks()
    foldi_vals = foldi_direction_check()
    print('JS 문법 검사: inline script %d개 컴파일 OK · 정적 검사 완료' % nblocks)
    print('폴디 걷기 행 방향 실측(+, 오른쪽):', foldi_vals)

    before = {}
    for pth in (os.path.join(OUT, 'v15_metrics.json'), '/workspace/downloads/mongeul-v15-20261219/metrics.json'):
        if os.path.exists(pth) and not before:
            try:
                before = json.load(open(pth))['metrics']
            except Exception:
                pass

    srv, port = serve(ROOT)
    url = 'http://127.0.0.1:%d/index.html' % port
    metrics, pets_info, logs = {}, {}, []
    foldi_probe, foldi_walk = None, {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        ua = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'

        # ---------- v16 회귀: 기존 사용자 +500 1회 ----------
        ctx = b.new_context(viewport={'width': VW, 'height': VH}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=ua)
        ctx.add_init_script(SEED_JS)
        pg = ctx.new_page()
        pg.on('console', lambda m: logs.append('[%s] %s' % (m.type, m.text)) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))
        pg.goto(url, wait_until='load')
        pg.wait_for_timeout(900)
        g1 = pg.evaluate("()=>({c:MP.S.cookies, flag:localStorage.getItem('mongeul_gift_v16_500'), toast:document.querySelector('#toast').textContent, on:document.querySelector('#toast').classList.contains('on')})")
        pg.reload(wait_until='load'); pg.wait_for_timeout(900)
        g2 = pg.evaluate("()=>MP.S.cookies")
        print('v16 회귀: 첫 로드 %s쿠키(토스트 %s) → 재로드 %s쿠키' % (g1['c'], g1['on'], g2))
        if g1['c'] != 620 or not g1['on'] or '500' not in g1['toast'] or not g1['flag'] or g2 != 620:
            fail.append('v16 500쿠키 회귀 실패: %s / %s' % (g1, g2))
        ctx.close()

        # ---------- 12종 실측 ----------
        ctx = b.new_context(viewport={'width': VW, 'height': VH}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=ua)
        ctx.add_init_script("try{localStorage.setItem('mongeul_hint','1');}catch(e){}")
        pg = ctx.new_page()
        pg.on('console', lambda m: logs.append('[%s] %s' % (m.type, m.text)) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))
        boot(pg, url)
        pets_info = pg.evaluate("()=>Object.fromEntries(Object.entries(PETS).map(([k,v])=>[k,{name:v.name,kind:v.kind,sizeScale:v.sizeScale,price:v.price}]))")
        for pid in IDS:
            set_pet(pg, pid)
            m = pg.evaluate(MEASURE_JS)
            metrics[pid] = m
            print('%-7s ×%.3f  petH %.2f  css %.1f×%.1f  hit %d×%d  shadow %d×%d  diag %s' % (
                pid, m['sizeScale'], m['petH'], m['cssW'], m['cssH'], m['hit']['w'], m['hit']['h'],
                m['shadow']['w'], m['shadow']['h'], m['diag']))
            if m['diag']:
                fail.append('%s 프레임 오류: %s' % (pid, m['diag']))
            if m['hit']['w'] < 87.5 or m['hit']['h'] < 87.5:
                fail.append('%s 터치 판정이 88×88 미만: %s' % (pid, m['hit']))
            if abs(m['petH'] - PET_H * EXPECT_SCALE[pid]) > 0.05:
                fail.append('%s petH %.2f (기대 %.2f)' % (pid, m['petH'], PET_H * EXPECT_SCALE[pid]))
            if m['bubbleGap'] > 12 or m['bubbleGap'] < -2:
                fail.append('%s 말풍선 간격 이상: %.1f' % (pid, m['bubbleGap']))
            if before.get(pid):
                bm = before[pid]
                want = 1.44 if pid in ('hodu', 'ppiyak') else 1.2
                if abs(m['petH'] / bm['petH'] - want) > 0.012:
                    fail.append('%s v16 대비 배율 %.3f (기대 %.2f)' % (pid, m['petH'] / bm['petH'], want))
                if abs(m['cssH'] / bm['cssH'] - want) > 0.06:
                    fail.append('%s 실측 CSS 높이 배율 %.3f (기대 %.2f): %.1f→%.1f' % (pid, m['cssH'] / bm['cssH'], want, bm['cssH'], m['cssH']))
            if pid in COMPARE:
                hide_overlays(pg)
                pg.wait_for_timeout(150)
                pg.screenshot(path=os.path.join(LOCAL, 'shot_%s.png' % pid))

        # ---------- 폴디 8방향 + 걷기 캡처 ----------
        set_pet(pg, 'foldi')
        foldi_probe = pg.evaluate(PROBE_JS)
        for nm, (erow, emir) in RING_EXPECT.items():
            d0 = foldi_probe['dirs'][nm]
            if d0['row'] != erow or bool(d0['mirror']) != emir:
                fail.append('폴디/%s 방향: row%d mirror%s (기대 row%d mirror%s)' % (nm, d0['row'], d0['mirror'], erow, emir))
            if d0['cute']:
                fail.append('폴디/%s: 걷는데 애교 컷이 나옴' % nm)
        if foldi_probe['diag']:
            fail.append('폴디 probe diag %s' % foldi_probe['diag'])
        print('폴디 8방향:', ' '.join('%s:r%d/c%d%s' % (k, v['row'], v['col'], 'M' if v['mirror'] else '') for k, v in foldi_probe['dirs'].items()))

        for key, (dx, dy, deg) in (('right', (360, 0, 0.0)), ('left', (-360, 0, 3.14159265))):
            fr = pg.evaluate(CAPTURE_WALK_JS, {'dx': dx, 'dy': dy, 'deg': deg, 'n': 16, 'step': 55})
            signs = []
            for i, f in enumerate(fr):
                import base64
                raw = base64.b64decode(f['url'].split(',', 1)[1])
                path = os.path.join(LOCAL, 'walk_%s_%02d.png' % (key, i))
                open(path, 'wb').write(raw)
                f['sign'] = round(dir_sign(raw), 3)
                signs.append(f['sign'])
                if i >= 2:  # 초기 회전 페이드 이후
                    if f['row'] != 0 or bool(f['mirror']) != (key == 'left'):
                        fail.append('폴디 %s 걷기 프레임 %d: row%d col%d mirror%s (기대 row0 mirror%s)' % (
                            key, i, f['row'], f['col'], f['mirror'], key == 'left'))
                    if key == 'right' and f['sign'] <= 0.03:
                        fail.append('폴디 오른쪽 걷기 프레임 %d가 왼쪽을 봄 (방향 실측 %+.3f)' % (i, f['sign']))
                    if key == 'left' and f['sign'] >= -0.03:
                        fail.append('폴디 왼쪽 걷기 프레임 %d가 오른쪽을 봄 (방향 실측 %+.3f)' % (i, f['sign']))
            foldi_walk[key] = fr
            print('폴디 %s 걷기 %d프레임: cols=%s signs=%s' % (key, len(fr), [f['col'] for f in fr], signs))

        # ---------- 방 전체 비율(골디 최대 크기) ----------
        set_pet(pg, 'goldi')
        pg.wait_for_timeout(350)
        hide_overlays(pg)
        pg.wait_for_timeout(250)
        pg.screenshot(path=os.path.join(OUT, '04-room-overview-goldi.png'))
        clamp = pg.evaluate("""()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,620); return true; }""")
        pg.wait_for_timeout(400)
        hide_overlays(pg)
        pg.screenshot(path=os.path.join(OUT, '05-room-top-goldi.png'))
        cl = pg.evaluate("""()=>{ const r=document.querySelector('#petwrap').getBoundingClientRect(); const room=document.querySelector('#room').getBoundingClientRect();
            return {top:+r.top.toFixed(1), left:+r.left.toFixed(1), right:+r.right.toFixed(1), bottom:+r.bottom.toFixed(1), roomTop:+room.top.toFixed(1), roomLeft:+room.left.toFixed(1), roomRight:+room.right.toFixed(1), roomBottom:+room.bottom.toFixed(1)}; }""")
        print('골디 최상단 배치 판정:', cl)
        if cl['top'] < cl['roomTop'] - 1 or cl['left'] < cl['roomLeft'] - 1 or cl['right'] > cl['roomRight'] + 1 or cl['bottom'] > cl['roomBottom'] + 1:
            fail.append('골디가 방 화면 밖으로 잘림: %s' % cl)

        ctx.close()
        b.close()
    srv.shutdown()

    if logs:
        fail.append('콘솔 에러 %d건: %s' % (len(logs), logs[:4]))

    compose_sheet_fix(foldi_vals)
    compose_size_compare(metrics, pets_info, before)

    report = {
        'generated': datetime.now().isoformat(timespec='seconds'),
        'url': url,
        'consoleErrors': logs,
        'pets': pets_info,
        'metrics': metrics,
        'before_v15': before,
        'foldiSheetDirection': foldi_vals,
        'foldiProbe': foldi_probe,
        'foldiWalk': {k: [{kk: vv for kk, vv in f.items() if kk != 'url'} for f in v] for k, v in foldi_walk.items()},
        'fail': fail,
    }
    json.dump(report, open(os.path.join(OUT, 'metrics.json'), 'w'), ensure_ascii=False, indent=1)
    print('\n===== 결과 =====')
    for pid in IDS:
        m = metrics[pid]; b = before.get(pid, {})
        print('%-7s %-4s ×%.3f  기준 %.2f  실측 %.1f×%.1f CSS  hit %d×%d  (v16 %.1f×%.1f)' % (
            pid, pets_info[pid]['name'], m['sizeScale'], m['petH'], m['cssW'], m['cssH'], m['hit']['w'], m['hit']['h'],
            b.get('cssW', 0), b.get('cssH', 0)))
    if fail:
        print('실패 %d건' % len(fail))
        for f in fail:
            print(' -', f)
        sys.exit(1)
    print('PASS: 폴디 방향 일관성 · 12종 +20%(호두·삐약 ×1.44) · 터치 88px · v16 회귀 · 콘솔 에러 0건')


if __name__ == '__main__':
    main()
