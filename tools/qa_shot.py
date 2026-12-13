#!/usr/bin/env python3
"""QA: 라이브 페이지를 390x844(iPhone) 뷰포트로 열어 스크린샷·콘솔 로그·이미지 상태를 수집한다."""
import sys, json, os
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://jwh781101-ship-it.github.io/mongeul-pet/"
OUT = sys.argv[2] if len(sys.argv) > 2 else "downloads/mongeul-v11"

os.makedirs(OUT, exist_ok=True)

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                        is_mobile=True, has_touch=True,
                        user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
    pg = ctx.new_page()
    logs = []
    pg.on("console", lambda m: logs.append(f"[{m.type}] {m.text}"))
    pg.on("pageerror", lambda e: logs.append(f"[pageerror] {e}"))
    pg.goto(URL, wait_until="load")
    pg.wait_for_timeout(2500)

    info = {}
    info["title"] = pg.title()
    info["inner"] = pg.evaluate("[innerWidth,innerHeight]")
    pg.screenshot(path=f"{OUT}/00-room.png")

    # 친구들 모달 열기
    pg.click("#sheet", timeout=1000) if False else None
    pg.evaluate("document.querySelector('[data-a=more]')?.click()")
    pg.wait_for_timeout(700)
    pg.screenshot(path=f"{OUT}/01-more.png")
    # 친구들 버튼
    ok = pg.evaluate("""() => {
      const b=[...document.querySelectorAll('#sheet [data-m]')].find(x=>x.dataset.m==='adopt');
      if(b){ b.click(); return true } return false
    }""")
    info["adopt_clicked"] = ok
    pg.wait_for_timeout(1200)
    imgs = pg.evaluate("""() => [...document.querySelectorAll('#sheet .card img')].map(im=>({
      src: im.getAttribute('src'), nw: im.naturalWidth, nh: im.naturalHeight,
      w: im.clientWidth, h: im.clientHeight, complete: im.complete }))""")
    info["card_imgs"] = imgs
    info["sheet_scrollH"] = pg.evaluate("document.querySelector('#sheet').scrollHeight")
    pg.screenshot(path=f"{OUT}/02-friends-top.png")
    pg.evaluate("document.querySelector('#sheet').scrollTop = 400")
    pg.wait_for_timeout(400)
    pg.screenshot(path=f"{OUT}/03-friends-mid.png")
    pg.evaluate("document.querySelector('#sheet').scrollTop = 1200")
    pg.wait_for_timeout(400)
    pg.screenshot(path=f"{OUT}/04-friends-end.png")
    info["logs"] = logs
    print(json.dumps(info, ensure_ascii=False, indent=1))
    b.close()
