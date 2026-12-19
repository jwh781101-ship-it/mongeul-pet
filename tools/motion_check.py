#!/usr/bin/env python3
"""몽글펫 모션 규칙 검사 (v9) — index.html 의 chooseFrame / updateAngle 실제 코드를 그대로 불러와 돌린다.

v9 규칙
 1) 걷기/달리기 중에는 애교 컷(row 3 col 1~3)이 절대 나오면 안 된다.
 2) 8방향 각도 링(→ ↘ ↓ ↙ ← ↖ ↑ ↗)이 방향을 정한다 — 45°마다 한 칸, 한 번에 한 칸씩만 넘어간다.
 3) 각도는 일정 각속도(걷는 중 4.2rad/s, 거의 서 있을 때 7.2rad/s)로만 움직인다 — 휙 튀지 않는다.
 4) 링 칸이 바뀔 때마다 80~120ms 크로스페이드가 걸린다(이전 자세와 새 자세를 겹쳐 그린다).
 5) 좌↔우 180° 반전도 중간 각도(↘ ↓ ↙ 또는 ↗ ↑ ↖)를 순서대로 밟는다. 카드 뒤집힘(가로 접힘)은 없다.
 6) 가만히 있으면 row 3 col 0 고정, 애교는 showCute() 가 살아있는 동안만 row 3 col 1~3 순환.

사용: python3 tools/motion_check.py   (quickjs 모듈 필요)
"""
import json
import os
import re
import sys

try:
    import quickjs
except ImportError:
    sys.exit('quickjs 모듈이 필요합니다: pip install quickjs')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
spr = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))

IDS = ["cloud", "cheese", "bori", "mong", "mochi", "pong", "lulu", "hodu", "byeol", "goldi", "foldi", "ppiyak", "maltese", "shiba", "corgi", "rusblue", "siamese", "pigcat", "boston", "dachshund", "husky", "chihuahua", "angora", "munchkin", "ragdoll", "monkey", "glider", "chameleon", "macaw", "dolphin_blue", "dolphin_pink"]
RING_DEG = [0, 45, 90, 135, 180, 225, 270, 315]
DIRS = [
    ('right', (160, 0), 0), ('down-right', (110, 110), 1), ('down', (0, 160), 2),
    ('down-left', (-110, 110), 3), ('left', (-160, 0), 4), ('up-left', (-110, -110), 5),
    ('up', (0, -160), 6), ('up-right', (110, -110), 7),
]
fail = []


def grab(name):
    i = html.index('function ' + name + '(')
    j = html.index('{', i)
    depth = 0
    for k in range(j, len(html)):
        if html[k] == '{':
            depth += 1
        elif html[k] == '}':
            depth -= 1
            if depth == 0:
                return html[i:k + 1]
    raise SystemExit('not found: ' + name)


def grab_to(marker, end):
    i = html.index(marker)
    j = html.index(end, i)
    return html[i:j + len(end)]


RING_SRC = grab_to('const RING=[', '];')
CONST_SRC = grab_to('const ANG_SLOW=', ';')
ANGDIFF_SRC = grab_to('const angDiff=', ';')
SLOT_SRC = grab_to('const slotOf=', ';')
VIS_SRC = grab_to('let visAngle=', ';')
reset_src = re.search(r'function resetAngle\(a\)\{[^\n]*\}', html).group(0)

HARNESS = """
const SPR = %s;
const PET_BASE_H = %d;              // v14: index.html의 PET_BASE_H를 그대로 가져온다
const SIZE = PET_BASE_H/108;        // v14: 몸높이 배율(0.5)
let now=1000000;
function NOW(){ return now; }
const clamp=(v,a=0,b=100)=>Math.max(a,Math.min(b,v));
function depth(){ return 1; }
let vx=0, vy=0, px=0, py=0, picked=false, pose='happy';
let walkPhase=0, gaitHz=1.6, walkFrame=0;
let anim={row:3,col:0,mirror:false}, lastFrameCol=-1, lastRow=-1, lastMirror=false;
let cuteUntil=0, cuteStart=0;
let fadeFrom=null, fadeT0=0, fadeDur=0, fadeShift=0;
let roam={state:'rest'};
let mv=null;
let blinkUntil=0;  // v12: 깜빡임(눈 감기 컷) 창 — 기본 0이면 깜빡이지 않는다
function dust(){}
const CUTE_CYCLE=[1,2,1,3];
let pet={id:'cloud',sleeping:false};
function sizeScaleOf(id){ return 1; }   // v15: 하네스에서는 기준 배율(1.0)로 검사
function P(){ return pet; }
""" % (json.dumps(spr), int(re.search(r'const PET_BASE_H\s*=\s*(\d+)', html).group(1)))

