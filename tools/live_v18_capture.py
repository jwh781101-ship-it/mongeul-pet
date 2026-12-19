#!/usr/bin/env python3
"""몽글펫 v18 라이브(GitHub Pages) 검증 + 삐약 새 2D 만화풍 시트 캡처.

- https://jwh781101-ship-it.github.io/mongeul-pet/ 를 390×844 아이폰 화면으로 열어
  서비스워커 캐시가 mongeul-v18 인지 · 콘솔/페이지 에러 0건인지 확인
- 라이브에서 삐약(ppiyak) 8방향 링 매핑 · 실제 걷기 프레임(→ row0 mirror=false / ← row0 mirror=true)
  · 대기/애교/잠 컷을 캔버스에서 그대로 캡처
- 친구들 탭을 열어 새 삐약 썸네일(i5_ppiyak.png, 195×217) 표시 확인 + 스크린샷

출력 (downloads/mongeul-v18-20261219/):
  03-ppiyak-live-walk.png    라이브 걷기 연속 프레임 + 대기/애교/잠
  04-friends-thumb-v18.png   친구들 탭 삐약 썸네일
  05-live-room-ppiyak.png    라이브 390×844 방 안의 삐약
  live_report.json · live_local/*.png

사용: python3 tools/live_v18_capture.py [out_dir]
"""
import base64, json, os, sys
from datetime import datetime
from io import BytesIO

SYSROOT = '/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = SYSROOT + ':' + os.environ.get('LD_LIBRARY_PATH', '')

from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont
import numpy as np

URL = 'https://jwh781101-ship-it.github.io/mongeul-pet/'
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '/workspace/downloads/mongeul-v18-20261219')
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

CUTE_JS = """async () => {
  MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010);
  await new Promise(r=>setTimeout(r,300));
  const out=[];
  for(let i=0;i<24;i++){ const a=MP.animState(); if(a.row===3&&a.col===0) break; await new Promise(r=>setTimeout(r,30)); }
  const idle=MP.animState();
  out.push({tag:'idle', col:idle.col, row:idle.row, url:document.querySelector('#petcv').toDataURL('image/png')});
  MP.showCute(1600);
  const t0=performance.now(); const seen=new Set();
  for(let i=0;i<30;i++){
    await new Promise(r=>setTimeout(r,55));
    const a=MP.animState();
    if(a.row===3 && !seen.has(a.col) && a.col>0){
      seen.add(a.col);
      out.push({tag:'cute', col:a.col, row:a.row, url:document.querySelector('#petcv').toDataURL('image/png')});
    }
    if(seen.size>=3) break;
  }
  MP.stopCute(); await new Promise(r=>setTimeout(r,250));
  MP.toggleSleep(); await new Promise(r=>setTimeout(r,420));
  const sl=MP.animState();
  out.push({tag:'sleep', col:sl.col, row:sl.row, url:document.querySelector('#petcv').toDataURL('image/png')});
  MP.toggleSleep(); await new Promise(r=>setTimeout(r,250));
  return out;
}"""


