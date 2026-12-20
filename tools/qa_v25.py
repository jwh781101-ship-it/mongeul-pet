#!/usr/bin/env python3
"""몽글펫 v25 QA — 가구 바닥 충돌(footprint) · 우회 경로(격자 A*) · Y축 깊이 정렬.

① 정적: JS 문법 · sw.js mongeul-v25 · (v25) 표기 · README v25 절 · PET_BASE_H 78 · 31종/v22·v23·v24 해금·v16 500쿠키 플래그 불변
   · ROOM_OBST 6개 가구 + 벽 옷걸이 랙 z · 격자 A*/시야 단순화/nearestFree/resolveObstacles/applyDepthSort 코드 존재
   · #xmas 컨테이너 z-index 제거(Y정렬) · motion_check 31종×8방향 통과
② 로컬 390×844 실측:
   - footprint 정의(6가구 + 바닥 소품 동적), isFree/nearestFree 보정, 펫별 여유(petClear) 스케일
   - 목표 보정: 가구 중심으로 탭/이동 → 가장 가까운 빈 바닥으로 보정 후 도착
   - 우회 경로 5종(트리·산타 암체어·빨간 의자·밥그릇·사용자 소품 소파): 직선으로 뚫지 않고 돌아서 도착
     · 매 40ms 실측 궤적이 어떤 footprint에도 안 들어감(원 타원 정규거리 > 1)
   - 드롭 보정 3종(트리·의자·산타 위에 떨어뜨리기): 가장 가까운 빈 바닥으로 자동 안착
   - Y정렬: 가구 z-index = 10+접지선, 펫 z = 10+py (트리 뒤 z<846 · 앞 z>846, 산타 뒤/앞)
   - 자율 산책: 골디·허스키·폴디·삐약·파랑 각 8초(합 40초) 실시간 rAF 프레임 검사 → footprint 진입 0 · stuck 0 · 돌고래 float 유지
   - 드래그 중 z=2600(가구 위), 콘솔 에러 0
③ 산출물(라이브 스크립트 live_v25_capture.py가 생성): 01-obstacle-map / 02-detour-paths / 03-live-wander-check

사용: python3 tools/qa_v25.py [out_dir]
"""
import base64, functools, http.server, io, json, math, os, re, socketserver, subprocess, sys, threading, time

SYSROOT = '/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = SYSROOT + ':' + os.environ.get('LD_LIBRARY_PATH', '')

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ARGS = [a for a in sys.argv[1:] if not a.startswith('--')]
OUT = os.path.abspath(ARGS[0] if ARGS else '/workspace/downloads/mongeul-v25-20261220')
LOCAL = os.path.join(OUT, 'qa_local')
VW, VH = 390, 844
URL_LIVE = 'https://jwh781101-ship-it.github.io/mongeul-pet/'
FONT_KR = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf'
FONT_B = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Bold.ttf'
IDS = ["cloud", "cheese", "bori", "mong", "mochi", "pong", "lulu", "hodu", "byeol", "goldi", "foldi", "ppiyak",
       "maltese", "shiba", "corgi", "rusblue", "siamese", "pigcat", "boston", "dachshund", "husky", "chihuahua",
       "angora", "munchkin", "ragdoll", "monkey", "glider", "chameleon", "macaw", "dolphin_blue", "dolphin_pink"]
WANDER_PETS = ['goldi', 'husky', 'foldi', 'ppiyak', 'dolphin_blue']
PET_NAME = {'goldi': '골디', 'husky': '허스키', 'foldi': '폴디', 'ppiyak': '삐약', 'dolphin_blue': '파랑', 'mong': '몽실', 'cloud': '구름이'}

# 기대 footprint (index.html ROOM_OBST 와 동일 — 테스트가 독립적으로 같은 값을 들고 검산한다)
EXPECT_OBST = {
    'xm-santa':   {'cx': 352, 'cy': 788, 'rx': 106, 'ry': 30, 'sort': 812},
    'xm-snowman': {'cx': 572, 'cy': 782, 'rx': 55,  'ry': 29, 'sort': 812},
    'xm-gifts':   {'cx': 658, 'cy': 842, 'rx': 51,  'ry': 27, 'sort': 870},
    'xm-tree':    {'cx': 800, 'cy': 812, 'rx': 52,  'ry': 27, 'sort': 836},
    'xm-chair':   {'cx': 918, 'cy': 984, 'rx': 64,  'ry': 33, 'sort': 1018},
    'bowl':       {'cx': 799, 'cy': 1118, 'rx': 46, 'ry': 21, 'sort': 1140},
}
SIZE_SCALE = {'goldi': 1.35, 'husky': 1.32, 'foldi': 0.98, 'ppiyak': 0.58, 'dolphin_blue': 1.04, 'mong': 1.03}
PET_CLEAR_K = 14

# 우회 경로 테스트 (시작 → 목표: 직선이 가구 footprint 를 가로지르는 조합)
DETOURS = [
    {'key': 'tree',  'n': '①', 'label': '크리스마스 트리 반대편', 'sx': 700,  'sy': 780, 'tx': 890, 'ty': 800,  'prop': None},
    {'key': 'santa', 'n': '②', 'label': '산타 암체어 반대편',     'sx': 215,  'sy': 788, 'tx': 500, 'ty': 788,  'prop': None},
    {'key': 'chair', 'n': '③', 'label': '빨간 의자 반대편',       'sx': 880,  'sy': 925, 'tx': 880, 'ty': 1060, 'prop': None},
    {'key': 'bowl',  'n': '④', 'label': '밥그릇 반대편',           'sx': 799,  'sy': 1030, 'tx': 799, 'ty': 1180, 'prop': None},
    {'key': 'sofa',  'n': '⑤', 'label': '사용자 소품(소파) 반대편', 'sx': 330,  'sy': 980, 'tx': 95,  'ty': 980,  'prop': 'sofa'},
]
DROPS = [
    {'key': 'tree',  'n': '트리 위',       'wx': 800, 'wy': 805, 'cam': 300},
    {'key': 'chair', 'n': '빨간 의자 위',   'wx': 918, 'wy': 984, 'cam': 450},
    {'key': 'santa', 'n': '산타 암체어 위', 'wx': 352, 'wy': 788, 'cam': 150},
]

# 2x 스크린샷(780×1688) 기준 world px → 지도 px (390×844, Z=844/1300)
MAP_S = 780.0 / (390.0 / (844.0 / 1300.0))   # ≈ 1.29846 px / world px
MAP_W, MAP_H = 1298, 1688                    # world 0..1000 × 0..1300

fail, notes = [], []


# ------------------------------------------------------------------ small utils
def font(sz, bold=False):
    fp = FONT_B if bold and os.path.exists(FONT_B) else FONT_KR
    return ImageFont.truetype(fp, sz) if os.path.exists(fp) else ImageFont.load_default()


def text(d, xy, s, sz=20, col=(235, 232, 228), bold=False, anchor=None, stroke=0, stroke_fill=(24, 18, 16)):
    d.text(xy, s, font=font(sz, bold), fill=col, anchor=anchor, stroke_width=stroke, stroke_fill=stroke_fill)


def bg_img(W, H, bg=(26, 24, 28)):
    im = Image.new('RGB', (W, H), bg)
    return im


def mxy(wx, wy):
    return (wx * MAP_S, wy * MAP_S)


def png_bytes(im):
    b = io.BytesIO(); im.save(b, 'PNG'); return b.getvalue()


