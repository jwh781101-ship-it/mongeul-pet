#!/usr/bin/env python3
"""몽글펫 v15 QA — 390×844 아이폰 화면에서 12종 실제 크기 실측, 신규 3종 8방향 애니메이션 확인,
방 꾸미기·친구들 탭 스크린샷과 비교 시트를 만든다.

사용: python3 tools/qa_v15.py [out_dir]
출력: downloads/mongeul-v15-20261219/
  01-room-overview.png · 02-size-compare.png · 03-friends-tab.png · 04-new-sprites-check.png
  metrics.json · qa_local/*.png
"""
import functools, http.server, json, os, re, socketserver, sys, threading
from datetime import datetime

SYSROOT = '/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = SYSROOT + ':' + os.environ.get('LD_LIBRARY_PATH', '')

from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '/workspace/downloads/mongeul-v15-20261219')
LOCAL = os.path.join(OUT, 'qa_local')
os.makedirs(LOCAL, exist_ok=True)
VW, VH = 390, 844
IDS = ['cloud', 'cheese', 'bori', 'mong', 'mochi', 'pong', 'lulu', 'hodu', 'byeol', 'goldi', 'foldi', 'ppiyak']
NEW = ['goldi', 'foldi', 'ppiyak']
FONT_KR = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf'
FONT_EN = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
fail = []


def font(sz, kr=True):
    for p in ([FONT_KR, FONT_EN] if kr else [FONT_EN]):
        if os.path.exists(p):
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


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


def sw_check():
    sw = open(os.path.join(ROOT, 'sw.js'), encoding='utf-8').read()
    if "mongeul-v15" not in sw:
        fail.append('sw.js 캐시 버전이 mongeul-v15가 아님')
    for a in ['i5_goldi.png', 'i5_foldi.png', 'i5_ppiyak.png', 'room_v15/holly.svg', 'room_v15/herring.svg',
              'room_v15/v15_tree.png', 'room_v15/v15_santa.png', 'room_v15/v15_snowman.png', 'room_v15/v15_rack.png',
              'room_v15/v15_chair.png', 'room_v15/v15_gifts.png']:
        if a not in sw:
            fail.append('sw.js CORE에 %s 없음' % a)
    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    if '(v15)' not in idx:
        fail.append('설정 화면 (v15) 표기 없음')
    for pid in NEW:
        for fn in ('spr_%s.png' % pid, 'i5_%s.png' % pid):
            if not os.path.exists(os.path.join(ROOT, fn)):
                fail.append('%s 파일 없음' % fn)
    spr = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))
    for pid in NEW:
        if pid not in spr:
            fail.append('spr.json에 %s 없음' % pid)
        else:
            im = Image.open(os.path.join(ROOT, spr[pid]['sheet']))
            if im.size != (spr[pid]['cw'] * 4, spr[pid]['ch'] * 6):
                fail.append('%s 시트 크기 %s (4×6 격자 아님: %d×%d)' % (pid, im.size, spr[pid]['cw'] * 4, spr[pid]['ch'] * 6))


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
    worldW:+(r.width/0.64875).toFixed(1), worldH:+(r.height/0.6492).toFixed(1),
    cell:MP.cellSize(), depth:+depth.toFixed(3),
    shadow:{w:+(parseFloat(sh.style.width)||0).toFixed(1), h:+(parseFloat(sh.style.height)||0).toFixed(1)},
    hit:{w:+(hit.r-hit.l).toFixed(1), h:+(hit.b-hit.t).toFixed(1)},
    bubbleGap:+(r.top-br.bottom).toFixed(1),
    bodyH:+(MP.state().petH).toFixed(1),
    diag:st.diag};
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
             cute:frames.some(f=>f.row===3&&f.col>0)};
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

RING_EXPECT = {'→': (0, False), '↘': (5, False), '↓': (4, False), '↙': (5, True),
               '←': (0, True), '↖': (1, True), '↑': (1, False), '↗': (1, False)}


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
    pg.wait_for_timeout(350)
    pg.reload(wait_until='load')
    pg.wait_for_timeout(1200)
    pg.evaluate("()=>{ MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); }")
    pg.wait_for_timeout(450)
    pg.evaluate("()=>{ document.querySelector('#bubble').classList.remove('on'); const t=document.querySelector('#toast'); if(t) t.classList.remove('on'); }")


def hide_overlays(pg):
    pg.evaluate("""()=>{ const t=document.querySelector('#toast'); if(t) t.classList.remove('on');
      document.querySelector('#bubble').classList.remove('on'); }""")


