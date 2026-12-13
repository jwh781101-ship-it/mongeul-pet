#!/usr/bin/env python3
"""몽글펫 모션 규칙 검사 (v6) — index.html 의 chooseFrame/scanDir 실제 코드를 그대로 불러와 돌린다.

규칙
 1) 걷기/달리기 중에는 애교 컷(row 3 col 1~3)이 절대 나오면 안 된다.
 2) 좌·우·대각선·아래 이동 = row 0 (빠르면 row 2, 호두는 row 0), 위 이동 = row 1.
 3) 좌우 방향 전환만 정면 컷(row 3 col 0)을 약 110ms 경유한다.
 4) 가만히 있으면 row 3 col 0 고정.
 5) 애교는 showCute() 가 살아있는 동안만 row 3 col 1~3 을 순환한다.

사용: python3 tools/motion_check.py   (quickjs 모듈 필요)
"""
import json
import os
import sys

try:
    import quickjs
except ImportError:
    sys.exit('quickjs 모듈이 필요합니다: pip install quickjs')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
spr = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))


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


HARNESS = """
const SPR = %s;
let animClock=0, walkFrame=0, lastFrameCol=-1, lastRow=-1, lastMirror=false, sideDir='R', cuteUntil=0, cuteStart=0;
let walkPhase=0, gaitHz=1.6, lastStepAt=0;
let fadeFrom=null, fadeT0=0, fadeDur=0;
let anim={row:3,col:0,mirror:false}, turn=null, dir='R', faceCooldown=0, turnDur=110;
let vx=0, vy=0, px=0, py=0, now=1000000, face=1, pose='happy', picked=false;
let upSide='R', upSideAnim=null, upFlipCd=0, upMode=false;
let downSide='R', downAnim=null, downFlipCd=0, downMode=false;
const UP_IN=0.55, UP_OUT=0.4, UP_SIDE_VX=26;
const DOWN_IN=0.5, DOWN_OUT=0.4, FRONT_STEEP=1.7;
function NOW(){ return now; }
const CUTE_CYCLE=[1,2,1,3];
let pet={id:'cloud',sleeping:false};
let mv=null, roam={state:'rest'};
function dust(){}
function sndTurn(){}
function startTurn(to){ if(turn||now<faceCooldown) return; if(to===dir) return;
  turn={t0:now,dur:turnDur,from:dir,to}; faceCooldown=now+200; }
const clamp=(v,a=0,b=100)=>Math.max(a,Math.min(b,v));
function depth(){ return 1; }
function showCute(ms){ if(now>=cuteUntil) cuteStart=now; cuteUntil=Math.max(cuteUntil,now+ms); }
""" % json.dumps(spr)

HARNESS += grab('gaitHzFor') + '\n' + grab('startFade') + '\n' + grab('fadeAlpha') + '\n' + grab('chooseFrame') + '\n' + grab('scanDir') + '\n'

HARNESS += r"""
function reset(){
  animClock=0; walkFrame=0; lastFrameCol=-1; lastRow=-1; lastMirror=false; sideDir='R'; cuteUntil=0; cuteStart=0;
  walkPhase=0; gaitHz=1.6; fadeFrom=null; fadeT0=0; fadeDur=0;
  anim={row:3,col:0,mirror:false}; turn=null; dir='R'; faceCooldown=0; vx=vy=0; now=1000000;
  pose='happy'; picked=false; upSide='R'; upSideAnim=null; upFlipCd=0; upMode=false;
  downSide='R'; downAnim=null; downFlipCd=0; downMode=false;
}
function tick(dt, nvx, nvy, moving){
  vx=nvx; vy=nvy;
  if(Math.abs(vx)>14) sideDir = vx<0?'L':'R';
  const speed=Math.hypot(vx,vy);
  const w = moving && speed>14;
  if(w){ gaitHz=gaitHzFor(speed); walkPhase+=gaitHz*dt; walkFrame=Math.floor(walkPhase*4)%4; }
  if(w && !turn) scanDir();
  if(turn){ const p=(now-turn.t0)/turn.dur; if(p>=1){ dir=turn.to; face=(dir==='R'?'1':'-1')*1; turn=null; } }
  now += dt*1000;
  chooseFrame(now,dt,w,speed,pet);
  return {row:anim.row,col:anim.col,mirror:anim.mirror,turn:!!turn,upSide,upMode,flip:!!upSideAnim,fadeDur,gaitHz:+gaitHz.toFixed(2),fadeFresh:!!(fadeDur>0 && (now-fadeT0)<=fadeDur+1)};
}
function walk(vxx,vyy,frames){ reset(); const o=[]; for(let i=0;i<frames;i++) o.push(tick(1/60,vxx,vyy,true)); return o; }
function idle(sec){ reset(); const o=[]; for(let i=0;i<sec*60;i++) o.push(tick(1/60,0,0,false)); return o; }
function cute(sec){ reset(); showCute(1500); const o=[]; for(let i=0;i<sec*60;i++) o.push(tick(1/60,0,0,false)); return o; }
function reverse(frames){ reset(); const o=[];
  for(let i=0;i<frames;i++) o.push(tick(1/60,180,0,true));
  for(let i=0;i<frames;i++) o.push(tick(1/60,-180,0,true)); return o; }
function upSwitch(a,b,frames,second){ reset(); const o=[];
  for(let i=0;i<frames;i++) o.push(tick(1/60,a,second,true));
  for(let i=0;i<frames;i++) o.push(tick(1/60,-a,second,true)); return o; }
"""