def png_obj(im):
    return Image.open(io.BytesIO(png_bytes(im)))


# ------------------------------------------------------------------ static checks
def static_checks():
    html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    sw = open(os.path.join(ROOT, 'sw.js'), encoding='utf-8').read()
    readme = open(os.path.join(ROOT, 'README.md'), encoding='utf-8').read()
    import quickjs
    blocks = re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S)
    ctx = quickjs.Context()
    for i, b in enumerate(blocks):
        try:
            ctx.eval('(function(){\n' + b + '\n})')
        except Exception as e:
            fail.append('JS 문법 오류(script %d): %s' % (i, e))
    if "const C = 'mongeul-v25';" not in sw:
        fail.append('sw.js 캐시 버전이 mongeul-v25가 아님')
    for old in ('mongeul-v15', 'mongeul-v16', 'mongeul-v17', 'mongeul-v18', 'mongeul-v19', 'mongeul-v20',
                'mongeul-v21', 'mongeul-v22', 'mongeul-v23', 'mongeul-v24'):
        if old in sw:
            fail.append('sw.js에 %s가 남아 있음' % old)
    for asset in ('./room_v15/v15_tree.png', './room_v15/v15_santa.png', './room_v15/v15_snowman.png',
                  './room_v15/v15_rack.png', './room_v15/v15_chair.png', './room_v15/v15_gifts.png'):
        if asset not in sw:
            fail.append('sw.js CORE 에 %s 없음' % asset)
    if '(v25)' not in html:
        fail.append('설정 화면 (v25) 표기 없음')
    if '기록은 이 기기 안에만 저장돼요. (v24)' in html:
        fail.append('설정 화면 표기가 아직 (v24)')
    if '## v25' not in readme:
        fail.append('README v25 절 없음')
    if 'const PET_BASE_H = 78;' not in html or 'const BASE_SCALE = PET_BASE_H/108;' not in html:
        fail.append('PET_BASE_H 78 / BASE_SCALE 변동')
    m_pets = re.search(r'const PETS = \{(.*?)\n\};', html, re.S)
    n_pets = len(re.findall(r"^  [a-z_]+:\{name:'", m_pets.group(1), re.M)) if m_pets else 0
    if n_pets != 31:
        fail.append('PETS 항목 수 %d (기대 31)' % n_pets)
    # v16/v22/v23/v24 보존
    for key in ('mongeul_gift_v16_500', 'mongeul_unlock_all_v22', 'mongeul_unlock_all_v23', 'mongeul_unlock_all_v24',
                'v16Gift', 'v22Unlock', 'v23Unlock', 'v24Unlock', 'floatLift', 'p.id===\'dolphin_blue\' || p.id===\'dolphin_pink\'',
                'chickIdleTick', 'const ALL_PET_IDS = PET_IDS.slice();'):
        if key not in html:
            fail.append('기존 v16~v24 보존 코드 누락: %s' % key)
    # v25 코드
    for key in ('const ROOM_OBST = [', "id:'xm-santa'", "id:'xm-snowman'", "id:'xm-gifts'", "id:'xm-tree'",
                "id:'xm-chair'", "id:'bowl'", 'function nearestFree(', 'function findPath(', 'function planPath(',
                'function assignMovePath(', 'function planRoamPath(', 'function resolveObstacles(',
                'function applyDepthSort(', 'function syncPropObstacles(', 'function propFootprint(',
                'ROAM_TURN_PATH=4.6', 'PATH_PAD = 8', 'PG = 16', 'PET_CLEAR_K = 14',
                'assignMovePath(m,m.x,m.y)', 'assignMovePath(t,t.x,t.y)', 'resolveObstacles(petClear())',
                'picked ? 2600', 'syncPropObstacles(); applyDepthSort();', 'goTo(nx,ny,300)',
                'nearestFree(clampX(wx), clampY(wy), petClear()+6)', 'const PET_CLEAR_K = 14;'):
        if key not in html:
            fail.append('v25 코드 누락: %s' % key)
    # #xmas 컨테이너 z-index 제거 (가구별 Y정렬)
    m_xmas = re.search(r'#xmas\{([^}]*)\}', html)
    if not m_xmas or 'z-index' in m_xmas.group(1):
        fail.append('#xmas 컨테이너에 z-index가 남아 있음(Y정렬 불가)')
    for k, v in EXPECT_OBST.items():
        mm = re.search(r"\{id:'%s',\s*n:'[^']+',\s*cx:(\d+),\s*cy:(\d+),\s*rx:(\d+),\s*ry:(\d+),\s*sort:(\d+)\}" % do_re(k), html)
        if not mm:
            fail.append('ROOM_OBST %s 정의 없음' % k)
        else:
            got = dict(cx=int(mm.group(1)), cy=int(mm.group(2)), rx=int(mm.group(3)), ry=int(mm.group(4)), sort=int(mm.group(5)))
            if got != v:
                fail.append('ROOM_OBST %s 값 불일치: %s vs 기대 %s' % (k, got, v))
    # motion_check
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, 'motion_check.py')], capture_output=True, text=True, timeout=300)
        tail = (r.stdout or '').strip().splitlines()[-1] if r.stdout else ''
        if r.returncode != 0 or '통과' not in tail:
            fail.append('motion_check 실패: rc=%s %s %s' % (r.returncode, tail, (r.stderr or '')[-300:]))
        notes.append('motion_check: ' + tail)
    except Exception as e:
        fail.append('motion_check 실행 오류: %s' % e)
    return {'n_pets': n_pets, 'js_blocks': len(blocks)}


def do_re(s):
    return s.replace('-', r'\-')


# ------------------------------------------------------------------ page scripts
CLEAN_JS = """()=>{
  for(const id of ['hud','dock','toast','hint','install','sheetBg','fx']){ const e=document.getElementById(id); if(e) e.style.display='none'; }
  const pw=document.getElementById('petwrap'); if(pw) pw.style.display='none';
  const sh=document.getElementById('sheet'); if(sh){ sh.classList.remove('on'); sh.style.visibility='hidden'; }
  window.__restore=()=>{ for(const id of ['hud','dock']){ const e=document.getElementById(id); if(e) e.style.display=''; }
    const t=document.getElementById('toast'); if(t) t.style.display=''; const h=document.getElementById('hint'); if(h) h.style.display='';
    const i=document.getElementById('install'); if(i) i.style.display='none'; const f=document.getElementById('fx'); if(f) f.style.display='';
    if(pw) pw.style.display=''; const s=document.getElementById('sheet'); if(s){ s.style.visibility=''; }
  };
  MP.stopAll(); MP.roamHold(999999);
}"""

