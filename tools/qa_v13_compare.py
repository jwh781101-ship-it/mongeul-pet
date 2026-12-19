#!/usr/bin/env python3
"""몽글펫 v13 보행 QA — v12(이전 커밋 스냅샷)와 v13(현재 폴더)을 390x844 아이폰 화면에서
같은 조건으로 걷기·달리기 시켜 실측값을 비교하고 비교 시트를 만든다.

측정 항목 (걷기 170 px/s · 달리기 330 px/s, 정속 구간 1.3초를 requestAnimationFrame 으로 샘플):
  · 바운스: #motion 의 translateY(px) — 위로 뜬 최대/아래로 내려간 최대/전체 폭
  · 스쿼시: scaleY 최소~최대
  · 기울기: rotate 각도 최소~최대
  · 그림자: width(px) 최소~최대, opacity 최소~최대, translateX(px) 범위

사용:
  python3 tools/qa_v13_compare.py <v12_dir> <v13_dir> <out_dir>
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

V12 = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '/workspace/.tmp/mongeul-v12')
V13 = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.abspath(sys.argv[3] if len(sys.argv) > 3 else '/workspace/downloads/mongeul-motion-v13-20261219')
os.makedirs(OUT, exist_ok=True)

CROP_W, CROP_H = 230, 230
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


READ_JS = """() => {
  const m=document.querySelector('#motion'), s=document.querySelector('#petshadow');
  const mt=getComputedStyle(m).transform||'';
  let a=1,b=0,c=0,d=1,e=0,f=0;
  const mm=mt.match(/matrix\\(([^)]+)\\)/);
  if(mm){ const v=mm[1].split(',').map(Number); a=v[0]; b=v[1]; c=v[2]; d=v[3]; e=v[4]; f=v[5]; }
  const st=s.style.transform||'';
  const tm=st.match(/translateX\\(calc\\(-50% \\+ ([+-]?[\\d.]+)px\\)\\)/);
  const an=(window.MP&&window.MP.animState&&window.MP.animState())||{};
  return {ty:+f.toFixed(2), tx:+e.toFixed(2), rot:+(Math.atan2(b,a)*180/Math.PI).toFixed(2),
          sx:+Math.hypot(a,b).toFixed(4), sy:+Math.hypot(c,d).toFixed(4),
          shw:Math.round(parseFloat(s.style.width)||0), sho:+(parseFloat(s.style.opacity)||0).toFixed(3),
          shx:tm?+parseFloat(tm[1]).toFixed(2):0, row:an.row, col:an.col};
}"""

SAMPLE_JS = """async ({ms}) => {
  const out=[]; const t0=performance.now();
  await new Promise(res=>{
    function tick(){
      const m=document.querySelector('#motion'), s=document.querySelector('#petshadow');
      const mt=getComputedStyle(m).transform||'';
      let a=1,b=0,c=0,d=1,e=0,f=0;
      const mm=mt.match(/matrix\\(([^)]+)\\)/);
      if(mm){ const v=mm[1].split(',').map(Number); a=v[0]; b=v[1]; c=v[2]; d=v[3]; e=v[4]; f=v[5]; }
      const st=s.style.transform||'';
      const tm=st.match(/translateX\\(calc\\(-50% \\+ ([+-]?[\\d.]+)px\\)\\)/);
      const an=(window.MP&&window.MP.animState&&window.MP.animState())||{};
      out.push({t:+(performance.now()-t0).toFixed(1), ty:+f.toFixed(2), tx:+e.toFixed(2),
                rot:+(Math.atan2(b,a)*180/Math.PI).toFixed(2), sx:+Math.hypot(a,b).toFixed(4), sy:+Math.hypot(c,d).toFixed(4),
                shw:Math.round(parseFloat(s.style.width)||0), sho:+(parseFloat(s.style.opacity)||0).toFixed(3),
                shx:tm?+parseFloat(tm[1]).toFixed(2):0, row:an.row, col:an.col});
      if(performance.now()-t0<ms) requestAnimationFrame(tick); else res();
    }
    requestAnimationFrame(tick);
  });
  return out;
}"""

BOX_JS = """() => { const r=document.querySelector('#petwrap').getBoundingClientRect();
  return {l:r.left,r:r.right,t:r.top,b:r.bottom,w:r.width,h:r.height}; }"""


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
    pg.wait_for_timeout(1600)
    if pg.evaluate("!window.MP || !MP.P()"):
        pg.evaluate("() => { const b=document.querySelector('#sheet .card .pill[data-id]'); if(b) b.click(); }")
        pg.wait_for_timeout(1600)
    pg.evaluate("(() => { MP.stopAll(); MP.roamHold(999999); MP.teleport(560,1010); })()")
    pg.wait_for_timeout(500)
    return ctx, pg, logs


def measure(pg, speed, x0=250, x1=950, pre=350, ms=1300):
    pg.evaluate(f"(() => {{ MP.stopAll(); MP.teleport({x0},1010); }})()")
    pg.wait_for_timeout(320)
    pg.evaluate(f"(() => {{ MP.goTo({x1},1010,{speed}); }})()")
    pg.wait_for_timeout(pre)
    samples = pg.evaluate(SAMPLE_JS, {"ms": ms})
    pg.evaluate("(() => { MP.stopAll(); MP.teleport(560,1010); })()")
    pg.wait_for_timeout(350)
    tys = [s["ty"] for s in samples]
    sys_ = [s["sy"] for s in samples]
    rots = [s["rot"] for s in samples]
    shw = [s["shw"] for s in samples]
    sho = [s["sho"] for s in samples]
    shx = [s["shx"] for s in samples]
    return {
        "n": len(samples), "speed": speed,
        "lift_up_max": round(max(-t for t in tys), 2),
        "drop_down_max": round(max(tys), 2),
        "bounce_range_px": round(max(tys) - min(tys), 2),
        "sy_min": round(min(sys_), 4), "sy_max": round(max(sys_), 4),
        "sy_range_pct": round((max(sys_) - min(sys_)) * 100, 2),
        "tilt_min": round(min(rots), 2), "tilt_max": round(max(rots), 2),
        "tilt_abs_max": round(max(abs(r) for r in rots), 2),
        "shadow_w_min": min(shw), "shadow_w_max": max(shw),
        "shadow_op_min": min(sho), "shadow_op_max": max(sho),
        "shadow_x_min": min(shx), "shadow_x_max": max(shx),
        "rows": sorted(set(s["row"] for s in samples)),
    }


def capture_frames(pg, out_dir, tag, speed, gap, n=8, pre=380):
    x0, x1 = 250, 950
    pg.evaluate(f"(() => {{ MP.stopAll(); MP.teleport({x0},1010); }})()")
    pg.wait_for_timeout(320)
    pg.evaluate(f"(() => {{ MP.goTo({x1},1010,{speed}); }})()")
    pg.wait_for_timeout(pre)
    items = []
    for i in range(n):
        inf = pg.evaluate(READ_JS)
        box = pg.evaluate(BOX_JS)
        cx = box["l"] + box["w"] / 2
        by = box["b"]
        x = max(0, min(VW - CROP_W, cx - CROP_W / 2))
        y = max(0, min(VH - CROP_H, by - CROP_H + 30))
        path = os.path.join(out_dir, f"{tag.replace(' ', '_')}_{i}.png")
        pg.screenshot(path=path, clip={"x": x, "y": y, "width": CROP_W, "height": CROP_H})
        items.append((f"{tag} {i}  dy={inf['ty']:+.1f}px sy={inf['sy']:.3f} rot={inf['rot']:+.1f}", path))
        if i < n - 1:
            pg.wait_for_timeout(gap)
    return items


def make_sheet(rows, path, title):
    """rows: list of (header, items[(label, file)])"""
    cols = max(len(it) for _, it in rows)
    pad, head, rowh, lab = 8, 38, 26, 20
    w, h = CROP_W, CROP_H
    W = pad + cols * (w + pad)
    H = head + len(rows) * (rowh + h + lab + pad)
    im = Image.new("RGB", (W, H), (34, 30, 28))
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
        fsm = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11)
    except Exception:
        font = ImageFont.load_default()
        fsm = font
    d.text((10, 9), title, fill=(255, 236, 214), font=font)
    y = head
    for header, items in rows:
        d.text((10, y + 5), header, fill=(160, 232, 170), font=fsm)
        y += rowh
        for c, (label, fp) in enumerate(items):
            x = pad + c * (w + pad)
            try:
                im.paste(Image.open(fp).convert("RGB").resize((w, h)), (x, y))
            except Exception:
                d.text((x + 6, y + 6), "missing", fill=(255, 80, 80), font=fsm)
            d.text((x + 3, y + h + 2), label, fill=(238, 222, 204), font=fsm)
        y += h + lab + pad
    im.save(path)
    print("sheet:", path)


def main():
    s12, p12 = serve(V12)
    s13, p13 = serve(V13)
    url12, url13 = f"http://127.0.0.1:{p12}/", f"http://127.0.0.1:{p13}/"
    results = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        sheet_rows = []
        for tag, url in (("v12", url12), ("v13", url13)):
            ctx, pg, logs = open_page(browser, url)
            results[tag] = {
                "url": url,
                "motionLib": pg.evaluate("MP.motionLib()"),
                "walk": measure(pg, 170),
                "run": measure(pg, 330),
            }
            results[tag]["logs"] = logs
            f_walk = capture_frames(pg, OUT, f"{tag} walk", 170, gap=95)
            pg.evaluate("(() => { MP.stopAll(); MP.teleport(560,1010); })()")
            pg.wait_for_timeout(400)
            f_run = capture_frames(pg, OUT, f"{tag} run", 330, gap=45)
            pg.evaluate("(() => { MP.stopAll(); MP.teleport(560,1010); })()")
            pg.wait_for_timeout(400)
            sheet_rows.append((tag, f_walk, f_run))
            ctx.close()
        browser.close()
    s12.shutdown(); s13.shutdown()

    def stat_line(tag, kind):
        m = results[tag][kind]
        return (f"{tag} {kind} ({m['speed']}px/s): bounce up {m['lift_up_max']}px / down {m['drop_down_max']}px "
                f"(range {m['bounce_range_px']}px) · sy {m['sy_min']:.3f}-{m['sy_max']:.3f} "
                f"· tilt {m['tilt_min']:+.2f}..{m['tilt_max']:+.2f}° · shadow w {m['shadow_w_min']}-{m['shadow_w_max']}px "
                f"op {m['shadow_op_min']}-{m['shadow_op_max']}")

    rows = [
        (stat_line("v12", "walk"), sheet_rows[0][1]),
        (stat_line("v13", "walk"), sheet_rows[1][1]),
        (stat_line("v12", "run"), sheet_rows[0][2]),
        (stat_line("v13", "run"), sheet_rows[1][2]),
    ]
    make_sheet(rows, os.path.join(OUT, "compare_walk_v12_v13.png"),
               "mongeul-pet v12 vs v13 — 390x844 iPhone, walk 170px/s (row0) & run 330px/s (row2), steady 1.3s")

    with open(os.path.join(OUT, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    for tag in ("v12", "v13"):
        for kind in ("walk", "run"):
            print(stat_line(tag, kind))
        print(tag, "logs:", results[tag]["logs"])
        print(tag, "motionLib:", results[tag]["motionLib"])


if __name__ == "__main__":
    main()