HARNESS += '\n'.join([RING_SRC, VIS_SRC, CONST_SRC, ANGDIFF_SRC, SLOT_SRC, reset_src,
                      grab('angRateFor'), grab('updateAngle'), grab('startFade'), grab('fadeAlpha'),
                      grab('gaitHzFor'), grab('chooseFrame')])

HARNESS += r"""
function reset(a){
  now=1000000; vx=vy=0; px=py=0; picked=false; pose='happy';
  walkPhase=0; gaitHz=1.6; walkFrame=0;
  anim={row:3,col:0,mirror:false}; lastFrameCol=-1; lastRow=-1; lastMirror=false;
  cuteUntil=0; cuteStart=0; fadeFrom=null; fadeT0=0; fadeDur=0; fadeShift=0;
  roam={state:'rest'}; mv=null;
  resetAngle(a);
}
function tick(dt, nvx, nvy, moving){
  vx=nvx*SIZE; vy=nvy*SIZE;   // v14: 검사 입력은 v13 기준 속도 — 몸높이 배율을 곱해 world px/s로 환산
  const speed=Math.hypot(vx,vy);
  const w = !!moving && speed>14*SIZE;
  if(w){ gaitHz=gaitHzFor(speed); walkPhase+=gaitHz*dt; walkFrame=Math.floor(walkPhase*4)%4; }
  const prev=visAngle;
  updateAngle(now,dt,w);
  const dvis=Math.abs(angDiff(prev,visAngle));
  now += dt*1000;
  chooseFrame(now,dt,w,speed,pet);
  return {row:anim.row,col:anim.col,mirror:anim.mirror,ring:ringIdx,vis:+visAngle.toFixed(4),
          dvis:+dvis.toFixed(5),rate:+angRateFor(speed).toFixed(3),fadeDur,
          fadeAge:fadeDur?now-fadeT0:0,fresh:!!(fadeDur>0&&(now-fadeT0)<=fadeDur+1.5)};
}
function run(seq, a0){
  reset(a0);
  const out=[];
  for(const seg of seq){ for(let i=0;i<seg[2];i++) out.push(tick(1/60,seg[0],seg[1],true)); }
  return out;
}
function idle(sec, a0){
  reset(a0===undefined?Math.PI/2:a0);
  const o=[]; for(let i=0;i<sec*60;i++) o.push(tick(1/60,0,0,false)); return o;
}
function cute(sec, a0){
  reset(a0===undefined?Math.PI/2:a0);
  cuteUntil=now+1500; cuteStart=now;
  const o=[]; for(let i=0;i<sec*60;i++) o.push(tick(1/60,0,0,false)); return o;
}
"""

ctx = quickjs.Context()
ctx.eval(HARNESS)


def ev(arg, a0=None):
    if isinstance(arg, str):
        js = arg
    else:
        js = 'run(%s, %s)' % (json.dumps(arg), 'undefined' if a0 is None else json.dumps(a0))
    return json.loads(ctx.eval('JSON.stringify(' + js + ')'))


ring_cells = ev('RING')
print('각도 링:', ', '.join('%d°=row%d%s' % (RING_DEG[i], c['row'], '(반전)' if c['mirror'] else '')
                          for i, c in enumerate(ring_cells)))

# ---------- 0) 코드 수준: 뒤집힘/접힘 장치가 남아 있지 않은가 ----------
for bad in ('flipSquash', 'upSideAnim', 'downAnim', 'sideDir', 'startTurn(', 'scanDir('):
    if bad in html:
        fail.append('v9: 예전 방향 전환 장치가 남아 있음 — %s' % bad)
if re.search(r'cvx\.scale\(sx', html) or re.search(r'scaleX\(1\s*→\s*0\.2', html) or 'flipSquash' in html:
    fail.append('v9: scaleX 가로 접힘이 남아 있음')
expect_rows = {0: 0, 1: 5, 2: 4, 3: 5, 4: 0, 5: 1, 6: 1, 7: 1}
expect_mirror = {0: False, 1: False, 2: False, 3: True, 4: True, 5: True, 6: False, 7: False}
for i, c in enumerate(ring_cells):
    if c['row'] != expect_rows[i] or bool(c['mirror']) != expect_mirror[i]:
        fail.append('v9 링 %d° 매핑이 row%d mirror=%s (기대 row%d mirror=%s)'
                    % (RING_DEG[i], c['row'], c['mirror'], expect_rows[i], expect_mirror[i]))