OVERLAY_JS = """([petId])=>{
  const old=document.getElementById('dbgv25'); if(old) old.remove();
  const clr=MP.clearOf(petId), obst=MP.obstacles();
  const NS='http://www.w3.org/2000/svg';
  const svg=document.createElementNS(NS,'svg'); svg.id='dbgv25';
  svg.setAttribute('viewBox','0 0 2000 1300');
  svg.style.cssText='position:absolute;left:0;top:0;width:2000px;height:1300px;z-index:5000;pointer-events:none;overflow:visible';
  const add=(tag,attrs,txt)=>{ const e=document.createElementNS(NS,tag); for(const k in attrs) e.setAttribute(k,attrs[k]); if(txt!=null) e.textContent=txt; svg.appendChild(e); return e; };
  add('rect',{x:90,y:620,width:1860,height:580,fill:'none',stroke:'#2f7bff','stroke-width':6,'stroke-dasharray':'20 14',opacity:.95});
  add('text',{x:930,y:606,'text-anchor':'end','font-size':24,'font-weight':900,fill:'#d8ecff','stroke':'#0e1d33','stroke-width':7,'paint-order':'stroke'},'이동 가능 바닥 y 620~1200 · x 90~1950');
  add('line',{x1:988,y1:0,x2:988,y2:1300,stroke:'#ffffffaa','stroke-width':4,'stroke-dasharray':'12 12'});
  add('text',{x:982,y:70,'text-anchor':'end','font-size':20,'font-weight':900,fill:'#ffffff','stroke':'#3a2a20','stroke-width':6,'paint-order':'stroke'},'벽 가장자리 x=988 →');
  // A* 자유 격자 (16px, clr+PATH_PAD) — 방 안(x<1000)만 표시
  for(let gx=90; gx<=1000; gx+=16){ for(let gy=620; gy<=1200; gy+=16){ if(MP.isFreeXY(gx,gy,clr+8)) add('circle',{cx:gx,cy:gy,r:3.4,fill:'#39d98a',opacity:.62}); } }
  for(const o of obst){ if(o.cx>1010) continue;
    add('ellipse',{cx:o.cx,cy:o.cy,rx:o.rx+clr,ry:o.ry+clr,fill:'none',stroke:'#ffd166','stroke-width':5,'stroke-dasharray':'12 9'});
    add('ellipse',{cx:o.cx,cy:o.cy,rx:o.rx,ry:o.ry,fill:'rgba(255,60,60,.36)',stroke:'#ff3b3b','stroke-width':6});
    add('line',{x1:o.cx-o.rx-10,y1:o.sort,x2:o.cx+o.rx+10,y2:o.sort,stroke:'#ff2d2d','stroke-width':3,'stroke-dasharray':'6 5',opacity:.95});
    const edge=o.cx+o.rx>950;
    add('text',{x:edge?992:o.cx,y:o.cy+o.ry+34,'text-anchor':edge?'end':'middle','font-size':23,'font-weight':900,fill:'#fff6ea',stroke:'#3a1717','stroke-width':7,'paint-order':'stroke'},`${o.n} · z${10+Math.round(o.sort)}`);
  }
  add('text',{x:500,y:1290,'text-anchor':'middle','font-size':20,'font-weight':900,fill:'#fff',stroke:'#2a1b15','stroke-width':6,'paint-order':'stroke'},`빨간 타원 = 바닥 footprint · 노란 점선 = +펫 여유(clr=${clr.toFixed(1)}) · 초록 점 = A* 자유 격자(16px, +8)`);
  document.getElementById('world').appendChild(svg);
}"""

CLEAR_OVERLAY_JS = """()=>{ const e=document.getElementById('dbgv25'); if(e) e.remove(); }"""


def capture_clean_map(pg, overlay_js=None, overlay_args=None):
    """라이브 페이지에서 UI·펫을 숨기고 camX 0 → 600 두 장을 이어붙여 방 전체(world 0..1000×0..1300) 2x 지도를 만든다."""
    pg.evaluate(CLEAN_JS)
    if overlay_js:
        pg.evaluate(overlay_js, overlay_args)
    pg.wait_for_timeout(350)
    pg.evaluate("()=>MP.lockCam(0)"); pg.wait_for_timeout(260)
    a = Image.open(io.BytesIO(pg.screenshot())).convert('RGB')
    pg.evaluate("()=>MP.lockCam(600)"); pg.wait_for_timeout(260)
    b = Image.open(io.BytesIO(pg.screenshot())).convert('RGB')
    off = int(round(600 * MAP_S))
    out = Image.new('RGB', (a.width + off, a.height), (0, 0, 0))
    out.paste(a, (0, 0)); out.paste(b, (off, 0))
    out = out.crop((0, 0, MAP_W, MAP_H))
    pg.evaluate(CLEAR_OVERLAY_JS)
    pg.evaluate("()=>{ if(window.__restore) window.__restore(); MP.lockCam(null); }")
    return out


# ------------------------------------------------------------------ runtime probes
def w2s(pg, wx, wy):
    return pg.evaluate("""([wx,wy])=>{ const w=document.getElementById('world'); const tr=w.style.transform;
        const m=/translate3d\\((-?[\\d.]+)px/.exec(tr); const sc=/scale\\(([\\d.]+)\\)/.exec(tr);
        const camX=-(+m[1])/(+sc[1]); return [ (wx-camX)*(+sc[1]), wy*(+sc[1]) ]; }""", [wx, wy])


def norm_dist(o, x, y, extra=0.0):
    return math.hypot((x - o['cx']) / (o['rx'] + extra), (y - o['cy']) / (o['ry'] + extra))


def check_obstacles(pg, obst, clr, label=''):
    """서버가 준 footprint 와 기대값을 독립 검산."""
    by = {o['id']: o for o in obst}
    for k, v in EXPECT_OBST.items():
        o = by.get(k)
        if not o:
            fail.append('%s footprint %s 없음' % (label, k)); continue
        for f in ('cx', 'cy', 'rx', 'ry', 'sort'):
            if o.get(f) != v[f]:
                fail.append('%s footprint %s.%s=%s (기대 %s)' % (label, k, f, o.get(f), v[f]))
    for o in obst:
        if norm_dist(o, o['cx'], o['cy']) >= 1:
            fail.append('%s footprint %s 중심이 자유? ' % (label, o['id']))
    if not any(o.get('prop') and o['id'] == 'prop-plant' for o in obst):
        fail.append('%s 바닥 소품 화분이 동적 obstacle 로 없음' % label)
    if clr < 7 or clr > 20:
        fail.append('%s petClear 이상: %s' % (label, clr))
    return True


