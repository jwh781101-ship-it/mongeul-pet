#!/usr/bin/env python3
"""몽글펫 v17 라이브(GitHub Pages) 검증 + 폴디 실제 보행 프레임 스트립 캡처.

- https://jwh781101-ship-it.github.io/mongeul-pet/ 를 390×844 아이폰 화면으로 열어
  서비스워커 캐시가 mongeul-v17 인지 · 콘솔/페이지 에러 0건인지 확인
- 라이브에서 폴디를 오른쪽(→, row0 mirror=false)/왼쪽(←, row0 mirror=true)으로 걷게 하며
  실제 캔버스에 그려진 연속 프레임을 캡처 → 02-foldi-walk-frames.png
  각 프레임의 머리−발 무게중심 실측으로 진행 방향과 보는 방향이 일치하는지 수치 검증

사용: python3 tools/live_v17_capture.py [out_dir]
"""
import base64, json, os, sys, time
from datetime import datetime

SYSROOT = '/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = SYSROOT + ':' + os.environ.get('LD_LIBRARY_PATH', '')

from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from io import BytesIO

URL = 'https://jwh781101-ship-it.github.io/mongeul-pet/'
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '/workspace/downloads/mongeul-v17-20261219')
LOCAL = os.path.join(OUT, 'live_local')
os.makedirs(LOCAL, exist_ok=True)
VW, VH = 390, 844
FONT_KR = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf'
fail, logs, notes = [], [], []
EXPECT_SCALE = {'cloud': 1.0, 'cheese': 1.0, 'bori': 1.12, 'mong': 1.03, 'mochi': 0.97, 'pong': 0.90,
                'lulu': 1.0, 'hodu': 0.912, 'byeol': 1.0, 'goldi': 1.35, 'foldi': 0.98, 'ppiyak': 0.72}


def font(sz):
    return ImageFont.truetype(FONT_KR, sz) if os.path.exists(FONT_KR) else ImageFont.load_default()