def compose_size_compare(metrics, pets_info):
    """같은 위치(560,1010)에서 같은 배율로 찍은 스크린샷을 같은 영역으로 잘라 나란히 비교."""
    order = ['cloud', 'goldi', 'foldi', 'ppiyak']
    # 390x844 @2x 스크린샷에서 펫 중심(x=195 CSS, 바닥 y=655.9 CSS) 기준 동일 영역
    cx, floor_y = 195.0, 1010 * 0.64924   # ≈655.7
    x0, x1 = int(cx - 130), int(cx + 130)
    y0, y1 = int(floor_y - 178), int(floor_y + 16)
    cw, ch = (x1 - x0) * 2, (y1 - y0) * 2
    pad, head, foot = 18, 76, 96
    W = pad + len(order) * (cw + pad)
    H = head + ch + foot
    sheet = Image.new('RGB', (W, H), (30, 26, 24))
    d = ImageDraw.Draw(sheet)
    d.text((pad, 14), '몽글펫 v15 — 동물 실제 크기 비교 (390×844, 같은 자리 560,1010 · 같은 배율)', fill=(255, 238, 214), font=font(30))
    d.text((pad, 50), '기준 PET_BASE_H 65 (v14 54의 +20%) × sizeScale · 터치 판정은 최소 88×88 CSS px 보장', fill=(170, 220, 180), font=font(18))
    for i, pid in enumerate(order):
        im = Image.open(os.path.join(LOCAL, 'shot_%s.png' % pid)).convert('RGB')
        crop = im.crop((x0 * 2, y0 * 2, x1 * 2, y1 * 2))
        px = pad + i * (cw + pad)
        sheet.paste(crop, (px, head))
        # 바닥 기준선
        fy = head + int((floor_y - y0) * 2)
        d.line([(px, fy), (px + cw, fy)], fill=(255, 120, 120), width=2)
        m = metrics[pid]; info = pets_info[pid]
        d.rectangle([px, head, px + cw - 1, head + ch - 1], outline=(255, 220, 160), width=2)
        # 이름은 밝은 배경 위에서도 읽히게 반투명 판 위에
        lab = '%s · %s' % (info['name'], info['kind'])
        tw = d.textlength(lab, font=font(22))
        d.rectangle([px + 4, head + 4, px + 20 + tw, head + 38], fill=(32, 26, 24))
        d.text((px + 12, head + 8), lab, fill=(255, 238, 214), font=font(22))
        y = head + ch + 8
        d.text((px + 6, y), 'sizeScale ×%.2f' % m['sizeScale'], fill=(255, 214, 150), font=font(22))
        d.text((px + 6, y + 28), '기준 높이 %.1f  (PET_BASE_H × scale)' % m['petH'], fill=(235, 235, 235), font=font(17))
        d.text((px + 6, y + 54), '실측 셀 %.1f×%.1f CSS px · 그림자 %d×%d · 판정 %d×%d' % (
            m['cssW'], m['cssH'], m['shadow']['w'], m['shadow']['h'], m['hit']['w'], m['hit']['h']), fill=(180, 220, 190), font=font(15))
    sheet.save(os.path.join(OUT, '02-size-compare.png'))
    print('saved 02-size-compare.png', sheet.size)