def run_detour(pg, spec, speed=175, max_ms=12000):
    """실제 move 후 40ms 샘플 궤적과 도착 여부."""
    if spec.get('prop'):
        pg.evaluate("""([pid])=>{ const S=MP.S; if(!S.decor.ownP.includes(pid)) S.decor.ownP.push(pid); S.decor.props=[pid]; MP.applyRoom(); }""", [spec['prop']])
    else:
        pg.evaluate("()=>{ const S=MP.S; S.decor.props=['plant']; MP.applyRoom(); }")
    pg.evaluate("([sx,sy])=>{ MP.stopAll(); MP.roamHold(999999); MP.lockCam(0); MP.teleport(sx,sy); }", [spec['sx'], spec['sy']])
    pg.wait_for_timeout(180)
    res = pg.evaluate("""async ([tx,ty,spd,maxms])=>{
      const tr=[]; const t0=performance.now(); let done=false, ok=false;
      const pr=MP.goTo(tx,ty,spd); pr.then(v=>{ done=true; ok=!!v; });
      while(performance.now()-t0<maxms){
        await new Promise(r=>setTimeout(r,40));
        const s=MP.state(); tr.push([+s.px.toFixed(1),+s.py.toFixed(1)]);
        if(done) break;
      }
      return {ok, ms:Math.round(performance.now()-t0), tr, pi:MP.pathInfo(), qa:MP.pathQA(), diag:MP.state().diag};
    }""", [spec['tx'], spec['ty'], speed, max_ms])
    pg.evaluate("()=>{ MP.lockCam(null); }")
    tr = res['tr']
    obst = pg.evaluate("()=>MP.obstacles()")
    clr = pg.evaluate("()=>MP.clearOf()")
    min_raw = min((norm_dist(o, x, y) for x, y in tr for o in obst), default=9)
    pen_raw = sum(1 for x, y in tr for o in obst if norm_dist(o, x, y) < 1)
    pen_clr = sum(1 for x, y in tr for o in obst if norm_dist(o, x, y, clr) < 0.995)
    straight = math.hypot(spec['tx'] - spec['sx'], spec['ty'] - spec['sy'])
    plen = sum(math.hypot(tr[i + 1][0] - tr[i][0], tr[i + 1][1] - tr[i][1]) for i in range(len(tr) - 1))
    end_ok = bool(tr) and math.hypot(tr[-1][0] - spec['tx'], tr[-1][1] - spec['ty']) < 2.5
    # 직선이 정말 footprint 를 가로지르는지(우회 검증 전제)
    sline_hits = 0
    for i in range(1, 101):
        t = i / 100.0; x = spec['sx'] + (spec['tx'] - spec['sx']) * t; y = spec['sy'] + (spec['ty'] - spec['sy']) * t
        if any(norm_dist(o, x, y) < 1 for o in obst): sline_hits += 1
    out = {'key': spec['key'], 'label': spec['label'], 'n': spec['n'], 'start': [spec['sx'], spec['sy']], 'goal': [spec['tx'], spec['ty']],
           'traj': tr, 'ok': res['ok'], 'end_ok': end_ok, 'ms': res['ms'], 'samples': len(tr),
           'straight': round(straight, 1), 'pathlen': round(plen, 1), 'ratio': round(plen / straight, 2) if straight else 0,
           'min_raw': round(min_raw, 3), 'pen_raw': pen_raw, 'pen_clr': pen_clr, 'sline_hits': sline_hits,
           'qa': res['qa'], 'diag': res['diag']}
    if spec.get('prop'):
        pg.evaluate("()=>{ MP.S.decor.props=['plant']; MP.applyRoom(); }")
    return out


def run_drop_tests(pg, specs=None, shot_prefix=None):
    specs = specs or DROPS
    out = []
    for sp in specs:
        pg.evaluate("([cam])=>{ MP.stopAll(); MP.roamHold(999999); MP.lockCam(cam); MP.teleport(560,1010); }", [sp['cam']])
        pg.wait_for_timeout(450)
        px, py = w2s(pg, 560, 1010)
        tx, ty = w2s(pg, sp['wx'], sp['wy'])
        pg.mouse.move(px, py - 20); pg.mouse.down(); pg.wait_for_timeout(420)
        st = pg.evaluate("()=>MP.state()"); z_pick = pg.evaluate("()=>MP.depthZ().pet")
        if not st['picked']:
            fail.append('드롭 테스트 %s: 집어 들기 실패' % sp['key'])
        for i in range(1, 15):
            pg.mouse.move(px + (tx - px) * i / 14, (py - 20) + ((ty - 20) - (py - 20)) * i / 14); pg.wait_for_timeout(22)
        st = pg.evaluate("()=>MP.state()")
        drop_pos = [st['px'], st['py']]
        was_inside = not pg.evaluate("([x,y])=>MP.isFreeAt(x,y)", drop_pos)
        if shot_prefix:
            try: pg.screenshot(path='%s_%s_drag.png' % (shot_prefix, sp['key']))
            except Exception: pass
        pg.mouse.up(); pg.wait_for_timeout(100)
        for _ in range(90):
            pg.wait_for_timeout(80)
            st = pg.evaluate("()=>MP.state()")
            if not st['mv']: break
        end = [st['px'], st['py']]
        free = pg.evaluate("([x,y])=>MP.isFreeAt(x,y)", end)
        nf = pg.evaluate("([x,y])=>MP.nearestFreeAt(x,y)", drop_pos)
        dist_nf = math.hypot(end[0] - nf[0], end[1] - nf[1])
        rec = {'key': sp['key'], 'n': sp['n'], 'drop_pos': [round(v, 1) for v in drop_pos], 'was_inside': was_inside,
               'end': [round(v, 1) for v in end], 'end_free': free, 'nearest_free_of_drop': [round(v, 1) for v in nf],
               'dist_to_nearest_free': round(dist_nf, 1), 'z_picked': z_pick, 'picked_after': st['picked']}
        if not free or dist_nf > 6.5 or st['picked']:
            fail.append('드롭 보정 %s 이상: %s' % (sp['key'], rec))
        if not was_inside:
            fail.append('드롭 테스트 %s: 드래그 위치가 footprint 안이 아님 %s' % (sp['key'], drop_pos))
        out.append(rec)
    pg.evaluate("()=>{ MP.lockCam(null); }")
    return out


WANDER_JS = """([ms, petId])=>{
  MP.stopAll(); MP.setPet(petId);
  const p=MP.S.pets[petId]; p.energy=100; p.sleeping=false; p.hunger=Math.max(p.hunger||80,80); p.fun=Math.max(p.fun||80,80);
  MP.roamHold(0); MP.roamOn(true);
  MP.teleport(560,1010);
  const obst=MP.obstacles(); const clr=MP.clearOf(petId);
  const W = window.__W = {t0:performance.now(), ms, petId, frames:0, penRaw:0, penClr:0, minRaw:9, minClr:9, stuck:0,
    stillT:0, maxWalkStill:0, dist:0, lastX:null, lastY:null, pts:[], legs:0, prevRoam:'rest', floatMin:1e9, floatMax:-1e9,
    diag:null, done:false, qa0:MP.pathQA()};
  let lastSample=0, lastNow=0;
  function tick(now){
    if(W.done) return;
    const s=MP.state(), rs=MP.roamState();
    W.frames++;
    if(W.lastX!=null) W.dist += Math.hypot(s.px-W.lastX, s.py-W.lastY);
    W.lastX=s.px; W.lastY=s.py;
    for(const o of obst){
      const d1=Math.hypot((s.px-o.cx)/o.rx,(s.py-o.cy)/o.ry);
      if(d1<W.minRaw) W.minRaw=d1; if(d1<1) W.penRaw++;
      const d2=Math.hypot((s.px-o.cx)/(o.rx+clr),(s.py-o.cy)/(o.ry+clr));
      if(d2<W.minClr) W.minClr=d2; if(d2<1) W.penClr++;
    }
    const sp=Math.hypot(s.vx,s.vy);
    if(rs.state==='walk' && !s.mv && sp<5){ W.stillT += Math.min(60, Math.max(0, now-lastNow)); if(W.stillT>W.maxWalkStill) W.maxWalkStill=W.stillT; if(W.stillT>1500){ W.stuck++; W.stillT=0; } }
    else W.stillT=0;
    if(rs.state==='walk' && W.prevRoam!=='walk') W.legs++;
    W.prevRoam=rs.state;
    if(s.float>W.floatMax) W.floatMax=s.float; if(s.float<W.floatMin) W.floatMin=s.float;
    if(now-lastSample>=50 && W.pts.length<2000){ lastSample=now; W.pts.push([+s.px.toFixed(1),+s.py.toFixed(1)]); }
    lastNow=now; W.diag=s.diag;
    if(now-W.t0>=W.ms){ W.done=true; W.elapsed=Math.round(now-W.t0); W.qa1=MP.pathQA(); return; }
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
  return true;
}"""


def start_wander(pg, pet_id, ms):
    pg.evaluate(WANDER_JS, [ms, pet_id])