ctx = quickjs.Context()
ctx.eval(HARNESS)

IDS = ["cloud", "cheese", "bori", "mong", "mochi", "pong", "lulu", "hodu", "byeol"]
SCEN = {
    'down-slow': (0, 120), 'down-fast': (0, 250), 'diag-down-left': (-110, 110),
    'diag-down-right': (110, 110), 'right': (160, 0), 'left': (-160, 0),
    'up': (0, -130), 'up-left': (-90, -90), 'up-right': (90, -90),
    'up-steep-left': (-40, -130), 'run-right': (300, 0), 'run-down': (0, 300),
}
fail = []


def run(js):
    return json.loads(ctx.eval('JSON.stringify(' + js + ')'))


for pid in IDS:
    ctx.eval("pet={id:'%s',sleeping:false};" % pid)
    run_map = spr[pid].get('run', 1)
    for name, (vx, vy) in SCEN.items():
        fr = run('walk(%d,%d,150)' % (vx, vy))
        bad = [f for f in fr if f['row'] == 3 and f['col'] > 0]
        rows = sorted({f['row'] for f in fr})
        if bad:
            fail.append('%s/%s: 걷는데 애교 컷 %d프레임' % (pid, name, len(bad)))
        if name.startswith('down') or name.startswith('run-down'):
            if 4 not in rows:
                fail.append('%s/%s: 정면 걷기(row 4) 아님 %s' % (pid, name, rows))
        if name.startswith('diag-down'):
            want_mirror = name.endswith('left')
            tail = fr[len(fr) // 2:]
            bad = [f for f in tail if not (f['row'] == 5 and f['mirror'] == want_mirror)]
            if bad or not (fr[-1]['row'] == 5 and fr[-1]['mirror'] == want_mirror):
                fail.append('%s/%s: 정면 3/4(row 5, mirror=%s) 아님 %s' % (pid, name, want_mirror, fr[-1]))
        if name in ('right', 'left'):
            if 0 not in rows:
                fail.append('%s/%s: 옆모습(row 0) 아님 %s' % (pid, name, rows))
        if name == 'up' and 1 not in rows:
            fail.append('%s/up: 뒷모습(row 1) 아님 %s' % (pid, rows))
        # v7: 대각선 위는 왼쪽 위·오른쪽 위가 서로 다른 방향(좌우 반전)이어야 한다
        if name in ('up-left', 'up-steep-left'):
            # 전환 프레임(접힘)은 빼고, 절반 이후는 전부 왼쪽 위(반전)여야 한다
            tail = fr[len(fr) // 2:]
            bad = [f for f in tail if not (f['row'] == 1 and f['mirror'])]
            if bad or not (fr[-1]['row'] == 1 and fr[-1]['mirror']):
                fail.append('%s/%s: 왼쪽 위인데 row 1 좌우반전 아님 %d프레임 (마지막 %s)'
                            % (pid, name, len(bad), fr[-1]))
        if name == 'up-right':
            tail = fr[len(fr) // 2:]
            bad = [f for f in tail if not (f['row'] == 1 and not f['mirror'])]
            if bad or not (fr[-1]['row'] == 1 and not fr[-1]['mirror']):
                fail.append('%s/%s: 오른쪽 위인데 row 1 기본(반전 없음) 아님 %d프레임 (마지막 %s)'
                            % (pid, name, len(bad), fr[-1]))
        if name.startswith('run') and 'run-right' == name:
            want_row = 0 if run_map == 0 else 2
            if want_row not in rows:
                fail.append('%s/run-right: 행 %s (기대 %d)' % (pid, rows, want_row))
    # 가만히 30초: 항상 row 3 col 0
    bad = [f for f in run('idle(30)') if not (f['row'] == 3 and f['col'] == 0)]
    if bad:
        fail.append('%s/idle: 가만히 있는데 다른 컷 %d프레임' % (pid, len(bad)))
    # 애교: col 1~3 순환 후 row 3 col 0 으로 복귀
    seq = []
    for f in run('cute(2.5)'):
        if not seq or seq[-1] != f['col']:
            seq.append(f['col'])
    if not set(seq) & {1, 2, 3}:
        fail.append('%s/cute: 애교 컷이 안 나옴 %s' % (pid, seq))
    if seq[-1] != 0:
        fail.append('%s/cute: 애교가 끝나도 기본 컷으로 안 돌아옴 %s' % (pid, seq))

# 좌우 반전: 정면 컷 경유 후 반대 방향 옆모습
fr = run('reverse(60)')
turns = [f for f in fr if f['turn']]
if not turns:
    fail.append('reverse: 방향 전환(턴)이 없음')
elif sorted({f['col'] for f in turns}) != [0] or sorted({f['row'] for f in turns}) != [3]:
    fail.append('reverse: 턴 중 컷이 정면(row 3 col 0)이 아님')
after = fr[60 + len(turns):]
if after and not all(f['row'] == 0 for f in after):
    fail.append('reverse: 턴 뒤 옆모습(row 0) 아님')
ms = round(len(turns) * 16.7)
if not (80 <= ms <= 200):
    fail.append('reverse: 턴 길이 %dms (100~120ms 목표)' % ms)

# v7 핵심: 오른쪽 위 → 왼쪽 위 전환. 정면 컷 경유 없이 3/4 뒷모습만, 반전은 한 번만
fr = run('upSwitch(95,35,60,-95)')
first, second = fr[:60], fr[60:]
if not all(f['row'] == 1 and not f['mirror'] for f in first):
    fail.append('upSwitch: 오른쪽 위 구간이 row 1 기본이 아님')
if any(f['turn'] for f in fr):
    fail.append('upSwitch: 대각선 위 전환에 정면 컷(턴)이 끼어듦')
if not (second[-1]['row'] == 1 and second[-1]['mirror']):
    fail.append('upSwitch: 왼쪽 위로 바뀐 뒤 반전이 안 됨 %s' % second[-1])
changes = sum(1 for a, b in zip(second, second[1:]) if a['mirror'] != b['mirror'])
if changes != 1:
    fail.append('upSwitch: 반전이 %d번 바뀜 (1번이어야 깜박임 없음)' % changes)
flips = len([f for f in second if f['flip']])
print('upSwitch: 왼쪽 위 전환 중 접힘 구간 %d프레임(약 %dms), 최종 %s' % (flips, round(flips * 16.7), second[-1]))

# v8: 보행 박자·크로스페이드 검사 (레퍼런스 GIF: 순항 2.0~2.4 몸높이/초 = 2.5Hz 보행)
def col_changes(fr):
    seq, idx = [], []
    for k, f in enumerate(fr):
        if not seq or seq[-1] != f['col']:
            seq.append(f['col']); idx.append(k)
    return seq, idx

for sp, lo, hi in ((286, 27, 34), (120, 16, 23)):
    fr = run('walk(%d,0,180)' % sp)
    seq, idx = col_changes(fr)
    changes = len(idx) - 1
    ok_order = all(seq[i + 1] == (seq[i] + 1) % 4 for i in range(len(seq) - 1))
    if not ok_order:
        fail.append('v8 보행 순서 깨짐 (속도 %d): %s' % (sp, seq[:12]))
    if not (lo <= changes <= hi):
        fail.append('v8 보행 박자 %d회/3초 (기대 %d~%d, 속도 %d)' % (changes, lo, hi, sp))
    fresh = [idx[i] for i in range(1, len(idx)) if fr[idx[i]]['fadeFresh']]
    if len(fresh) < changes * 0.9:
        fail.append('v8 컷 전환 크로스페이드 누락 %d/%d (속도 %d)' % (changes - len(fresh), changes, sp))
print('v8 보행: 286px/s %d회/3초, 120px/s %d회/3초 (컷 0→1→2→3 순서, 전환마다 크로스페이드)' % (
    len(col_changes(run('walk(286,0,180)'))[1]) - 1, len(col_changes(run('walk(120,0,180)'))[1]) - 1))

print('9종 캐릭터 × %d가지 이동 + 가만히 + 애교 + 방향전환 검사' % len(SCEN))
print('turn 길이: 약 %dms (%d프레임)' % (ms, len(turns)))
if fail:
    print('실패 %d건' % len(fail))
    for f in fail:
        print(' -', f)
    sys.exit(1)
print('통과: 걷는 동안 애교 컷 0, 이동 행 규칙·가만히 정면 컷·애교 순환 모두 정상')