# ---------- 1) 8방향 정착: 방향별로 링 칸이 맞는가 ----------
for pid in IDS:
    ctx.eval("pet={id:'%s',sleeping:false};" % pid)
    run_map = spr[pid].get('run', 1)
    for name, (vx, vy), slot in DIRS:
        fr = ev([[vx, vy, 100]], 1.5708)          # 아래(90°)에서 출발 → 모든 방향이 '회전'이 된다
        tail = fr[-12:]
        bad = [f for f in tail if f['ring'] != slot or f['row'] != expect_rows[slot] or bool(f['mirror']) != expect_mirror[slot]]
        if bad:
            fail.append('%s/%s: 마지막 자세 ring%d row%d mirror%s (기대 ring%d row%d mirror%s)'
                        % (pid, name, tail[-1]['ring'], tail[-1]['row'], tail[-1]['mirror'], slot,
                           expect_rows[slot], expect_mirror[slot]))
        cute = [f for f in fr if f['row'] == 3 and f['col'] > 0]
        if cute:
            fail.append('%s/%s: 걷는데 애교 컷 %d프레임' % (pid, name, len(cute)))
        if name == 'right' and run_map == 1:
            fast = ev([[300, 0, 90]], 0.0)
            if fast[-1]['row'] != 2:
                fail.append('%s/run-right: 빠를 때 달리기 행(row 2) 아님 %s' % (pid, fast[-1]))

# ---------- 2) 각도 연속성 + 한 칸씩 넘어가기 + 크로스페이드 ----------
def check_turn(label, fr, from_slot, to_slot):
    rings = [f['ring'] for f in fr]
    changes = [i for i in range(1, len(rings)) if rings[i] != rings[i - 1]]
    if not changes:
        fail.append('%s: 링이 전혀 안 돌았다' % label)
        return None
    for i in changes:
        step = (rings[i] - rings[i - 1]) % 8
        if step not in (1, 7):
            fail.append('%s: 링이 %d칸 jump (%d→%d)' % (label, step if step < 4 else 8 - step, rings[i - 1], rings[i]))
    for i in changes:
        f = fr[i]
        cell_changed = (f['row'] != fr[i - 1]['row']) or (bool(f['mirror']) != bool(fr[i - 1]['mirror']))
        if cell_changed:
            if not (78 <= (f['fadeDur'] or 0) <= 120):
                fail.append('%s: 회전 크로스페이드 %sms (80~120ms 아님)' % (label, f['fadeDur']))
            if not f['fresh']:
                fail.append('%s: 회전 순간에 크로스페이드가 안 걸림 (row%d→%d)' % (label, fr[i - 1]['row'], f['row']))
        if f['row'] == 3:
            fail.append('%s: 회전 중 애교·대기 컷(row 3)이 끼어듦' % label)
    # 각속도 상한
    over = [f for f in fr if f['dvis'] > f['rate'] / 60 * 1.03]
    if over:
        fail.append('%s: 각도가 상한보다 빨리 튐 %d프레임 (%.4f > %.4f)'
                    % (label, len(over), over[0]['dvis'], over[0]['rate'] / 60))
    # 중간 자세를 실제로 밟았는가 — 시작과 끝 사이 칸 수
    path = [rings[0]] + [rings[i] for i in changes]
    steps = 0
    for i in range(1, len(path)):
        steps += (path[i] - path[i - 1]) % 8
    if from_slot is not None and to_slot is not None:
        want = (to_slot - from_slot) % 8
        want = min(want, 8 - want)
        if steps < want:
            fail.append('%s: 중간 자세를 건너뜀 (경유 %d칸, 최소 %d칸)' % (label, steps, want))
    return path


# 오른쪽 → 왼쪽 (180° 반전): 반드시 ↘ ↓ ↙ 또는 ↗ ↑ ↖ 를 거친다
fr = ev([[160, 0, 45], [-160, 0, 90]], 0.0)
path = check_turn('right→left', fr, 0, 4)
if path:
    print('right→left 경유 링:', ' → '.join(str(p) for p in path))
    if fr[-1]['ring'] != 4 or not fr[-1]['mirror']:
        fail.append('right→left: 마지막이 ← (ring4, 반전) 아님 %s' % fr[-1])
    if len(path) < 5:
        fail.append('right→left: 중간 자세가 %d칸뿐 (5칸 이상이어야 자연스럽다)' % len(path))
    # 180° 도는 데 걸린 시간
    t = None
    for i, f in enumerate(fr):
        if i > 45 and f['ring'] == 4:
            t = (i - 45) / 60
            break
    if t is None:
        fail.append('right→left: 90프레임 안에 ← 로 못 감')
    else:
        print('right→left: 몸이 도는 데 %.2f초 (걷는 중 4.2rad/s 기준 0.75초)' % t)
        if not (0.45 <= t <= 1.05):
            fail.append('right→left: 회전 %.2f초 (0.45~1.05초 기대)' % t)