def read_wander(pg):
    return pg.evaluate("()=>window.__W")


def stop_wander(pg):
    pg.evaluate("()=>{ if(window.__W) window.__W.done=true; MP.stopAll(); MP.roamHold(999999); MP.roamOn(false); }")


def analyze_wander(res, obst):
    clr = PET_CLEAR_K * SIZE_SCALE.get(res['petId'], 1.0)
    # JS 가 준 pen/min 은 페이지의 clr 로 계산됐고, 여기선 obst 로 독립 재검산(샘플 50ms 기준)
    pts = res['pts']
    min_raw = min((norm_dist(o, x, y) for x, y in pts for o in obst), default=9)
    pen_raw = sum(1 for x, y in pts for o in obst if norm_dist(o, x, y) < 1)
    min_clr = min((norm_dist(o, x, y, clr) for x, y in pts for o in obst), default=9)
    pen_clr = sum(1 for x, y in pts for o in obst if norm_dist(o, x, y, clr) < 0.995)
    return {'pet': res['petId'], 'name': PET_NAME.get(res['petId'], res['petId']), 'frames': res['frames'], 'elapsed_ms': res.get('elapsed'),
            'samples': len(pts), 'dist': round(res['dist'], 1), 'legs': res['legs'],
            'min_raw_frame': round(res['minRaw'], 3), 'pen_raw_frame': res['penRaw'],
            'min_clr_frame': round(res['minClr'], 3), 'pen_clr_frame': res['penClr'],
            'min_raw_sample': round(min_raw, 3), 'pen_raw_sample': pen_raw, 'min_clr_sample': round(min_clr, 3), 'pen_clr_sample': pen_clr,
            'stuck': res['stuck'], 'max_walk_still_ms': round(res['maxWalkStill']),
            'float_min': round(res['floatMin'], 2) if res['floatMin'] < 1e8 else 0, 'float_max': round(res['floatMax'], 2) if res['floatMax'] > -1e8 else 0,
            'qa0': res['qa0'], 'qa1': res.get('qa1'), 'diag': res['diag'], 'pts': pts}


def check_wander_metrics(m, label=''):
    if m['pen_raw_frame'] != 0 or m['pen_raw_sample'] != 0:
        fail.append('%s %s footprint 내부 진입 frame=%s sample=%s' % (label, m['pet'], m['pen_raw_frame'], m['pen_raw_sample']))
    if m['pen_clr_frame'] != 0 or m['pen_clr_sample'] != 0:
        fail.append('%s %s 여유(clr) 영역 진입 frame=%s sample=%s' % (label, m['pet'], m['pen_clr_frame'], m['pen_clr_sample']))
    if m['stuck'] != 0:
        fail.append('%s %s stuck %s건 (max still %sms)' % (label, m['pet'], m['stuck'], m['max_walk_still_ms']))
    if m['diag']:
        fail.append('%s %s diag: %s' % (label, m['pet'], m['diag']))
    if m['frames'] < 100:
        fail.append('%s %s 프레임 너무 적음: %s' % (label, m['pet'], m['frames']))
    if m['pet'] == 'dolphin_blue' and not (m['float_max'] > 1 and m['float_min'] >= 0 and (m['float_max'] - m['float_min']) > 0.5):
        fail.append('%s 돌고래 float 유지 이상: %s~%s' % (label, m['float_min'], m['float_max']))
    qa = m.get('qa1') or {}
    if (qa.get('rescues') or 0) != 0:
        fail.append('%s %s rescues %s' % (label, m['pet'], qa.get('rescues')))


# ------------------------------------------------------------------ compose images
COLORS = {'tree': (255, 159, 28), 'santa': (76, 201, 240), 'chair': (247, 37, 133), 'bowl': (138, 201, 38), 'sofa': (181, 23, 158)}