def tile_from_raw(raw, bg=(222, 196, 160), size=(112, 122)):
    im = Image.open(BytesIO(raw)).convert('RGBA')
    sc = min((size[0] - 4) / im.width, (size[1] - 4) / im.height)
    im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.LANCZOS)
    tile = Image.new('RGBA', size, bg + (255,))
    tile.alpha_composite(im, ((size[0] - im.width) // 2, size[1] - im.height - 2))
    return tile.convert('RGB')


def compose_walk(cap, cutecap):
    fr_r = cap['right'][2:14]
    fr_l = cap['left'][2:14]
    n = max(len(fr_r), len(fr_l))
    tw, th, pad, left_w, head_h = 112, 122, 5, 235, 112
    W = left_w + n * (tw + pad) + pad
    H = head_h + 2 * (th + 44 + pad) + th + 76 + 20
    sheet = Image.new('RGB', (W, H), (32, 29, 27))
    d = ImageDraw.Draw(sheet)
    d.text((14, 8), '몽글펫 v18 라이브 — 삐약(ppiyak) 실제 걷기 연속 프레임 + 대기/애교/잠 (390×844, github.io/mongeul-pet)',
           fill=(255, 238, 214), font=font(23))
    d.text((14, 42), '위: 오른쪽 이동 → (row0, mirror=false) / 아래: 왼쪽 이동 ← (row0, mirror=true) · 모든 프레임이 가는 방향을 일관되게 봄',
           fill=(170, 220, 180), font=font(15))
    d.text((14, 68), '프레임 아래 +값 = 머리가 발보다 오른쪽(오른쪽을 봄), −값 = 왼쪽을 봄 · col = 4컷 보행 순환(0→1→2→3)',
           fill=(170, 220, 180), font=font(15))
    y = head_h
    for key, label, frames in (('right', '오른쪽 이동 →  |ring 0° · row0 · mirror=false', fr_r),
                               ('left', '왼쪽 이동 ←  |ring 180° · row0 · mirror=true', fr_l)):
        d.text((10, y + 26), label.split('  |')[0], fill=(255, 214, 150), font=font(19))
        d.text((10, y + 54), label.split('  |')[1], fill=(235, 235, 235), font=font(13))
        for i, f in enumerate(frames):
            x = left_w + i * (tw + pad)
            sheet.paste(tile_from_raw(base64.b64decode(f['url'].split(',', 1)[1]), size=(tw, th)), (x, y))
            d.rectangle([x, y, x + tw - 1, y + th - 1], outline=(150, 190, 160), width=1)
            good = (f['row'] == 0 and bool(f['mirror']) == (key == 'left') and
                    ((key == 'right' and f['sign'] > 0.01) or (key == 'left' and f['sign'] < -0.01)))
            d.text((x + 4, y + th + 2), 'c%d %s' % (f['col'], '→' if key == 'right' else '←'), fill=(235, 235, 235), font=font(13))
            d.text((x + 4, y + th + 19), '%+.2f' % f['sign'], fill=(150, 220, 170) if good else (255, 120, 120), font=font(13))
            if not good:
                fail.append('라이브 %s 프레임 %d 이상: row%d col%d mirror%s sign %+.3f' % (key, i + 2, f['row'], f['col'], f['mirror'], f['sign']))
        y += th + 44 + pad
    d.text((10, y + 8), '대기 · 애교 · 잠  |row3', fill=(255, 214, 150), font=font(19))
    d.text((10, y + 36), '만져줄 때만 row3 col1~3', fill=(235, 235, 235), font=font(13))
    tags = {'idle': '대기 c0', 'cute': '애교 c%d', 'sleep': '잠 c%d'}
    for i, f in enumerate(cutecap):
        x = left_w + i * (tw + pad)
        sheet.paste(tile_from_raw(base64.b64decode(f['url'].split(',', 1)[1]), size=(tw, th), bg=(214, 226, 214)), (x, y))
        d.rectangle([x, y, x + tw - 1, y + th - 1], outline=(150, 190, 160), width=1)
        lab = (tags['cute'] % f['col']) if f['tag'] == 'cute' else (tags['sleep'] % f['col'] if f['tag'] == 'sleep' else tags[f['tag']])
        d.text((x + 4, y + th + 2), lab, fill=(235, 235, 235), font=font(13))
        d.text((x + 4, y + th + 19), 'row%d' % f['row'], fill=(200, 230, 210), font=font(13))
    sheet.save(os.path.join(OUT, '03-ppiyak-live-walk.png'))
    print('saved 03-ppiyak-live-walk.png', sheet.size)


def compose_friends(viewport_png, sheet_full_png, thumb_path):
    vp = Image.open(viewport_png).convert('RGB')
    th = Image.open(thumb_path).convert('RGBA')
    tw = 300
    t2 = th.resize((tw, int(th.height * tw / th.width)), Image.LANCZOS)
    W = 20 + vp.width + 20 + tw + 20
    H = 96 + max(vp.height, t2.height + 120) + 20
    out = Image.new('RGB', (W, H), (32, 29, 27))
    d = ImageDraw.Draw(out)
    d.text((16, 10), '몽글펫 v18 라이브 — 친구들 탭에 반영된 새 삐약(i5_ppiyak.png, 195×217) 썸네일', fill=(255, 238, 214), font=font(25))
    d.text((16, 44), '390×844 라이브 · 친구들 탭 맨 끝 카드(삐약)에 새 2D 만화풍 통통 병아리 썸네일이 그대로 보임', fill=(170, 220, 180), font=font(15))
    d.text((16, 66), '오른쪽: i5_ppiyak.png 확대', fill=(170, 220, 180), font=font(15))
    out.paste(vp, (20, 96))
    bgc = (222, 196, 160)
    panel = Image.new('RGBA', (tw + 24, t2.height + 24), bgc + (255,))
    panel.alpha_composite(t2, (12, 12))
    out.paste(panel.convert('RGB'), (20 + vp.width + 20, 96))
    out.save(os.path.join(OUT, '04-friends-thumb-v18.png'))
    print('saved 04-friends-thumb-v18.png', out.size)


def main():
    thumb_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'i5_ppiyak.png')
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

        swinfo = pg.evaluate("""async ()=>{
          const reg = await navigator.serviceWorker.ready;
          for(let i=0;i<60;i++){ const ks=await caches.keys(); if(ks.includes('mongeul-v18')) break; await new Promise(r=>setTimeout(r,250)); }
          const ks = await caches.keys();
          const c = await caches.open('mongeul-v18');
          const reqs = await c.keys();
          const res = await fetch('sw.js',{cache:'no-store'}); const swtxt = await res.text();
          const idx = await fetch('index.html',{cache:'no-store'}); const idxtxt = await idx.text();
          return {keys:ks, cached:reqs.length, swVer:(swtxt.match(/const C = '([^']+)'/)||[])[1],
                  idxPBH:(idxtxt.match(/PET_BASE_H = (\\d+)/)||[])[1], idxV18:idxtxt.includes('(v18)'),
                  active: !!reg.active};
        }""")
        notes.append(('sw', swinfo))
        print('라이브 SW:', swinfo)
        if 'mongeul-v18' not in swinfo['keys'] or swinfo['swVer'] != 'mongeul-v18' or swinfo['idxPBH'] != '78' or not swinfo['idxV18']:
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

        # 삐약 8방향 + 걷기 + 대기/애교/잠 캡처
        pg.evaluate("()=>{ MP.setState({cur:'ppiyak'}); }")
        pg.wait_for_timeout(200)
        pg.reload(wait_until='load')
        pg.wait_for_timeout(1200)
        pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); }")
        pg.wait_for_timeout(400)
        probe = pg.evaluate(PROBE_JS)
        for nm, (erow, emir) in RING_EXPECT.items():
            d0 = probe[nm]
            if d0['row'] != erow or bool(d0['mirror']) != emir:
                fail.append('라이브 삐약/%s 방향 row%d mirror%s (기대 row%d mirror%s)' % (nm, d0['row'], d0['mirror'], erow, emir))
        print('라이브 삐약 8방향:', probe)

        cap = {}
        for key, (dx, dy, deg) in (('right', (360, 0, 0.0)), ('left', (-360, 0, 3.14159265))):
            fr = pg.evaluate(CAPTURE_WALK_JS, {'dx': dx, 'dy': dy, 'deg': deg, 'n': 14, 'step': 55})
            for i, f in enumerate(fr):
                raw = base64.b64decode(f['url'].split(',', 1)[1])
                open(os.path.join(LOCAL, 'live_walk_%s_%02d.png' % (key, i)), 'wb').write(raw)
                f['sign'] = round(dir_sign(raw), 3)
            cap[key] = fr
            print('라이브 삐약 %s: cols=%s mirror=%s signs=%s' % (key, [f['col'] for f in fr], [f['mirror'] for f in fr], [f['sign'] for f in fr]))

        cutecap = pg.evaluate(CUTE_JS)
        print('라이브 삐약 대기/애교/잠:', [(c['tag'], c['row'], c['col']) for c in cutecap])
        for c in cutecap:
            raw = base64.b64decode(c['url'].split(',', 1)[1])
            open(os.path.join(LOCAL, 'live_%s_c%d.png' % (c['tag'], c['col'])), 'wb').write(raw)
        if cutecap[0]['tag'] != 'idle' or cutecap[0]['row'] != 3 or cutecap[0]['col'] != 0:
            fail.append('라이브 삐약 대기 컷 이상: %s' % cutecap[0])
        cute_cols = [c['col'] for c in cutecap if c['tag'] == 'cute']
        if not any(c in (1, 2, 3) for c in cute_cols):
            fail.append('라이브 삐약 애교 컷이 안 나옴')
        slp = [c for c in cutecap if c['tag'] == 'sleep']
        if not slp or slp[0]['row'] != 3 or slp[0]['col'] != 2:
            fail.append('라이브 삐약 잠 컷 이상: %s' % slp)

        # 방 스크린샷 (잠 풀고 에너지 채워서 대기 정면 컷으로)
        pg.evaluate("()=>{ const p=MP.P(); if(p){ p.sleeping=false; p.energy=Math.max(p.energy||0,80); p.hunger=Math.max(p.hunger||0,70); p.fun=Math.max(p.fun||0,70); } MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); }")
        pg.wait_for_timeout(600)
        pg.evaluate("""()=>{ const t=document.querySelector('#toast'); if(t){ t.classList.remove('on'); t.style.display='none'; }
          const bub=document.querySelector('#bubble'); if(bub){ bub.classList.remove('on'); bub.style.display='none'; } }""")
        pg.wait_for_timeout(2600)
        pg.screenshot(path=os.path.join(OUT, '05-live-room-ppiyak.png'))
        print('saved 05-live-room-ppiyak.png')

        # 친구들 탭: 삐약 카드가 보이게 스크롤 → 뷰포트 스크린샷 + 확대 합성
        pg.evaluate("()=>{ MP.adoptAll(); MP.setState({cookies:600}); MP.openAdopt(); }")
        pg.wait_for_timeout(1500)
        thumbs = pg.evaluate("""()=>[...document.querySelectorAll('#sheet img[data-pid]')].map(i=>({id:i.dataset.pid, ok:i.complete&&i.naturalWidth>0, nw:i.naturalWidth, nh:i.naturalHeight}))""")
        badth = [t['id'] for t in thumbs if not t['ok']]
        if len(thumbs) != 12 or badth:
            fail.append('라이브 친구들 썸네일 문제: %d장, 빈 것 %s' % (len(thumbs), badth))
        print('라이브 친구들 썸네일:', len(thumbs), '장 · 삐약', [t for t in thumbs if t['id'] == 'ppiyak'])
        pg.evaluate("""()=>{ const s=document.querySelector('#sheet'); s.scrollTop=s.scrollHeight; }""")
        pg.wait_for_timeout(600)
        pg.screenshot(path=os.path.join(LOCAL, 'friends_bottom_viewport.png'))
        pg.evaluate("""()=>{ const s=document.querySelector('#sheet'); s.style.maxHeight='none'; s.style.top='0'; s.style.bottom='auto';
            s.style.transform='none'; s.style.visibility='visible'; s.style.overflow='visible'; s.style.position='fixed'; s.style.height='auto'; }""")
        pg.wait_for_timeout(500)
        pg.locator('#sheet').screenshot(path=os.path.join(LOCAL, 'friends_full_sheet.png'))
        ctx.close()
        b.close()

    if logs:
        fail.append('라이브 콘솔 에러 %d건: %s' % (len(logs), logs[:4]))
    compose_walk(cap, cutecap)
    compose_friends(os.path.join(LOCAL, 'friends_bottom_viewport.png'), os.path.join(LOCAL, 'friends_full_sheet.png'), thumb_path)

    report = {
        'generated': datetime.now().isoformat(timespec='seconds'), 'url': URL,
        'sw': swinfo, 'consoleErrors': logs, 'liveMetrics': live_metrics, 'ppiyakProbe': probe,
        'ppiyakWalk': {k: [{kk: vv for kk, vv in f.items() if kk != 'url'} for f in v] for k, v in cap.items()},
        'ppiyakCuts': [{kk: vv for kk, vv in c.items() if kk != 'url'} for c in cutecap],
        'thumbs': thumbs, 'fail': fail,
    }
    json.dump(report, open(os.path.join(OUT, 'live_report.json'), 'w'), ensure_ascii=False, indent=1)
    print('\n===== 라이브 결과 =====')
    if fail:
        print('실패 %d건' % len(fail))
        for f in fail:
            print(' -', f)
        sys.exit(1)
    print('LIVE PASS: 캐시 mongeul-v18 · 라이브 PET_BASE_H 78 · 삐약 8방향/보행 일관 · 대기/애교/잠 · 썸네일 12장 · 콘솔 에러 0건')


if __name__ == '__main__':
    main()
