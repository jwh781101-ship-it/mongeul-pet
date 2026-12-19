#!/usr/bin/env python3
"""몽글펫 v19 라이브(GitHub Pages) 검증 + 폴디 걷기 · 유리 부비부비 실제 화면 캡처.

- https://jwh781101-ship-it.github.io/mongeul-pet/ 를 390×844 아이폰 화면으로 열어
  서비스워커 캐시 mongeul-v19 · sw/index/시트/glass 해시 로컬 일치 · 콘솔 에러 0건 확인
- 라이브 12종 petH(78×sizeScale) · 폴디 8방향 링 · 실제 걷기 연속 프레임(→ row0 mirror=false / ← row0 mirror=true)
  · 대기/애교/잠 컷 캡처 → 03-foldi-live-walk-v19.png
- 문지르기(MP.stroke)로 유리 부비부비를 실제 발동시켜 폴디·삐약·구름이·보리·퐁·별이 화면을 캡처
  → 04-glass-nuzzle-live.png

사용: python3 tools/live_v19_capture.py [out_dir]
"""
import base64, hashlib, json, os, sys
from datetime import datetime
from io import BytesIO

SYSROOT = '/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = SYSROOT + ':' + os.environ.get('LD_LIBRARY_PATH', '')

from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont
import numpy as np

URL = 'https://jwh781101-ship-it.github.io/mongeul-pet/'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '/workspace/downloads/mongeul-v19-20261219')
LOCAL = os.path.join(OUT, 'live_local')
os.makedirs(LOCAL, exist_ok=True)
VW, VH = 390, 844
FONT_KR = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf'
fail, logs, notes = [], [], []
EXPECT_SCALE = {'cloud': 1.0, 'cheese': 1.0, 'bori': 1.12, 'mong': 1.03, 'mochi': 0.97, 'pong': 0.90,
                'lulu': 1.0, 'hodu': 0.912, 'byeol': 1.0, 'goldi': 1.35, 'foldi': 0.98, 'ppiyak': 0.72}
GLASS_PETS = ['foldi', 'ppiyak', 'cloud', 'bori', 'pong', 'byeol']
PET_NAME = {'foldi': '폴디', 'ppiyak': '삐약', 'cloud': '구름이', 'bori': '보리', 'pong': '퐁', 'byeol': '별이'}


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
  const seen=new Set();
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
    tw, th, pad, left_w, head_h = 112, 122, 5, 235, 116
    W = left_w + n * (tw + pad) + pad
    H = head_h + 2 * (th + 44 + pad) + th + 76 + 20
    sheet = Image.new('RGB', (W, H), (32, 29, 27))
    d = ImageDraw.Draw(sheet)
    d.text((14, 8), '몽글펫 v19 라이브 — 폴디(foldi) 새 2D 시트 실제 걷기 연속 프레임 + 대기/애교/잠 (390×844)', fill=(255, 238, 214), font=font(23))
    d.text((14, 42), '위: 오른쪽 이동 → (row0, mirror=false) / 아래: 왼쪽 이동 ← (row0, mirror=true) · 모든 프레임이 가는 방향을 일관되게 봄(좌우 번갈기 없음)', fill=(170, 220, 180), font=font(15))
    d.text((14, 68), '프레임 아래 +값 = 머리가 발보다 오른쪽(오른쪽을 봄), −값 = 왼쪽을 봄 · col = 4컷 보행 순환(0→1→2→3) · 새 2D 폴디: 왕큰 남색 눈·접힌 귀·회색+흰 얼굴무늬', fill=(170, 220, 180), font=font(14))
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
    sheet.save(os.path.join(OUT, '03-foldi-live-walk-v19.png'))
    print('saved 03-foldi-live-walk-v19.png', sheet.size)