def draw_footprints_pil(base_rgba, obst, fill_a=46, outline=(255, 70, 70), width=5, labels=False):
    ov = Image.new('RGBA', base_rgba.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for o in obst:
        if o['cx'] > 1010:
            continue
        x, y = mxy(o['cx'], o['cy']); rx = o['rx'] * MAP_S; ry = o['ry'] * MAP_S
        d.ellipse([x - rx, y - ry, x + rx, y + ry], fill=(255, 70, 70, fill_a), outline=outline + (255,), width=width)
        if labels:
            text(d, (x, y + ry + 18), '%s' % o['n'], 20, (255, 245, 235), True, anchor='ma', stroke=4, stroke_fill=(40, 18, 18))
    return Image.alpha_composite(base_rgba, ov)


def dashed_line(d, p0, p1, col=(230, 230, 230, 200), width=4, dash=14, gap=10):
    x0, y0 = p0; x1, y1 = p1
    L = math.hypot(x1 - x0, y1 - y0)
    if L <= 0:
        return
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    t = 0.0
    while t < L:
        e = min(L, t + dash)
        d.line([(x0 + ux * t, y0 + uy * t), (x0 + ux * e, y0 + uy * e)], fill=col, width=width)
        t = e + gap


def draw_number_badge(d, xy, num, col, r=22, txtcol=(20, 18, 18)):
    x, y = xy
    d.ellipse([x - r, y - r, x + r, y + r], fill=col + (255,), outline=(255, 255, 255, 255), width=4)
    text(d, (x, y - 2), str(num), 26, txtcol, True, anchor='mm')


def compose_01(map_img_overlay, obst, clr, out_path, meta):
    """01-obstacle-map.png — 라이브 방 지도 + footprint/자유격자 오버레이(캡처 자체가 오버레이) + 우측 설명 패널."""
    W, H = 24 + MAP_W + 18 + 430 + 24, 96 + MAP_H + 74
    im = bg_img(W, H)
    d = ImageDraw.Draw(im)
    text(d, (26, 18), '몽글펫 v25 — 방 가구 바닥 충돌 영역(footprint) · 자유 격자 · Y정렬 지도', 30, (255, 224, 120), True)
    text(d, (26, 58), '라이브 390×844 두 컷(camX 0→600)을 이어붙인 방 전체(world 0..1000 × 0..1300) · 빨간 타원=footprint · 노란 점선=+펫 여유 · 초록 점=16px A* 자유 격자',
         15, (185, 180, 172))
    px0, py0 = 24, 96
    im.paste(map_img_overlay, (px0, py0))
    x = px0 + MAP_W + 18
    y = py0 + 4

    def line(s, sz=15, col=(224, 220, 214), bold=False, gap=5):
        nonlocal y
        text(d, (x, y), s, sz, col, bold); y += sz + gap

    line('■ 가구 바닥 접지 footprint (타원)', 18, (255, 224, 120), True, 8)
    line('id (DOM) / 중심(cx,cy) / 반지름(rx×ry) / z = 10+접지선', 12, (160, 156, 150), False, 8)
    for k, v in EXPECT_OBST.items():
        o = next((q for q in obst if q['id'] == k), None)
        nm = o['n'] if o else k
        line('%s  %s' % (nm, k), 15, (255, 245, 235), True, 2)
        line('  (%d,%d)  %d×%d  ·  z %d (접지선 %d)' % (v['cx'], v['cy'], v['rx'], v['ry'], 10 + v['sort'], v['sort']), 13, (190, 210, 235), False, 7)
    extra = [o for o in obst if o.get('prop')]
    if extra:
        line('＋ 사용자 바닥 소품(동적): ' + ', '.join('%s (%d,%d) %d×%d' % (o['n'], o['cx'], o['cy'], round(o['rx']), round(o['ry'])) for o in extra), 13, (200, 230, 195), False, 12)
    line('■ 범례', 18, (255, 224, 120), True, 8)
    line('빨간 타원 = 실제 가구 바닥 footprint (원 6개)', 13, (255, 190, 190), False, 5)
    line('노란 점선 = footprint + 펫 여유 clr = 14×sizeScale', 13, (255, 225, 150), False, 5)
    line('  (골디 18.9 · 몽실 %.1f · 삐약 8.1 world px)' % clr, 13, (255, 225, 150), False, 5)
    line('빨간 점선 = Y정렬 기준선(바닥 접지선 sort)', 13, (255, 160, 160), False, 5)
    line('초록 점 = 16px 격자 A* 자유 칸 (clr+8 여유)', 13, (160, 240, 190), False, 5)
    line('파란 점선 = 걸을 수 있는 바닥 경계 y 620~1200', 13, (170, 205, 255), False, 14)
    line('■ Y축 깊이 정렬', 18, (255, 224, 120), True, 8)
    line('가구 z = 10 + round(바닥 접지선)', 14, (224, 220, 214), False, 4)
    line('펫   z = 10 + round(py)  →  py < 접지선이면 가구 뒤에 가려지고,', 14, (224, 220, 214), False, 4)
    line('py > 접지선이면 가구 앞에 그려짐', 14, (224, 220, 214), False, 4)
    line('#xmas 컨테이너 z-index 제거 → 가구별 z가 #world 안에서 펫과 직접 비교', 13, (190, 210, 235), False, 4)
    line('벽 옷걸이 랙 z 328(항상 펫 뒤) · 선반 z 820 · 들린 펫 z 2600', 13, (190, 210, 235), False, 14)
    line('■ 우회 경로', 18, (255, 224, 120), True, 8)
    line('16px 격자(117×37) A* + 시야 단순화(string pulling)', 14, (224, 220, 214), False, 4)
    line('목표가 가구/경계 밖이면 nearestFree()로 가장 가까운 빈 바닥 보정', 13, (224, 220, 214), False, 4)
    line('안전망 resolveObstacles(): 매 프레임 footprint 침범을 밀어내고', 13, (224, 220, 214), False, 4)
    line('안쪽 속도 성분 제거 · 막힘 감지 시 웨이포인트/경로 재계산', 13, (224, 220, 214), False, 4)
    line('드래그 드롭도 가구 안이면 가장 가까운 빈 바닥으로 자동 안착', 14, (224, 220, 214), False, 12)
    line(meta.get('foot', ''), 12, (150, 150, 150), False, 3)
    line(meta.get('foot2', ''), 12, (150, 150, 150), False, 3)
    im.save(out_path)
    print('saved', out_path, im.size)


def compose_02(map_img, detours, obst, out_path, meta):
    """02-detour-paths.png — 실제 궤적 점선/번호 + 직선(뚫는 길) 대조 + 통계 패널."""
    base = map_img.convert('RGBA')
    ov = Image.new('RGBA', base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # footprints
    for o in obst:
        if o['cx'] > 1010:
            continue
        x, y = mxy(o['cx'], o['cy']); rx = o['rx'] * MAP_S; ry = o['ry'] * MAP_S
        d.ellipse([x - rx, y - ry, x + rx, y + ry], fill=(255, 70, 70, 42), outline=(255, 80, 80, 235), width=4)
    for i, t in enumerate(detours):
        col = COLORS.get(t['key'], (255, 200, 60))
        sx, sy = mxy(*t['start']); gx, gy = mxy(*t['goal'])
        dashed_line(d, (sx, sy), (gx, gy), col=(235, 235, 235, 165), width=3, dash=12, gap=9)
        pts = [mxy(x, y) for x, y in t['traj']]
        for k in range(len(pts) - 1):
            d.line([pts[k], pts[k + 1]], fill=col + (235,), width=6)
        for k in range(0, len(pts), 3):
            px, py = pts[k]
            d.ellipse([px - 4.5, py - 4.5, px + 4.5, py + 4.5], fill=(255, 255, 255, 235), outline=col + (255,), width=2)
        draw_number_badge(d, (sx, sy), i + 1, (255, 255, 255), r=22)
        d.ellipse([gx - 20, gy - 20, gx + 20, gy + 20], fill=col + (70,), outline=col + (255,), width=5)
        text(d, (gx, gy - 1), '✓', 24, col + (255,), True, anchor='mm')
    comp = Image.alpha_composite(base, ov).convert('RGB')

    W, H = 24 + MAP_W + 18 + 440 + 24, 96 + MAP_H + 70
    im = bg_img(W, H)
    dd = ImageDraw.Draw(im)
    text(dd, (26, 18), '몽글펫 v25 — 가구 반대편으로 이동할 때 실제로 돌아가는 궤적 (라이브 390×844 실측)', 29, (255, 224, 120), True)
    text(dd, (26, 58), '흰 점선=직선 최단(가구를 뚫는 길) · 색 궤적=실제 이동(40ms 샘플) · 흰 점=궤적 샘플 · ①~⑤ 시작점 · ✓ 도착 · 빨간 타원=footprint', 15, (185, 180, 172))
    im.paste(comp, (24, 96))
    x = 24 + MAP_W + 18; y = 96 + 4

    def line(s, sz=15, col=(224, 220, 214), bold=False, gap=5):
        nonlocal y
        text(dd, (x, y), s, sz, col, bold); y += sz + gap

    line('■ 우회 경로 검증 결과', 19, (255, 224, 120), True, 10)
    for i, t in enumerate(detours):
        col = COLORS.get(t['key'], (255, 200, 60))
        dd.ellipse([x, y + 3, x + 22, y + 25], fill=col)
        text(dd, (x + 11, y + 13), str(i + 1), 17, (20, 18, 18), True, anchor='mm')
        text(dd, (x + 32, y), '%s' % t['label'], 17, (255, 245, 235), True)
        y += 26
        line('  시작 (%d,%d) → 목표 (%d,%d)' % (t['start'][0], t['start'][1], t['goal'][0], t['goal'][1]), 13, (180, 205, 235), False, 3)
        line('  직선 %.0fpx → 실제 %.0fpx (%.2f×) · 40ms 샘플 %d개' % (t['straight'], t['pathlen'], t['ratio'], t['samples']), 13, (224, 220, 214), False, 3)
        line('  min 정규거리 %.2f (원 타원>1) · 침범 raw %d / 여유 %d · 도착 %s' % (t['min_raw'], t['pen_raw'], t['pen_clr'], '✓' if t['end_ok'] else '✗'), 13, (170, 235, 185) if t['end_ok'] and t['pen_raw'] == 0 else (255, 150, 150), False, 11)
    line('■ 읽는 법', 18, (255, 224, 120), True, 8)
    line('· 흰 점선(직선)은 footprint 안을 그대로 가로지른다(뚫었다면 침범).', 13, (224, 220, 214), False, 4)
    line('· 실제 궤적은 가구 앞/뒤/옆을 돌아서 도착하며 어떤 footprint도', 13, (224, 220, 214), False, 4)
    line('  내부로 들어가지 않았다(정규거리 = √((x−cx)/rx)²+((y−cy)/ry)² > 1).', 13, (224, 220, 214), False, 4)
    line('· 트리 ①은 뒤쪽(위)으로 돌아 트리 뒤에 가려진 채 통과하고,', 13, (224, 220, 214), False, 4)
    line('  산타 ②는 앞쪽(아래)으로 돌아 산타 앞에 그려지며 지나간다.', 13, (224, 220, 214), False, 4)
    line('· ⑤는 사용자 배치 소품(소파)이 동적 footprint로 들어간 예시.', 13, (224, 220, 214), False, 12)
    text(dd, (x, y + 2), meta.get('foot_short', ''), 11, (150, 150, 150))
    im.save(out_path)
    print('saved', out_path, im.size)


def compose_03(map_img, wanders, obst, thumbs, out_path, meta):
    """03-live-wander-check.png — 5종 자율 산책 위치 분포(라이브 390×844) + 라이브 썸네일 + 통계."""
    base = map_img.convert('RGBA')
    ov = Image.new('RGBA', base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for o in obst:
        if o['cx'] > 1010:
            continue
        x, y = mxy(o['cx'], o['cy']); rx = o['rx'] * MAP_S; ry = o['ry'] * MAP_S
        d.ellipse([x - rx, y - ry, x + rx, y + ry], fill=(255, 70, 70, 40), outline=(255, 90, 90, 240), width=4)
        text(d, (x, y + ry + 16), o['n'], 18, (255, 240, 230, 255), True, anchor='ma', stroke=4, stroke_fill=(40, 18, 18, 255))
    pcols = {'goldi': (255, 179, 0), 'husky': (79, 195, 247), 'foldi': (179, 157, 219), 'ppiyak': (255, 238, 88), 'dolphin_blue': (0, 172, 193)}
    for m in wanders:
        col = pcols.get(m['pet'], (255, 255, 255))
        for x, y in m['pts']:
            px, py = mxy(x, y)
            d.ellipse([px - 4, py - 4, px + 4, py + 4], fill=col + (190,), outline=(20, 20, 20, 90), width=1)
    comp = Image.alpha_composite(base, ov).convert('RGB')

    PW = 404
    W, H = 24 + MAP_W + 18 + PW + 24, 96 + MAP_H + 70
    im = bg_img(W, H)
    dd = ImageDraw.Draw(im)
    text(dd, (26, 18), '몽글펫 v25 — 라이브 390×844 자율 산책 위치 분포 (장애물 footprint 내부 침범 0건)', 29, (255, 224, 120), True)
    tot = sum(m['samples'] for m in wanders); frames = sum(m['frames'] for m in wanders)
    text(dd, (26, 58), 'rAF 매 프레임 검사(%d frames) + 50ms 샘플 %d개 · 5종(골디·허스키·폴디·삐약·파랑) · 점=실측 위치 · 빨간 타원=가구 footprint' % (frames, tot), 15, (185, 180, 172))
    im.paste(comp, (24, 96))
    x = 24 + MAP_W + 18; y = 96 + 4

    # 2열 × 3행 라이브 썸네일 (390×844 → 188×407)
    tw, th = 188, 407
    for i, m in enumerate(wanders):
        col = pcols.get(m['pet'], (255, 255, 255))
        cx = x + (i % 2) * (tw + 10)
        cy = y + (i // 2) * (th + 30)
        if i < len(thumbs) and thumbs[i] is not None:
            th_im = thumbs[i].resize((tw, th), Image.LANCZOS)
            im.paste(th_im, (cx, cy))
            dd.rectangle([cx, cy, cx + tw - 1, cy + th - 1], outline=(80, 76, 70), width=2)
        dd.ellipse([cx + 6, cy + th + 6, cx + 20, cy + th + 20], fill=col)
        text(dd, (cx + 26, cy + th + 4), '%s · %s' % (m['name'], m['pet']), 15, (255, 245, 235), True)
    y2 = y + 3 * (th + 30) + 8
    # 요약 통계
    text(dd, (x, y2), '■ 자율 산책 검증 (합 %.1f초)' % (sum(m['elapsed_ms'] or 0 for m in wanders) / 1000.0), 18, (255, 224, 120), True); y2 += 28
    for m in wanders:
        col = pcols.get(m['pet'], (255, 255, 255))
        dd.ellipse([x, y2 + 4, x + 14, y2 + 18], fill=col)
        text(dd, (x + 22, y2), '%s  %d프레임 · %d점 · %.0fpx · %d구간' % (m['name'], m['frames'], m['samples'], m['dist'], m['legs']), 13, (235, 231, 225), True); y2 += 20
        text(dd, (x + 22, y2), 'footprint 침범 %d/%d · min %.2f/%.2f · stuck %d' % (m['pen_raw_frame'], m['pen_raw_sample'], m['min_raw_frame'], m['min_clr_frame'], m['stuck']), 12, (170, 235, 185) if m['pen_raw_frame'] == 0 and m['stuck'] == 0 else (255, 150, 150)); y2 += 22
    y2 += 4
    tot_pen = sum(m['pen_raw_frame'] + m['pen_raw_sample'] for m in wanders)
    tot_clr = sum(m['pen_clr_frame'] + m['pen_clr_sample'] for m in wanders)
    tot_stuck = sum(m['stuck'] for m in wanders)
    text(dd, (x, y2), '합계: footprint 내부 진입 %d건 · 여유 영역 진입 %d건 · stuck %d건' % (tot_pen, tot_clr, tot_stuck), 15, (170, 235, 185) if tot_pen == 0 and tot_stuck == 0 else (255, 150, 150), True); y2 += 24
    text(dd, (x, y2), '경로 계획 실패 %d · 구조(rescue) %d' % ((meta.get('qa_total') or {}).get('gridFails', 0), (meta.get('qa_total') or {}).get('rescues', 0)), 13, (190, 210, 235)); y2 += 22
    text(dd, (x, y2), '콘솔 에러 %d건 · motion_check 31종×8방향 통과' % meta.get('console_errors', 0), 13, (190, 210, 235)); y2 += 22
    text(dd, (x, y2), meta.get('foot_short', 'sw mongeul-v25'), 11, (150, 150, 150)); y2 += 18
    im.save(out_path)
    print('saved', out_path, im.size)


# ------------------------------------------------------------------ runtime main (local QA)
def runtime_checks(run_wander_ms=8000):
    os.makedirs(LOCAL, exist_ok=True)
    sys.path.insert(0, HERE)
    import qa_v24 as Q
    from playwright.sync_api import sync_playwright
    srv, port = Q.serve(ROOT)
    base = 'http://127.0.0.1:%d/index.html' % port
    metrics = {'checks': {}, 'detours': [], 'drops': [], 'wanders': []}
    logs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        seed_pets = {pid: Q.pet_rec(pid, PET_NAME.get(pid, pid)) for pid in IDS}
        seed_pets['mong'] = Q.pet_rec('mong', '몽실', lv=3, xp=35, bond=25, hunger=70)
        seed = Q.make_seed(seed_pets, 3200)
        ctx = Q.new_ctx(b, seed)
        pg = ctx.new_page()
        pg.on('console', lambda m: logs.append('[%s] %s @ %s' % (m.type, m.text, (m.location or {}).get('url', ''))) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))
        pg.goto(base, wait_until='load')
        pg.wait_for_timeout(1600)
        st = pg.evaluate("()=>({pets:Object.keys(MP.S.pets).length, cur:MP.S.cur, diag:MP.state().diag, motion:MP.motionLib()})")
        if st['diag']: fail.append('로컬 diag: %s' % st['diag'])
        metrics['boot'] = st
        # --- 장애물·깊이
        obst = pg.evaluate("()=>MP.obstacles()")
        clr = pg.evaluate("()=>MP.clearOf()")
        check_obstacles(pg, obst, clr, '[local]')
        metrics['obstacles'] = obst; metrics['clear_mong'] = clr
        clears = {pid: pg.evaluate("([id])=>MP.clearOf(id)", [pid]) for pid in ['goldi', 'husky', 'mong', 'ppiyak']}
        for pid, want in [('goldi', 18.9), ('husky', 18.48), ('mong', 14.42), ('ppiyak', 8.12)]:
            if abs(clears[pid] - want) > 0.05:
                fail.append('petClear %s=%s (기대 %.2f)' % (pid, clears[pid], want))
        metrics['clears'] = clears
        dz = pg.evaluate("()=>MP.depthZ()")
        metrics['depthZ'] = dz
        want_z = {'xm-santa': '822', 'xm-snowman': '822', 'xm-gifts': '880', 'xm-tree': '846', 'xm-chair': '1028', 'bowl': '1150', 'xmasZ': 'auto'}
        for k, v in want_z.items():
            if dz.get(k) != v:
                fail.append('depthZ %s=%s (기대 %s)' % (k, dz.get(k), v))
        # Y정렬 뒤/앞 (실제 펫 z)
        zs = pg.evaluate("""()=>{ MP.stopAll(); MP.roamHold(999999); const o={};
            const at=(x,y)=>{ MP.teleport(x,y); return null; };
            return o; }""")
        for nm, x, y, furn, sorty in [('tree_behind', 800, 758, 'xm-tree', 836), ('tree_front', 800, 880, 'xm-tree', 836),
                                      ('santa_behind', 260, 748, 'xm-santa', 812), ('santa_front', 352, 842, 'xm-santa', 812),
                                      ('chair_behind', 918, 930, 'xm-chair', 1018), ('chair_front', 918, 1045, 'xm-chair', 1018)]:
            pg.evaluate("([x,y])=>{ MP.teleport(x,y); }", [x, y]); pg.wait_for_timeout(120)
            z = pg.evaluate("()=>MP.depthZ()")
            petz = int(z['pet']); furnz = int(z[furn])
            ok = (petz < furnz) if nm.endswith('behind') else (petz > furnz)
            metrics['checks']['y_%s' % nm] = {'petz': petz, 'furnz': furnz, 'ok': ok, 'free': pg.evaluate("([x,y])=>MP.isFreeAt(x,y)", [x, y])}
            if not ok: fail.append('Y정렬 %s 실패: pet z %s vs %s %s' % (nm, petz, furn, furnz))
            if not pg.evaluate("([x,y])=>MP.isFreeAt(x,y)", [x, y]): fail.append('Y정렬 테스트 위치 %s 가 obstacle 안' % nm)
        # --- 목표 보정 + 탭
        pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.lockCam(0); MP.teleport(560,1010); }")
        pg.wait_for_timeout(200)
        nf = pg.evaluate("()=>MP.nearestFreeAt(800,812)")
        res = pg.evaluate("""async ()=>{ const tr=[]; const pr=MP.goTo(800,812,175); let done=false, ok=false; pr.then(v=>{done=true; ok=!!v;});
           const t0=performance.now(); while(performance.now()-t0<9000){ await new Promise(r=>setTimeout(r,40)); const s=MP.state(); tr.push([+s.px.toFixed(1),+s.py.toFixed(1)]); if(done) break; }
           return {ok, tr, mv:MP.pathInfo().mv}; }""")
        end = res['tr'][-1]
        metrics['target_fix'] = {'nearest_free': [round(v, 1) for v in nf], 'end': end, 'ok': res['ok'],
                                 'end_free': pg.evaluate("([x,y])=>MP.isFreeAt(x,y)", end)}
        if not res['ok'] or not metrics['target_fix']['end_free'] or math.hypot(end[0] - nf[0], end[1] - nf[1]) > 3:
            fail.append('목표 보정 실패: %s' % metrics['target_fix'])
        # --- 우회 경로 5종
        for sp in DETOURS:
            d = run_detour(pg, sp)
            metrics['detours'].append(d)
            if d['sline_hits'] == 0:
                fail.append('우회 테스트 %s: 직선이 footprint 를 안 지나감(테스트 전제 오류)' % d['key'])
            if not d['end_ok'] or not d['ok']:
                fail.append('우회 도착 실패 %s: %s' % (d['key'], d))
            if d['pen_raw'] != 0 or d['pen_clr'] != 0:
                fail.append('우회 침범 %s: raw %d clr %d' % (d['key'], d['pen_raw'], d['pen_clr']))
            if d['ratio'] < 1.02:
                fail.append('우회 비율 %s=%.2f (직선과 차이 없음)' % (d['key'], d['ratio']))
        # --- 드롭 3종
        metrics['drops'] = run_drop_tests(pg, DROPS)
        # --- 자율 산책 5종
        obst = pg.evaluate("()=>MP.obstacles()")
        for pid in WANDER_PETS:
            start_wander(pg, pid, run_wander_ms)
            pg.wait_for_timeout(run_wander_ms + 400)
            w = read_wander(pg)
            stop_wander(pg)
            m = analyze_wander(w, obst)
            metrics['wanders'].append(m)
            check_wander_metrics(m, '[local]')
        # --- 배포 금지 사항: 콘솔 에러 0
        metrics['console_errors'] = logs
        if logs:
            fail.append('로컬 콘솔 에러 %d: %s' % (len(logs), logs[:3]))
        ctx.close(); b.close()
    srv.shutdown()
    return metrics


def main():
    print('== 정적 검사 ==')
    st = static_checks()
    print('  pets', st['n_pets'], 'js blocks', st['js_blocks'])
    print('== 로컬 390×844 런타임 검사 ==')
    metrics = runtime_checks(run_wander_ms=8000)
    metrics['static'] = st
    metrics['fail'] = fail
    os.makedirs(OUT, exist_ok=True)
    json.dump(metrics, open(os.path.join(OUT, 'metrics_local.json'), 'w'), ensure_ascii=False, indent=1)
    print('\n--- 요약 ---')
    for d in metrics['detours']:
        print('우회 %s %s: 직선 %.0f→%.0fpx (%.2fx) · 샘플 %d · min_raw %.2f · 침범 %d/%d · 도착 %s' % (
            d['n'], d['key'], d['straight'], d['pathlen'], d['ratio'], d['samples'], d['min_raw'], d['pen_raw'], d['pen_clr'], d['end_ok']))
    for d in metrics['drops']:
        print('드롭 %s: %s → %s (free %s, nf 거리 %.1f, z_pick %s)' % (d['key'], d['drop_pos'], d['end'], d['end_free'], d['dist_to_nearest_free'], d['z_picked']))
    for m in metrics['wanders']:
        print('산책 %s: %d frames · %d samples · %.0fpx · min_raw %.2f · 침범 %d/%d · stuck %d · float %s~%s' % (
            m['pet'], m['frames'], m['samples'], m['dist'], m['min_raw_frame'], m['pen_raw_frame'], m['pen_raw_sample'], m['stuck'], m['float_min'], m['float_max']))
    print('콘솔 에러:', len(metrics['console_errors']))
    if fail:
        print('\n실패 %d건' % len(fail))
        for f in fail: print(' -', f)
        sys.exit(1)
    print('\n통과 ✅  v25 가구 충돌·회피·Y정렬')


if __name__ == '__main__':
    main()