def compose_sprites_check():
    spr = json.load(open(os.path.join(ROOT, 'spr.json'), encoding='utf-8'))
    cols = [('→', 0, 0, False), ('↘', 5, 0, False), ('↓', 4, 0, False), ('↙', 5, 0, True),
            ('←', 0, 0, True), ('↖', 1, 0, True), ('↑', 1, 0, False), ('↗', 1, 0, False),
            ('대기', 3, 0, False), ('애교1', 3, 1, False), ('애교2', 3, 2, False), ('애교3', 3, 3, False)]
    names = {'goldi': '골디 (골든리트리버)', 'foldi': '폴디 (스코티시폴드 고양이)', 'ppiyak': '삐약 (아기 병아리)'}
    cell_w, cell_h, left_w, head_h, pad = 150, 150, 230, 100, 8
    W = left_w + len(cols) * (cell_w + pad) + pad
    H = head_h + len(NEW) * (cell_h + pad) + pad
    out = Image.new('RGB', (W, H), (32, 29, 27))
    d = ImageDraw.Draw(out)
    d.text((pad + 6, 12), '몽글펫 v15 신규 3종 — 4×6(24컷) 시트 컷 확인: 8방향 걷기 + 대기 + 애교', fill=(255, 238, 214), font=font(30))
    d.text((pad + 6, 48), '↘/↙=정면 3/4(row5), ↓=정면 걷기(row4), ←/↖=좌우 반전, ↑/↗=뒷모습(row1) · 대기·애교=row3', fill=(170, 220, 180), font=font(18))
    for ci, (lab, row, col, mir) in enumerate(cols):
        x = left_w + ci * (cell_w + pad)
        d.text((x + 6, head_h - 30), lab, fill=(255, 214, 150), font=font(22))
    for ri, pid in enumerate(NEW):
        S = spr[pid]
        sheet = Image.open(os.path.join(ROOT, S['sheet'])).convert('RGBA')
        cw, ch = S['cw'], S['ch']
        y = head_h + ri * (cell_h + pad)
        d.text((pad + 4, y + cell_h // 2 - 26), names[pid], fill=(255, 238, 214), font=font(22))
        d.text((pad + 4, y + cell_h // 2 + 2), 'spr_%s.png  %d×%d컷' % (pid, cw, ch), fill=(180, 220, 190), font=font(16))
        for ci, (lab, row, col, mir) in enumerate(cols):
            cell = sheet.crop((col * cw, row * ch, (col + 1) * cw, (row + 1) * ch))
            if mir:
                cell = cell.transpose(Image.FLIP_LEFT_RIGHT)
            bb = cell.split()[3].getbbox()
            if not bb:
                fail.append('%s %s 컷이 비어 있음' % (pid, lab))
                continue
            cell = cell.crop(bb)
            sc = min((cell_w - 10) / cell.width, (cell_h - 10) / cell.height)
            cell = cell.resize((max(1, int(cell.width * sc)), max(1, int(cell.height * sc))), Image.LANCZOS)
            tile = Image.new('RGBA', (cell_w, cell_h), (250, 243, 226, 255))
            tile.alpha_composite(cell, ((cell_w - cell.width) // 2, cell_h - cell.height - 4))
            x = left_w + ci * (cell_w + pad)
            out.paste(tile.convert('RGB'), (x, y))
            d.rectangle([x, y, x + cell_w - 1, y + cell_h - 1], outline=(190, 160, 120), width=1)
    out.save(os.path.join(OUT, '04-new-sprites-check.png'))
    print('saved 04-new-sprites-check.png', out.size)


def main():
    nblocks = js_syntax_check()
    sw_check()
    print('JS 문법 검사: inline script %d개 컴파일 OK' % nblocks)

    srv, port = serve(ROOT)
    url = 'http://127.0.0.1:%d/index.html' % port
    metrics, probes, logs, pets_info = {}, {}, [], {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': VW, 'height': VH}, device_scale_factor=2, is_mobile=True, has_touch=True,
                            user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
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
            print('%-7s scale %.2f  petH %.1f  css %.1f×%.1f  hit %d×%d  diag %s' % (
                pid, m['sizeScale'], m['petH'], m['cssW'], m['cssH'], m['hit']['w'], m['hit']['h'], m['diag']))
            if m['diag']:
                fail.append('%s 프레임 오류: %s' % (pid, m['diag']))
            if m['hit']['w'] < 87.5 or m['hit']['h'] < 87.5:
                fail.append('%s 터치 판정이 88×88 미만: %s' % (pid, m['hit']))
            if pid in ('cloud', 'goldi', 'foldi', 'ppiyak'):
                hide_overlays(pg)
                pg.wait_for_timeout(150)
                pg.screenshot(path=os.path.join(LOCAL, 'shot_%s.png' % pid))
            if pid in NEW:
                pr = pg.evaluate(PROBE_JS)
                probes[pid] = pr
                for nm, (erow, emir) in RING_EXPECT.items():
                    d0 = pr['dirs'][nm]
                    if d0['row'] != erow or bool(d0['mirror']) != emir:
                        fail.append('%s/%s 방향: row%d mirror%s (기대 row%d mirror%s)' % (pid, nm, d0['row'], d0['mirror'], erow, emir))
                    if d0['cute']:
                        fail.append('%s/%s: 걷는데 애교 컷이 나옴' % (pid, nm))
                if pr['idle']['row'] != 3 or pr['idle']['col'] != 0:
                    fail.append('%s 대기 컷이 row3 col0 아님: %s' % (pid, pr['idle']))
                if not (pr['cute']['row'] == 3 and pr['cute']['col'] in (1, 2, 3)):
                    fail.append('%s 애교 컷이 안 나옴: %s' % (pid, pr['cute']))
                if pr['sleep']['row'] != 3 or pr['sleep']['col'] != 2:
                    fail.append('%s 자는 컷이 row3 col2 아님: %s' % (pid, pr['sleep']))
                if pr['canvasUrlLen'] < 2000:
                    fail.append('%s 캔버스가 비어 보임 (dataURL %d)' % (pid, pr['canvasUrlLen']))
                if pr['diag']:
                    fail.append('%s probe diag %s' % (pid, pr['diag']))
                print('   probe %s: 8방향 OK · idle %s · cute %s · sleep %s · canvas %d' % (
                    pid, pr['idle'], pr['cute'], pr['sleep'], pr['canvasUrlLen']))

        # 01-room-overview: 골든리트리버와 새로 꾸민 방
        set_pet(pg, 'goldi')
        pg.wait_for_timeout(400)
        hide_overlays(pg)
        pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(OUT, '01-room-overview.png'))
        print('saved 01-room-overview.png')

        # 03-friends-tab: 친구들 탭 12종 전체
        pg.evaluate("()=>{ MP.adoptAll(); MP.setState({cookies:600}); MP.openAdopt(); }")
        pg.wait_for_timeout(1300)
        hide_overlays(pg)
        thumbs = pg.evaluate("""()=>[...document.querySelectorAll('#sheet img[data-pid]')].map(i=>({id:i.dataset.pid, ok:i.complete&&i.naturalWidth>0, nw:i.naturalWidth}))""")
        badth = [t['id'] for t in thumbs if not t['ok']]
        if len(thumbs) != 12 or badth:
            fail.append('친구들 썸네일 문제: %d장, 빈 것 %s' % (len(thumbs), badth))
        pg.evaluate("""()=>{ const s=document.querySelector('#sheet'); s.style.maxHeight='none'; s.style.top='0'; s.style.bottom='auto';
            s.style.transform='none'; s.style.visibility='visible'; s.style.overflow='visible'; s.style.position='fixed'; }""")
        pg.wait_for_timeout(500)
        pg.locator('#sheet').screenshot(path=os.path.join(OUT, '03-friends-tab.png'))
        print('saved 03-friends-tab.png', len(thumbs), 'thumbs')
        b.close()
    srv.shutdown()

    compose_size_compare(metrics, pets_info)
    compose_sprites_check()

    if logs:
        fail.append('콘솔 에러 %d건: %s' % (len(logs), logs[:3]))

    # 12종 sizeScale 기준 검증
    for pid in IDS:
        s = metrics[pid]['sizeScale']
        if abs(metrics[pid]['petH'] - 65 * s) > 0.05:
            fail.append('%s 기준 높이 계산 이상' % pid)
    if abs(metrics['goldi']['sizeScale'] - 1.35) > 0.05: fail.append('골디 sizeScale 범위 밖')
    if not (0.58 <= metrics['ppiyak']['sizeScale'] <= 0.64): fail.append('삐약 sizeScale 범위 밖')
    if metrics['goldi']['petH'] < metrics['cloud']['petH'] * 1.25: fail.append('골디가 구름이보다 충분히 크지 않음')
    if metrics['ppiyak']['petH'] > metrics['cloud']['petH'] * 0.7: fail.append('삐약이 충분히 작지 않음')

    report = {
        'generated': datetime.now().isoformat(timespec='seconds'),
        'url': url,
        'consoleErrors': logs,
        'pets': pets_info,
        'metrics': metrics,
        'probes': probes,
        'fail': fail,
    }
    json.dump(report, open(os.path.join(OUT, 'metrics.json'), 'w'), ensure_ascii=False, indent=1)
    print('\n===== 결과 =====')
    for pid in IDS:
        m = metrics[pid]
        print('%-7s %-4s ×%.2f  기준 %.1f  실측 %.1f×%.1f CSS  hit %d×%d' % (
            pid, pets_info[pid]['name'], m['sizeScale'], m['petH'], m['cssW'], m['cssH'], m['hit']['w'], m['hit']['h']))
    if fail:
        print('실패 %d건' % len(fail))
        for f in fail: print(' -', f)
        sys.exit(1)
    print('PASS: 12종 실측·신규 3종 8방향/애교/대기/잠·썸네일 12장·콘솔 에러 0건')


if __name__ == '__main__':
    main()
