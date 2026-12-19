#!/usr/bin/env python3
"""몽글펫 v12 모션 QA — 390x844(iPhone) 뷰포트에서 실제 주행을 프레임으로 찍어 컨택트 시트로 만든다.

사용:
  python3 tools/qa_motion_shots.py <URL> <OUT_DIR> [--tag before|after]
"""
import sys, os, json, time
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw

URL = sys.argv[1] if len(sys.argv) > 1 else "https://jwh781101-ship-it.github.io/mongeul-pet/"
OUT = sys.argv[2] if len(sys.argv) > 2 else "downloads/mongeul-motion-20261219/after"
TAG = sys.argv[4] if len(sys.argv) > 4 and sys.argv[3] == "--tag" else os.path.basename(OUT)
os.makedirs(OUT, exist_ok=True)

CROP_W, CROP_H = 230, 230


def shot(pg, name):
    """펫 발밑 중심으로 잘라 저장한다."""
    box = pg.evaluate("""() => { const r=document.querySelector('#petwrap').getBoundingClientRect();
        return {l:r.left,r:r.right,t:r.top,b:r.bottom,w:r.width,h:r.height}; }""")
    cx = box["l"] + box["w"] / 2
    by = box["b"]
    x = max(0, min(390 - CROP_W, cx - CROP_W / 2))
    y = max(0, min(844 - CROP_H, by - CROP_H + 30))
    path = os.path.join(OUT, name + ".png")
    pg.screenshot(path=path, clip={"x": x, "y": y, "width": CROP_W, "height": CROP_H})
    return {"file": path, "box": box}


def sample_transform(pg, n, gap_ms):
    return pg.evaluate("""async ({n, gap}) => {
      const m = document.querySelector('#motion');
      const s = document.querySelector('#petshadow');
      const out = [];
      for (let i = 0; i < n; i++) {
        const cs = getComputedStyle(m);
        out.push({ t: Math.round(performance.now()), tf: cs.transform,
                   shw: Math.round(parseFloat(s.style.width) || 0), sho: s.style.opacity });
        await new Promise(r => setTimeout(r, gap));
      }
      return out;
    }""", {"n": n, "gap": gap_ms})