def dir_sign(png):
    im = Image.open(BytesIO(png)).convert('RGBA')
    a = np.asarray(im.split()[3]) > 40
    h = a.shape[0]
    ty, tx = np.where(a[:int(h * 0.38), :])
    by, bx = np.where(a[int(h * 0.72):, :])
    return float((tx.mean() - bx.mean()) / im.width)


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
              ring:st.ring, px:Math.round(st.px), py:Math.round(st.py), vis:st.vis});
  }
  MP.stopAll();
  return out;
}"""


def compose_walk(cap):
    frames_r = cap['right'][2:14]
    frames_l = cap['left'][2:14]
    n = max(len(frames_r), len(frames_l))
    tw, th, pad, left_w, head_h = 124, 112, 5, 208, 104
    W = left_w + n * (tw + pad) + pad
    H = head_h + 2 * (th + 52 + pad) + 14
    sheet = Image.new('RGB', (W, H), (32, 29, 27))
    d = ImageDraw.Draw(sheet)
    d.text((14, 8), '몽글펫 v17 라이브 — 폴디 실제 걷기 연속 프레임 (390×844, github.io/mongeul-pet)', fill=(255, 238, 214), font=font(24))
    d.text((14, 42), '위: 오른쪽 이동 → (row0, mirror=false) / 아래: 왼쪽 이동 ← (row0, mirror=true) · 모든 프레임이 가는 방향을 일관되게 봄',
           fill=(170, 220, 180), font=font(15))
    d.text((14, 68), '프레임 아래 +값 = 머리가 발보다 오른쪽(오른쪽을 봄), −값 = 왼쪽을 봄 · col = 4컷 보행 순환(0→1→2→3)',
           fill=(170, 220, 180), font=font(15))
    y = head_h
    for key, label, frames in (('right', '오른쪽 이동 →  |ring 0° · row0 · mirror=false', frames_r),
                               ('left', '왼쪽 이동 ←  |ring 180° · row0 · mirror=true', frames_l)):
        d.text((10, y + 26), label.split('  |')[0], fill=(255, 214, 150), font=font(19))
        d.text((10, y + 54), label.split('  |')[1], fill=(235, 235, 235), font=font(13))
        for i, f in enumerate(frames):
            raw = base64.b64decode(f['url'].split(',', 1)[1])
            im = Image.open(BytesIO(raw)).convert('RGBA')
            sc = min((tw - 6) / im.width, (th - 6) / im.height)
            im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.LANCZOS)
            tile = Image.new('RGBA', (tw, th), (222, 196, 160, 255))
            tile.alpha_composite(im, ((tw - im.width) // 2, th - im.height - 3))
            x = left_w + i * (tw + pad)
            sheet.paste(tile.convert('RGB'), (x, y))
            d.rectangle([x, y, x + tw - 1, y + th - 1], outline=(150, 190, 160), width=1)
            good = (f['row'] == 0 and bool(f['mirror']) == (key == 'left') and
                    ((key == 'right' and f['sign'] > 0.03) or (key == 'left' and f['sign'] < -0.03)))
            d.text((x + 4, y + th + 4), 'col%d %s' % (f['col'], '→' if key == 'right' else '←'), fill=(235, 235, 235), font=font(14))
            d.text((x + 4, y + th + 22), '%+.2f' % f['sign'], fill=(150, 220, 170) if good else (255, 120, 120), font=font(14))
            if not good:
                fail.append('라이브 %s 프레임 %d 이상: row%d col%d mirror%s sign %+.3f' % (key, i + 2, f['row'], f['col'], f['mirror'], f['sign']))
        y += th + 52 + pad
    sheet.save(os.path.join(OUT, '02-foldi-walk-frames.png'))
    print('saved 02-foldi-walk-frames.png', sheet.size)


PROBE_JS = """async () => {
  MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010);
  await new Promise(r=>setTimeout(r,300));
  const dirs=[['→',0,0,200,0],['↘',45,1,140,140],['↓',90,2,0,160],['↙',135,3,-140,140],['←',180,4,-200,0],['↖',225,5,-140,-140],['↑',270,6,0,-170],['↗',315,7,140,-140]];
  const out={};
  for(const [nm,deg,slot,dx,dy] of dirs){
    MP.stopAll(); MP.teleport(560,1010); MP.setAngle(deg*Math.PI/180);
    MP.goTo(560+dx,1010+dy,150);
    await new Promise(r=>setTimeout(r,520));
    const an=MP.animState();
    out[nm]={row:an.row,col:an.col,mirror:!!an.mirror,ring:MP.state().ring};
  }
  MP.stopAll(); MP.teleport(560,1010);
  return out;
}"""
RING_EXPECT = {'→': (0, False), '↘': (5, False), '↓': (4, False), '↙': (5, True),
               '←': (0, True), '↖': (1, True), '↑': (1, False), '↗': (1, False)}


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': VW, 'height': VH}, device_scale_factor=2, is_mobile=True, has_touch=True,
                            user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
        ctx.add_init_script("try{localStorage.setItem('mongeul_hint','1');}catch(e){}")
        pg = ctx.new_page()
        pg.on('console', lambda m: logs.append('[%s] %s' % (m.type, m.text)) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: logs.append('[pageerror] %s' % e))
        pg.goto(URL, wait_until='load')
        pg.wait_for_timeout(1800)
        if pg.evaluate("!window.MP || !MP.P()"):
            pg.evaluate("()=>{const b=document.querySelector('#sheet .card .pill[data-id]'); if(b) b.click();}")
            pg.wait_for_timeout(1200)
        pg.evaluate("()=>{ MP.adoptAll(); MP.setState({cookies:600, hearts:20}); }")
        pg.wait_for_timeout(400)

        # 서비스워커 캐시 버전
        swinfo = pg.evaluate("""async ()=>{
          const reg = await navigator.serviceWorker.ready;
          for(let i=0;i<40;i++){ const ks=await caches.keys(); if(ks.includes('mongeul-v17')) break; await new Promise(r=>setTimeout(r,250)); }
          const ks = await caches.keys();
          const c = await caches.open('mongeul-v17');
          const reqs = await c.keys();
          const res = await fetch('sw.js',{cache:'no-store'}); const swtxt = await res.text();
          const idx = await fetch('index.html',{cache:'no-store'}); const idxtxt = await idx.text();
          return {keys:ks, cached:reqs.length, swVer:(swtxt.match(/const C = '([^']+)'/)||[])[1],
                  idxPBH:(idxtxt.match(/PET_BASE_H = (\\d+)/)||[])[1], idxV17:idxtxt.includes('(v17)'),
                  active: !!reg.active};
        }""")
        notes.append(('sw', swinfo))
        print('라이브 SW:', swinfo)
        if swinfo['keys'] != ['mongeul-v17'] or swinfo['swVer'] != 'mongeul-v17' or swinfo['idxPBH'] != '78' or not swinfo['idxV17']:
            fail.append('라이브 버전/캐시 불일치: %s' % swinfo)

        # 라이브 12종 petH 확인
        pets = pg.evaluate("()=>Object.fromEntries(Object.entries(PETS).map(([k,v])=>[k,{name:v.name,sizeScale:v.sizeScale}]))")
        live_metrics = {}
        for pid in EXPECT_SCALE:
            pg.evaluate("(id)=>{ MP.setState({cur:id}); }", pid)
            pg.wait_for_timeout(200)
            pg.reload(wait_until='load')
            pg.wait_for_timeout(900)
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); }")
            pg.wait_for_timeout(300)
            st = pg.evaluate("()=>MP.state()")
            live_metrics[pid] = {'sizeScale': st['sizeScale'], 'petH': round(st['petH'], 2), 'diag': st['diag']}
            if abs(st['petH'] - 78 * EXPECT_SCALE[pid]) > 0.05:
                fail.append('라이브 %s petH %.2f (기대 %.2f)' % (pid, st['petH'], 78 * EXPECT_SCALE[pid]))
            if st['diag']:
                fail.append('라이브 %s diag %s' % (pid, st['diag']))
        print('라이브 petH:', {k: v['petH'] for k, v in live_metrics.items()})

        # 폴디 8방향 + 걷기 캡처
        pg.evaluate("()=>{ MP.setState({cur:'foldi'}); }")
        pg.wait_for_timeout(200)
        pg.reload(wait_until='load')
        pg.wait_for_timeout(1000)
        pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); }")
        pg.wait_for_timeout(350)
        probe = pg.evaluate(PROBE_JS)
        for nm, (erow, emir) in RING_EXPECT.items():
            d0 = probe[nm]
            if d0['row'] != erow or bool(d0['mirror']) != emir:
                fail.append('라이브 폴디/%s 방향 row%d mirror%s (기대 row%d mirror%s)' % (nm, d0['row'], d0['mirror'], erow, emir))
        print('라이브 폴디 8방향:', probe)

        cap = {}
        for key, (dx, dy, deg) in (('right', (360, 0, 0.0)), ('left', (-360, 0, 3.14159265))):
            fr = pg.evaluate(CAPTURE_WALK_JS, {'dx': dx, 'dy': dy, 'deg': deg, 'n': 16, 'step': 55})
            for i, f in enumerate(fr):
                raw = base64.b64decode(f['url'].split(',', 1)[1])
                open(os.path.join(LOCAL, 'live_walk_%s_%02d.png' % (key, i)), 'wb').write(raw)
                f['sign'] = round(dir_sign(raw), 3)
            cap[key] = fr
            print('라이브 폴디 %s: cols=%s signs=%s px=%s' % (key, [f['col'] for f in fr], [f['sign'] for f in fr], [f['px'] for f in fr]))

        pg.screenshot(path=os.path.join(OUT, '06-live-room-foldi.png'))
        ctx.close()
        b.close()

    if logs:
        fail.append('라이브 콘솔 에러 %d건: %s' % (len(logs), logs[:4]))
    compose_walk(cap)

    report = {
        'generated': datetime.now().isoformat(timespec='seconds'), 'url': URL,
        'sw': swinfo, 'consoleErrors': logs, 'liveMetrics': live_metrics, 'foldiProbe': probe,
        'foldiWalk': {k: [{kk: vv for kk, vv in f.items() if kk != 'url'} for f in v] for k, v in cap.items()},
        'fail': fail,
    }
    json.dump(report, open(os.path.join(OUT, 'live_report.json'), 'w'), ensure_ascii=False, indent=1)
    print('\n===== 라이브 결과 =====')
    if fail:
        print('실패 %d건' % len(fail))
        for f in fail:
            print(' -', f)
        sys.exit(1)
    print('LIVE PASS: 캐시 mongeul-v17 · 라이브 PET_BASE_H 78 · 폴디 8방향/보행 일관 · 콘솔 에러 0건')


if __name__ == '__main__':
    main()
