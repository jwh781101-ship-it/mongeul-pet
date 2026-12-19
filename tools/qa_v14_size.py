#!/usr/bin/env python3
"""몽글펫 v14 캐릭터 크기 QA — v13(이전 커밋 스냅샷)과 v14(현재 폴더)를 390x844 아이폰 화면에서
같은 조건으로 띄워 크기·그림자·말풍선·터치 판정·깃털 놀이를 실측 비교하고 스크린샷을 만든다.

사용:
  python3 tools/qa_v14_size.py <v13_dir> <v14_dir> <out_dir>
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont

V13 = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '/workspace/.tmp/mongeul-v13')
V14 = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.abspath(sys.argv[3] if len(sys.argv) > 3 else '/workspace/downloads/mongeul-size-v14-20261219')
os.makedirs(OUT, exist_ok=True)

VW, VH = 390, 844


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve(root):
    handler = functools.partial(Quiet, directory=root)
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


MEASURE_JS = """() => {
  const wrap=document.querySelector('#petwrap'), sh=document.querySelector('#petshadow'), bub=document.querySelector('#bubble');
  const r=wrap.getBoundingClientRect(), sr=sh.getBoundingClientRect();
  const cell = (window.MP && MP.cellSize) ? MP.cellSize() : {w:parseFloat(wrap.style.width)||0,h:parseFloat(wrap.style.height)||0};
  const st = MP.state();
  const depth = 0.84 + 0.34*Math.min(1,Math.max(0,(st.py-440)/(1200-440)));
  const hit = (MP.rect) ? MP.rect() : {l:r.left-12, t:r.top-14, r:r.right+12, b:r.bottom+8};
  const br = bub.getBoundingClientRect();
  return {
    cellW: cell.w, cellH: cell.h, depth: +depth.toFixed(3),
    wrap: {l:+r.left.toFixed(1), t:+r.top.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1), b:+r.bottom.toFixed(1)},
    shadow: {w:+(parseFloat(sh.style.width)||0).toFixed(1), h:+(parseFloat(sh.style.height)||0).toFixed(1), op:+(parseFloat(sh.style.opacity)||0).toFixed(3), boxW:+sr.width.toFixed(1), boxH:+sr.height.toFixed(1)},
    hit: {w:+(hit.r-hit.l).toFixed(1), h:+(hit.b-hit.t).toFixed(1)},
    bubble: {on: bub.classList.contains('on'), w:+br.width.toFixed(1), h:+br.height.toFixed(1), gapAboveWrapTop:+(r.top-br.bottom).toFixed(1)},
    px: st.px, py: st.py, diag: st.diag, cur: st.cur, pets: st.pets,
  };
}"""


def open_page(browser, url):
    ctx = browser.new_context(viewport={"width": VW, "height": VH}, device_scale_factor=2,
                              is_mobile=True, has_touch=True,
                              user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
    ctx.add_init_script("try{localStorage.setItem('mongeul_hint','1');}catch(e){}")
    pg = ctx.new_page()
    logs = []
    pg.on("console", lambda m: logs.append(f"[{m.type}] {m.text}") if m.type in ("error", "warning") else None)
    pg.on("pageerror", lambda e: logs.append(f"[pageerror] {e}"))
    pg.goto(url, wait_until="load")
    pg.wait_for_timeout(1700)
    if pg.evaluate("!window.MP || !MP.P()"):
        pg.evaluate("() => { const b=document.querySelector('#sheet .card .pill[data-id]'); if(b) b.click(); }")
        pg.wait_for_timeout(1700)
    pg.evaluate("(() => { MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); })()")
    pg.wait_for_timeout(600)
    return ctx, pg, logs


def measure(pg, tag):
    pg.evaluate("(() => { MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); MP.say('안녕! 나는 몽글이야', 4000); })()")
    pg.wait_for_timeout(450)
    m = pg.evaluate(MEASURE_JS)
    # 말풍선을 닫고 펫 영역으로 잘라 저장
    pg.evaluate("(() => { document.querySelector('#bubble').classList.remove('on'); })()")
    pg.wait_for_timeout(250)
    m2 = pg.evaluate(MEASURE_JS)
    return m, m2


def crop_around(pg, path, size=200, up=1.0):
    box = pg.evaluate("() => { const r=document.querySelector('#petwrap').getBoundingClientRect(); return {l:r.left,t:r.top,b:r.bottom,w:r.width,h:r.height}; }")
    cx = box["l"] + box["w"] / 2
    cy = box["b"] - box["h"] * 0.4
    size = int(size * up)
    x = max(0, min(VW - size, cx - size / 2))
    y = max(0, min(VH - size, cy - size / 2))
    pg.screenshot(path=path, clip={"x": x, "y": y, "width": size, "height": size})
    return {"x": x, "y": y, "size": size, "petBox": box}


def walk_frames(pg, out_dir, tag, speed=330, gap=90, n=8):
    x0, x1 = 250, 950
    pg.evaluate(f"(() => {{ MP.stopAll(); MP.teleport({x0},1010); }})()")
    pg.wait_for_timeout(350)
    pg.evaluate(f"(() => {{ MP.goTo({x1},1010,{speed}); }})()")
    pg.wait_for_timeout(380)
    files = []
    for i in range(n):
        box = pg.evaluate("() => { const r=document.querySelector('#petwrap').getBoundingClientRect(); return {l:r.left,t:r.top,b:r.bottom,w:r.width,h:r.height}; }")
        cx = box["l"] + box["w"] / 2
        by = box["b"]
        cw, ch = 150, 150
        x = max(0, min(VW - cw, cx - cw / 2))
        y = max(0, min(VH - ch, by - ch + 18))
        fp = os.path.join(out_dir, f"{tag}_walk_{i}.png")
        pg.screenshot(path=fp, clip={"x": x, "y": y, "width": cw, "height": ch})
        files.append(fp)
        if i < n - 1:
            pg.wait_for_timeout(gap)
    pg.evaluate("(() => { MP.stopAll(); MP.teleport(560,1010); })()")
    pg.wait_for_timeout(300)
    return files


def feather_test(pg):
    """깃털 놀이: 고정된 깃털을 3초 쫓게 해서 잡힌 횟수(토스트 성공 여부)를 본다."""
    pg.evaluate("(() => { MP.stopAll(); MP.teleport(560,1010); })()")
    pg.wait_for_timeout(250)
    pg.evaluate("(() => { MP.startFeather(); })()")
    pg.wait_for_timeout(3200)
    toast = pg.evaluate("(() => { MP.endFeather(); return document.querySelector('#toast').textContent; })()")
    pg.wait_for_timeout(300)
    pg.evaluate("(() => { MP.stopAll(); MP.teleport(560,1010); })()")
    return toast


def label(img, text, sub=None):
    w, h = img.size
    out = Image.new("RGB", (w, h + 54), (34, 30, 28))
    out.paste(img, (0, 54))
    d = ImageDraw.Draw(out)
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 20)
        fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
    except Exception:
        f = fs = ImageFont.load_default()
    d.text((10, 6), text, fill=(255, 236, 214), font=f)
    if sub:
        d.text((10, 30), sub, fill=(170, 220, 180), font=fs)
    return out


def fnum(x):
    return (f"{x:.1f}" if isinstance(x, float) else str(x))


def roam_test(pg):
    """자유 산책: 6초 동안 실제 순항 속도(world px/s)와 보행 박자(gaitHz)를 샘플한다."""
    pg.evaluate("(() => { MP.stopAll(); MP.teleport(560,1010); MP.roamOn(true); })()")
    pg.wait_for_timeout(300)
    s = pg.evaluate("""async () => {
      const out=[]; const t0=performance.now();
      while(performance.now()-t0 < 6000){
        const st=MP.state(); const sp=Math.hypot(st.vx||0,st.vy||0);
        if(sp>5) out.push({sp:+sp.toFixed(1), hz:st.gaitHz});
        await new Promise(r=>setTimeout(r,90));
      }
      MP.stopAll(); MP.roamOn(false); MP.teleport(560,1010);
      return out;
    }""")
    pg.wait_for_timeout(250)
    if not s:
        return {"n": 0}
    sp = sorted(x["sp"] for x in s); hz = sorted(x["hz"] for x in s)
    return {"n": len(s), "speed_p50": sp[len(sp) // 2], "speed_max": sp[-1], "hz_p50": hz[len(hz) // 2], "hz_min": hz[0], "hz_max": hz[-1]}


def pick_test(pg):
    """꾹 눌러 들기: 펫 한가운데를 420ms 눌렀다가 옮기고 놓는다."""
    box = pg.evaluate("() => { const r=document.querySelector('#petwrap').getBoundingClientRect(); return {cx:r.left+r.width/2, cy:r.top+r.height/2}; }")
    pg.mouse.move(box["cx"], box["cy"])
    pg.mouse.down()
    pg.wait_for_timeout(430)
    picked = pg.evaluate("() => MP.state().picked")
    pg.mouse.move(box["cx"] + 40, box["cy"] - 10, steps=6)
    pg.wait_for_timeout(200)
    px = pg.evaluate("() => MP.state().px")
    pg.mouse.up()
    pg.wait_for_timeout(250)
    dropped = not pg.evaluate("() => MP.state().picked")
    return {"picked_after_430ms": picked, "px_after_drag": round(px, 1), "dropped": dropped}


def main():
    s13, p13 = serve(V13)
    s14, p14 = serve(V14)
    url13, url14 = f"http://127.0.0.1:{p13}/", f"http://127.0.0.1:{p14}/"
    results = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        shots = {}
        for tag, url in (("v13", url13), ("v14", url14)):
            ctx, pg, logs = open_page(browser, url)
            m_bub, m = measure(pg, tag)
            full = os.path.join(OUT, f"{tag}_full.png")
            pg.screenshot(path=full)
            # 말풍선이 뜬 모습도 저장
            pg.evaluate("(() => { MP.say('안녕! 나는 몽글이야', 5000); })()")
            pg.wait_for_timeout(420)
            bubshot = os.path.join(OUT, f"{tag}_bubble.png")
            crop_around(pg, bubshot, size=210)
            pg.evaluate("(() => { document.querySelector('#bubble').classList.remove('on'); })()")
            pg.wait_for_timeout(200)
            zoom = os.path.join(OUT, f"{tag}_idle_zoom.png")
            zi = crop_around(pg, zoom, size=200)
            walk = walk_frames(pg, OUT, tag)
            toast = feather_test(pg)
            roam = roam_test(pg)
            pick = pick_test(pg)
            pg.evaluate("(() => { MP.stopAll(); MP.teleport(560,1010); })()")
            pg.wait_for_timeout(300)
            # 톡톡: 판정 영역(rect) 안쪽 맨 가장자리에서 톡 눌러도 반응하는가
            hit = pg.evaluate("""() => { if (MP.rect) return MP.rect(); const r=document.querySelector('#petwrap').getBoundingClientRect(); return {l:r.left-12,t:r.top-14,r:r.right+12,b:r.bottom+8}; }""")
            before = pg.evaluate("(() => ({fun: MP.P().fun, strokes: MP.S.stats.strokes||0}))()")
            cx = (hit["l"] + hit["r"]) / 2
            cy = (hit["t"] + hit["b"]) / 2
            ex = hit["l"] + 4  # 왼쪽 가장자리 안쪽 4px
            pg.touchscreen.tap(ex, cy)
            pg.wait_for_timeout(350)
            after = pg.evaluate("(() => ({fun: MP.P().fun, cute: MP.state().cute}))()")
            results[tag] = {
                "url": url, "motionLib": pg.evaluate("MP.motionLib()"),
                "size_bubble_on": m_bub, "size": m,
                "hit_test_edge_tap": {"x": round(ex, 1), "y": round(cy, 1), "before": before, "after": after},
                "feather_toast": toast, "roam": roam, "pick": pick,
                "logs": logs,
            }
            shots[tag] = {"full": full, "zoom": zoom, "zi": zi, "walk": walk}
            ctx.close()
        browser.close()
    s13.shutdown(); s14.shutdown()

    # ---- before_after.png: 전체 화면 나란히 + 펫 확대 나란히 ----
    a = Image.open(shots["v13"]["full"]).convert("RGB")
    b = Image.open(shots["v14"]["full"]).convert("RGB")
    za = Image.open(shots["v13"]["zoom"]).convert("RGB")
    zb = Image.open(shots["v14"]["zoom"]).convert("RGB")
    m13, m14 = results["v13"]["size"], results["v14"]["size"]
    la = label(a, f"v13 (before)  cell {m13['cellW']}x{m13['cellH']}", f"screen {m13['wrap']['w']}x{m13['wrap']['h']}px · shadow {m13['shadow']['w']}x{za.height and m13['shadow']['h']}px")
    lb = label(b, f"v14 (after)  cell {m14['cellW']}x{m14['cellH']}", f"screen {m14['wrap']['w']}x{m14['wrap']['h']}px · shadow {m14['shadow']['w']}x{m14['shadow']['h']}px")
    pad = 14
    W = pad + la.width + pad + lb.width + pad
    H = pad + max(la.height, lb.height) + pad + 54 + zb.height + pad
    sheet = Image.new("RGB", (W, H), (34, 30, 28))
    sheet.paste(la, (pad, pad))
    sheet.paste(lb, (pad + la.width + pad, pad))
    y2 = pad + max(la.height, lb.height) + pad
    zl = Image.open(shots["v13"]["zoom"]).convert("RGB").resize((zb.width, zb.height), Image.NEAREST)
    zr = zb.resize((zb.width, zb.height), Image.NEAREST)
    d = ImageDraw.Draw(sheet)
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
    except Exception:
        f = ImageFont.load_default()
    d.text((pad, y2 + 4), "v13 zoom (x2)", fill=(255, 236, 214), font=f)
    d.text((pad + la.width + pad, y2 + 4), "v14 zoom (x2)", fill=(255, 236, 214), font=f)
    sheet.paste(zl, (pad, y2 + 28))
    sheet.paste(zr, (pad + la.width + pad, y2 + 28))
    ba = os.path.join(OUT, "before_after.png")
    sheet.save(ba)
    print("sheet:", ba)

    # ---- 걷기 연속 프레임 비교(v13 vs v14) ----
    rows = []
    for tag in ("v13", "v14"):
        ims = [Image.open(p).convert("RGB").resize((150, 150)) for p in shots[tag]["walk"]]
        row = Image.new("RGB", (150 * len(ims) + 8 * (len(ims) + 1), 150 + 34), (34, 30, 28))
        dd = ImageDraw.Draw(row)
        try:
            f2 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
        except Exception:
            f2 = ImageFont.load_default()
        dd.text((10, 8), f"{tag} walk frames (run cut)", fill=(255, 236, 214), font=f2)
        for i, im in enumerate(ims):
            row.paste(im, (8 + i * 158, 34))
        rows.append(row)
    wmax = max(r.width for r in rows)
    walk_sheet = Image.new("RGB", (wmax, sum(r.height for r in rows) + 12), (34, 30, 28))
    yy = 0
    for r in rows:
        walk_sheet.paste(r, (0, yy)); yy += r.height + 12
    wsp = os.path.join(OUT, "walk_compare_v13_v14.png")
    walk_sheet.save(wsp)
    print("sheet:", wsp)

    with open(os.path.join(OUT, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    for tag in ("v13", "v14"):
        r = results[tag]
        m = r["size"]; mb = r["size_bubble_on"]
        print(f"== {tag} ==")
        print(f"  cell(world) {m['cellW']}x{m['cellH']} @depth {m['depth']}  screen {m['wrap']['w']}x{m['wrap']['h']} CSS px")
        print(f"  shadow {m['shadow']['w']}x{m['shadow']['h']} (box {m['shadow']['boxW']}x{m['shadow']['boxH']}) op {m['shadow']['op']}")
        print(f"  hit area {m['hit']['w']}x{m['hit']['h']} CSS px")
        print(f"  bubble {mb['bubble']['w']}x{mb['bubble']['h']} gap above wrap top {mb['bubble']['gapAboveWrapTop']} CSS px")
        print(f"  feather toast: {r['feather_toast']!r}")
        print(f"  roam: {r['roam']}")
        print(f"  pick: {r['pick']}")
        print(f"  edge tap: {r['hit_test_edge_tap']}")
        print(f"  diag: {m['diag']}  logs: {r['logs']}")
    c13, c14 = results["v13"]["size"], results["v14"]["size"]
    print("ratio cellH: %.3f  cellW: %.3f  screenW: %.3f  screenH: %.3f  shadowW: %.3f  shadowH: %.3f" % (
        c14["cellH"] / c13["cellH"], c14["cellW"] / c13["cellW"],
        c14["wrap"]["w"] / c13["wrap"]["w"], c14["wrap"]["h"] / c13["wrap"]["h"],
        c14["shadow"]["w"] / c13["shadow"]["w"], c14["shadow"]["h"] / c13["shadow"]["h"]))


if __name__ == "__main__":
    main()