def sheet(items, cols, path, title):
    """items: list of (label, filepath)"""
    w, h = CROP_W, CROP_H
    rows = (len(items) + cols - 1) // cols
    pad, head = 8, 34
    W = cols * (w + pad) + pad
    H = head + rows * (h + pad + 20) + pad
    im = Image.new("RGB", (W, H), (38, 34, 32))
    d = ImageDraw.Draw(im)
    d.text((10, 8), title, fill=(255, 235, 210))
    for i, (label, fp) in enumerate(items):
        r, c = divmod(i, cols)
        x = pad + c * (w + pad)
        y = head + r * (h + pad + 20)
        try:
            im.paste(Image.open(fp).convert("RGB").resize((w, h)), (x, y))
        except Exception as e:
            d.text((x + 6, y + 6), "missing", fill=(255, 80, 80))
        d.text((x + 4, y + h + 3), label, fill=(240, 220, 200))
    im.save(path)
    print("sheet:", path)


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                        is_mobile=True, has_touch=True,
                        user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
    ctx.add_init_script("try{localStorage.setItem('mongeul_hint','1');}catch(e){}")
    pg = ctx.new_page()
    logs = []
    pg.on("console", lambda m: logs.append(f"[{m.type}] {m.text}"))
    pg.on("pageerror", lambda e: logs.append(f"[pageerror] {e}"))
    pg.goto(URL, wait_until="load")
    pg.wait_for_timeout(1800)

    # 첫 실행이면 첫 친구(구름이) 선택
    if pg.evaluate("!window.MP || !MP.P()"):
        pg.evaluate("""() => { const b = document.querySelector('#sheet .card .pill[data-id]'); if (b) b.click(); }""")
        pg.wait_for_timeout(1600)
    info = {"title": pg.title(), "url": pg.url, "inner": pg.evaluate("[innerWidth,innerHeight]")}
    info["hasMP"] = pg.evaluate("!!window.MP")
    info["motionLib"] = pg.evaluate("!!(window.Motion && window.Motion.spring)")

    # 자유 산책·돌발행동을 잠시 멈춰 같은 조건으로 찍는다
    pg.evaluate("MP.stopAll(); MP.roamHold(999999); MP.teleport(560, 1010);")
    pg.wait_for_timeout(700)

    items = []

    # 1) 대기: 호흡·흔들림 (연속 6프레임)
    tf_idle = sample_transform(pg, 1, 0)
    for i in range(6):
        r = shot(pg, f"idle_{i}")
        items.append((f"idle +{i*140}ms", r["file"]))
        pg.wait_for_timeout(140)
    info["idle_tf"] = sample_transform(pg, 10, 150)

    # 2) 걷기: 오른쪽으로 340px 이동 — 가속 구간 + 보행 연속 프레임
    pg.evaluate("(() => { MP.teleport(300, 1010); MP.goTo(680, 1010, 260); })()")
    pg.wait_for_timeout(420)
    for i in range(8):
        r = shot(pg, f"walk_{i}")
        items.append((f"walk +{i*85}ms", r["file"]))
        pg.wait_for_timeout(85)
    info["walk_tf"] = sample_transform(pg, 8, 60)
    pg.evaluate("(() => { MP.stopAll(); MP.teleport(560, 1010); })()")
    pg.wait_for_timeout(600)

    # 3) 톡톡: 기쁨 점프/젤리 바운스 반응
    pg.evaluate("MP.tap()")
    for i, t in enumerate([0, 60, 130, 210, 300, 420]):
        if i > 0:
            pg.wait_for_timeout(t - [0, 60, 130, 210, 300, 420][i - 1])
        r = shot(pg, f"tap_{i}")
        items.append((f"tap +{t}ms", r["file"]))
    pg.wait_for_timeout(500)

    # 4) 쓰다듬기(애교): 문질러 애교 모션
    pg.evaluate("MP.stroke(); MP.stroke();")
    for i in range(8):
        if i > 0:
            pg.evaluate("MP.stroke();")
        r = shot(pg, f"cute_{i}")
        items.append((f"cute +{i*170}ms", r["file"]))
        pg.wait_for_timeout(170)
    pg.wait_for_timeout(400)

    # 5) 방향 전환: 왼쪽 위로 (각도 링 회전 + 기울기)
    pg.evaluate("(() => { MP.teleport(760, 980); MP.goTo(420, 760, 280); })()")
    pg.wait_for_timeout(300)
    for i in range(6):
        r = shot(pg, f"turn_{i}")
        items.append((f"turn +{i*90}ms", r["file"]))
        pg.wait_for_timeout(90)
    pg.evaluate("(() => { MP.stopAll(); MP.teleport(560, 1010); })()")

    info["state"] = pg.evaluate("MP.state()")
    info["logs"] = logs
    print(json.dumps({k: v for k, v in info.items() if k not in ("idle_tf", "walk_tf")}, ensure_ascii=False, indent=1)[:3000])
    print("idle transforms:", json.dumps(info.get("idle_tf", []))[:1600])
    print("walk transforms:", json.dumps(info.get("walk_tf", []))[:1600])

    sheet(items[:6], 6, os.path.join(OUT, f"{TAG}_1_idle.png"), f"{TAG} · 대기(호흡) 6프레임")
    sheet(items[6:14], 8, os.path.join(OUT, f"{TAG}_2_walk.png"), f"{TAG} · 걷기(오른쪽) 8프레임")
    sheet(items[14:20], 6, os.path.join(OUT, f"{TAG}_3_tap.png"), f"{TAG} · 톡톡 반응 6프레임")
    sheet(items[20:28], 8, os.path.join(OUT, f"{TAG}_4_cute.png"), f"{TAG} · 쓰다듬기(애교) 8프레임")
    sheet(items[28:34], 6, os.path.join(OUT, f"{TAG}_5_turn.png"), f"{TAG} · 방향 전환(↙) 6프레임")
    full = os.path.join(OUT, f"{TAG}_0_full.png")
    pg.evaluate("(() => { MP.stopAll(); MP.teleport(560, 1010); })()")
    pg.wait_for_timeout(500)
    pg.screenshot(path=full)
    print("full:", full)
    b.close()