def compose_glass(shots):
    """shots: list of (pid, path). 390×844 뷰포트 캡처 3열 그리드."""
    cols = 3
    rows = (len(shots) + cols - 1) // cols
    sw_, pad, head = 330, 14, 104
    sh_ = int(sw_ * VH / VW)
    W = 24 + cols * (sw_ + pad)
    H = head + rows * (sh_ + 46 + pad) + 16
    out = Image.new('RGB', (W, H), (32, 29, 27))
    d = ImageDraw.Draw(out)
    d.text((20, 10), '몽글펫 v19 라이브 — 문지르면 유리 부비부비 실제 발동 화면 (390×844, github.io/mongeul-pet)', fill=(255, 238, 214), font=font(23))
    d.text((20, 48), '문지를 때 62% 확률 또는 1.2초 안 2회 연속 문지름이면 확실히 발동 · 쿨다운 4.8초 · 약 2.65초 뒤 사르르 내려감 · 톡 누르면 바로 닫힘', fill=(170, 220, 180), font=font(15))
    d.text((20, 72), '화면 아래에서 커다란 얼굴 클로즈업(glass_<id>.png, 12종 전부)이 통통 올라와 양 발/날개를 유리에 대고 좌우로 살랑살랑 · 하트·반짝이·유리 김', fill=(170, 220, 180), font=font(15))
    for i, (pid, path) in enumerate(shots):
        x = 24 + (i % cols) * (sw_ + pad)
        y = head + (i // cols) * (sh_ + 46 + pad)
        im = Image.open(path).convert('RGB').resize((sw_, sh_), Image.LANCZOS)
        out.paste(im, (x, y))
        d.rectangle([x, y, x + sw_ - 1, y + sh_ - 1], outline=(120, 110, 100), width=1)
        d.text((x + 4, y + sh_ + 8), '%s (%s) — 유리 부비부비' % (PET_NAME.get(pid, pid), pid), fill=(255, 214, 150), font=font(17))
    out.save(os.path.join(OUT, '04-glass-nuzzle-live.png'))
    print('saved 04-glass-nuzzle-live.png', out.size)


def local_sha(name):
    return hashlib.sha256(open(os.path.join(ROOT, name), 'rb').read()).hexdigest()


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
        pg.evaluate("()=>{ MP.adoptAll(); MP.setState({cookies:600, hearts:20, cur:'foldi'}); }")
        pg.wait_for_timeout(400)

        swinfo = pg.evaluate("""async ()=>{
          const reg = await navigator.serviceWorker.ready;
          for(let i=0;i<80;i++){ const ks=await caches.keys(); if(ks.includes('mongeul-v19')) break; await new Promise(r=>setTimeout(r,250)); }
          const ks = await caches.keys();
          const c = await caches.open('mongeul-v19');
          const reqs = await c.keys();
          const urls = reqs.map(r=>r.url);
          const res = await fetch('sw.js',{cache:'no-store'}); const swtxt = await res.text();
          const idx = await fetch('index.html',{cache:'no-store'}); const idxtxt = await idx.text();
          return {keys:ks, cached:reqs.length, swVer:(swtxt.match(/const C = '([^']+)'/)||[])[1],
                  idxPBH:(idxtxt.match(/PET_BASE_H = (\\d+)/)||[])[1], idxV19:idxtxt.includes('(v19)'),
                  hasGlass: urls.filter(u=>/glass_\\w+\\.png$/.test(u)).length, active: !!reg.active};
        }""")
        notes.append(('sw', swinfo))
        print('라이브 SW:', swinfo)
        if 'mongeul-v19' not in swinfo['keys'] or swinfo['swVer'] != 'mongeul-v19' or swinfo['idxPBH'] != '78' or not swinfo['idxV19'] or swinfo['hasGlass'] != 12:
            fail.append('라이브 버전/캐시 불일치: %s' % swinfo)

        # 라이브 파일 해시가 로컬과 같은지
        hashes = {}
        for name in ('index.html', 'sw.js', 'spr.js', 'spr_foldi.png', 'spr_ppiyak.png', 'i5_foldi.png', 'i5_ppiyak.png', 'glass_foldi.png', 'glass_ppiyak.png', 'glass_cloud.png'):
            r = pg.evaluate("""async (u)=>{ const r=await fetch(u+'?v='+Date.now(),{cache:'no-store'}); if(!r.ok) return {ok:false,status:r.status};
              const b=await r.arrayBuffer(); const h=await crypto.subtle.digest('SHA-256', b); return {ok:true, hex:[...new Uint8Array(h)].map(x=>x.toString(16).padStart(2,'0')).join('')}; }""", name if name != 'index.html' else './index.html')
            okh = r.get('ok') and r.get('hex') == local_sha(name)
            hashes[name] = {'live': (r.get('hex') or '')[:12], 'local': local_sha(name)[:12], 'same': bool(okh)}
            if not okh:
                fail.append('라이브 %s 해시 불일치: %s' % (name, r))
        print('라이브 해시 일치:', {k: v['same'] for k, v in hashes.items()})

        # 라이브 12종 petH
        live_metrics = {}
        for pid in EXPECT_SCALE:
            pg.evaluate("(id)=>{ MP.setState({cur:id}); }", pid)
            pg.wait_for_timeout(180)
            pg.reload(wait_until='load')
            pg.wait_for_timeout(850)
            pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); }")
            pg.wait_for_timeout(280)
            st = pg.evaluate("()=>MP.state()")
            live_metrics[pid] = {'sizeScale': st['sizeScale'], 'petH': round(st['petH'], 2), 'diag': st['diag']}
            if abs(st['petH'] - 78 * EXPECT_SCALE[pid]) > 0.05:
                fail.append('라이브 %s petH %.2f (기대 %.2f)' % (pid, st['petH'], 78 * EXPECT_SCALE[pid]))
            if st['diag']:
                fail.append('라이브 %s diag %s' % (pid, st['diag']))
        print('라이브 petH:', {k: v['petH'] for k, v in live_metrics.items()})

        # 폴디 8방향 + 걷기 + 대기/애교/잠
        pg.evaluate("()=>{ MP.setState({cur:'foldi'}); }")
        pg.wait_for_timeout(180)
        pg.reload(wait_until='load')
        pg.wait_for_timeout(1100)
        pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); }")
        pg.wait_for_timeout(380)
        probe = pg.evaluate(PROBE_JS)
        for nm, (erow, emir) in RING_EXPECT.items():
            d0 = probe[nm]
            if d0['row'] != erow or bool(d0['mirror']) != emir:
                fail.append('라이브 폴디/%s 방향 row%d mirror%s (기대 row%d mirror%s)' % (nm, d0['row'], d0['mirror'], erow, emir))
        print('라이브 폴디 8방향:', probe)

        cap = {}
        for key, (dx, dy, deg) in (('right', (360, 0, 0.0)), ('left', (-360, 0, 3.14159265))):
            fr = pg.evaluate(CAPTURE_WALK_JS, {'dx': dx, 'dy': dy, 'deg': deg, 'n': 14, 'step': 55})
            for i, f in enumerate(fr):
                raw = base64.b64decode(f['url'].split(',', 1)[1])
                open(os.path.join(LOCAL, 'live_walk_%s_%02d.png' % (key, i)), 'wb').write(raw)
                f['sign'] = round(dir_sign(raw), 3)
            cap[key] = fr
            print('라이브 폴디 %s: cols=%s mirror=%s signs=%s' % (key, [f['col'] for f in fr], [f['mirror'] for f in fr], [f['sign'] for f in fr]))

        cutecap = pg.evaluate(CUTE_JS)
        print('라이브 폴디 대기/애교/잠:', [(c['tag'], c['row'], c['col']) for c in cutecap])
        for c in cutecap:
            raw = base64.b64decode(c['url'].split(',', 1)[1])
            open(os.path.join(LOCAL, 'live_%s_c%d.png' % (c['tag'], c['col'])), 'wb').write(raw)
        if cutecap[0]['tag'] != 'idle' or cutecap[0]['row'] != 3 or cutecap[0]['col'] != 0:
            fail.append('라이브 폴디 대기 컷 이상: %s' % cutecap[0])
        if not any(c in (1, 2, 3) for c in [c['col'] for c in cutecap if c['tag'] == 'cute']):
            fail.append('라이브 폴디 애교 컷이 안 나옴')
        slp = [c for c in cutecap if c['tag'] == 'sleep']
        if not slp or slp[0]['row'] != 3 or slp[0]['col'] != 2:
            fail.append('라이브 폴디 잠 컷 이상: %s' % slp)

        # 유리 부비부비: 실제 문지르기(MP.stroke)로 발동시켜 캡처
        glass_report = {}
        shots = []
        for pid in GLASS_PETS:
            pg.evaluate("(id)=>{ MP.setState({cur:id}); }", pid)
            pg.wait_for_timeout(180)
            pg.reload(wait_until='load')
            pg.wait_for_timeout(950)
            pg.evaluate("""()=>{ const p=MP.P(); if(p){ p.sleeping=false; p.energy=Math.max(p.energy||0,80); p.hunger=Math.max(p.hunger||0,70); p.fun=Math.max(p.fun||0,70); }
              MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.glassReset();
              const t=document.querySelector('#toast'); if(t){ t.classList.remove('on'); t.style.display='none'; }
              const bub=document.querySelector('#bubble'); if(bub){ bub.classList.remove('on'); bub.style.display='none'; } }""")
            pg.wait_for_timeout(300)
            r = pg.evaluate("""async () => {
              MP.glassReset();
              MP.stroke();                       // 1차 문지름
              let rubs=1;
              if(!MP.glass()){ await new Promise(r=>setTimeout(r,110)); MP.stroke(); rubs=2; }   // 2차 연속 문지름 → 확실 발동
              const on=MP.glass();
              await new Promise(r=>setTimeout(r,700));
              const img=document.querySelector('#glassfx img');
              const cs=getComputedStyle(document.querySelector('#glassfx .gchar'));
              const t1=cs.transform;
              await new Promise(r=>setTimeout(r,230));
              const t2=getComputedStyle(document.querySelector('#glassfx .gchar')).transform;
              return {on, rubs, id:MP.glassInfo().id, imgOk:!!(img&&img.complete&&img.naturalWidth===1024), imgSrc:img&&img.getAttribute('src'),
                      anim:cs.animationName, moving:t1!==t2, hearts:document.querySelectorAll('#glassfx .gheart').length};
            }""")
            shot = os.path.join(LOCAL, 'live_glass_%s.png' % pid)
            pg.screenshot(path=shot)
            shots.append((pid, shot))
            glass_report[pid] = r
            print('라이브 유리 부비부비 %s:' % pid, r)
            if not r['on'] or r['id'] != pid or not r['imgOk'] or r['imgSrc'] != 'glass_%s.png' % pid or r['anim'] != 'gNuzzle' or not r['moving']:
                fail.append('라이브 유리 부비부비 %s 이상: %s' % (pid, r))
            # 자동 종료까지 대기
            pg.wait_for_timeout(2300)
            st = pg.evaluate("()=>({on:MP.glass(), html:document.querySelector('#glassfx').innerHTML.length})")
            if st['on'] or st['html'] > 0:
                fail.append('라이브 유리 부비부비 %s 자동 종료 안 됨: %s' % (pid, st))

        # 톡 눌러 닫기 (라이브 터치)
        pg.evaluate("()=>{ MP.glassReset(); MP.glassShow(); }")
        pg.wait_for_timeout(600)
        pg.touchscreen.tap(195, 600)
        pg.wait_for_timeout(520)
        tapst = pg.evaluate("()=>({on:MP.glass(), html:document.querySelector('#glassfx').innerHTML.length})")
        print('라이브 톡 닫기:', tapst)
        if tapst['on'] or tapst['html'] > 0:
            fail.append('라이브 톡 눌러 닫기 실패: %s' % tapst)
        ctx.close()
        b.close()

    if logs:
        fail.append('라이브 콘솔 에러 %d건: %s' % (len(logs), logs[:4]))
    compose_walk(cap, cutecap)
    compose_glass(shots)

    report = {
        'generated': datetime.now().isoformat(timespec='seconds'), 'url': URL, 'sw': swinfo, 'hashes': hashes,
        'consoleErrors': logs, 'liveMetrics': live_metrics, 'foldiProbe': probe,
        'foldiWalk': {k: [{kk: vv for kk, vv in f.items() if kk != 'url'} for f in v] for k, v in cap.items()},
        'foldiCuts': [{kk: vv for kk, vv in c.items() if kk != 'url'} for c in cutecap],
        'glassNuzzle': glass_report, 'tapClose': tapst, 'fail': fail,
    }
    json.dump(report, open(os.path.join(OUT, 'live_report.json'), 'w'), ensure_ascii=False, indent=1)
    print('\n===== 라이브 결과 =====')
    if fail:
        print('실패 %d건' % len(fail))
        for f in fail:
            print(' -', f)
        sys.exit(1)
    print('LIVE PASS: 캐시 mongeul-v19(glass 12장) · 라이브 해시 일치 · 12종 petH · 폴디 8방향/보행 일관 · 유리 부비부비 6종 실제 발동/닫기 · 콘솔 에러 0건')


if __name__ == '__main__':
    main()