# 오른쪽 위 → 왼쪽 위 (뒷모습 좌우): ↑ 를 거쳐 반전이 한 번만
fr = ev([[110, -110, 50], [-110, -110, 90]], -0.7854)
path = check_turn('up-right→up-left', fr, 7, 5)
if path:
    print('up-right→up-left 경유 링:', ' → '.join(str(p) for p in path))
    tail = fr[-12:]
    if not all(f['row'] == 1 and f['mirror'] for f in tail):
        fail.append('up-right→up-left: 끝이 row1 반전(↖) 아님 %s' % tail[-1])
    flips = sum(1 for i in range(1, len(fr)) if fr[i]['mirror'] != fr[i - 1]['mirror'])
    if flips != 1:
        fail.append('up-right→up-left: 좌우 반전이 %d번 (1번이어야 한다)' % flips)

# 아래 대각선: ↘ 와 ↙ 를 거쳐 ↓ 로
fr = ev([[160, 160, 60], [-160, 160, 90]], 1.5708)
path = check_turn('down-right→down-left', fr, 1, 3)
if path:
    print('down-right→down-left 경유 링:', ' → '.join(str(p) for p in path))

# ---------- 3) 가만히 / 애교 ----------
for pid in IDS:
    ctx.eval("pet={id:'%s',sleeping:false};" % pid)
    bad = [f for f in ev('idle(20)') if not (f['row'] == 3 and f['col'] == 0)]
    if bad:
        fail.append('%s/idle: 가만히 있는데 다른 컷 %d프레임' % (pid, len(bad)))
    seq = []
    for f in ev('cute(2.5)'):
        if not seq or seq[-1] != f['col']:
            seq.append(f['col'])
    if not set(seq) & {1, 2, 3}:
        fail.append('%s/cute: 애교 컷이 안 나옴 %s' % (pid, seq))
    if seq[-1] != 0:
        fail.append('%s/cute: 애교가 끝나도 기본 컷으로 안 돌아옴 %s' % (pid, seq))

# v12: 깜빡임 — blinkUntil 창(약 120ms) 동안만 눈 감은 컷(col2), 끝나면 바로 기본 컷(col0)
ctx.eval("pet={id:'cloud',sleeping:false};")
ctx.eval("reset(Math.PI/2); blinkUntil = now + 120;")
bfr = json.loads(ctx.eval("JSON.stringify((()=>{const a=[];for(let i=0;i<30;i++) a.push(tick(1/60,0,0,false));return a;})())"))
closed = [f for f in bfr if f['row'] == 3 and f['col'] == 2]
after = bfr[-10:]
if not (4 <= len(closed) <= 10):
    fail.append('v12 blink: 눈 감은 컷 %d프레임 (5~9 기대)' % len(closed))
if any(f['col'] != 0 for f in after):
    fail.append('v12 blink: 깜빡임이 끝나도 기본 컷으로 안 돌아옴')
print('깜빡임: %d프레임(%.0fms) 눈 감은 컷 → 기본 컷 복귀' % (len(closed), len(closed) / 60 * 1000))

# ---------- 4) 걷기 회전의 부드러움: 45° 넘어가는 간격 ----------
gaps = []
fr = ev([[160, 0, 120], [-160, 0, 120]], 1.5708)
rings = [f['ring'] for f in fr]
idx = [i for i in range(1, len(rings)) if rings[i] != rings[i - 1]]
if len(idx) >= 2:
    gaps = [(b - a) / 60 * 1000 for a, b in zip(idx, idx[1:])]
    if min(gaps) < 70:
        fail.append('45° 칸 넘어가는 간격이 %dms 로 너무 짧다(휙휙 도는 느낌)' % round(min(gaps)))
    print('45° 칸 간격: %s ms' % ', '.join(str(round(g)) for g in gaps[:8]))

print('%d종 캐릭터 × 8방향 정착 + 반전 3종 + 가만히 + 애교 검사' % len(IDS))
if fail:
    print('실패 %d건' % len(fail))
    for f in fail:
        print(' -', f)
    sys.exit(1)
print('통과: 방향은 각도 링을 한 칸씩 밟고, 칸 전환마다 80~120ms 크로스페이드, 가로 접힘·즉시 반전 없음')
