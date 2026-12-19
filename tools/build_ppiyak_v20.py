#!/usr/bin/env python3
"""몽글펫 v20 — 헬로펫(Hello Pet) 병아리 리서치 반영 삐약(ppiyak) 아트 빌드.

1) art_src_v15/ppiyak_sheet.png  (4×4 = 16컷: 0행 옆모습 걷기→ · 1행 3/4 뒷모습↗ · 2행 달리기/점프→ · 3행 정면 대기·애교)
2) art_src_v15/ppiyak_down.png   (2×4 = 8컷: 위 4행 정면 걷기↓ · 아래 5행 정면 3/4 걷기↘)
3) tools/build_new_pets.py ppiyak  → spr_ppiyak.png (4×6) · i5_ppiyak.png · spr.json/spr.js
4) glass_ppiyak.png (1024×1024 RGBA) — 새 병아리 디자인의 유리 부비부비 클로즈업

모두 ppiyak_v20_art.py 의 벡터 드로잉으로 새로 그린다.
사용: python3 tools/build_ppiyak_v20.py [--no-glass]
"""
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import ppiyak_v20_art as A  # noqa: E402

GEN = os.path.join(ROOT, 'art_src_v15')
CW, CH, SS = 392, 414, 3
K_UNIT = 330.0          # body height (unit 1.0) in final cell px
OX, OY = CW / 2, 46.0   # top-center of body in cell px (above tuft room, below heart room)


def cell(draw_fn, cw=CW, ch=CH, ss=SS, ox=OX, oy=OY, k=K_UNIT):
    cv = A.Cv(cw, ch, ss)
    draw_fn(cv, k * ss, ox * ss, oy * ss)
    return cv.finish()


# ------------------------------------------------------------------ frame drawings (rows 0..3)
def r0_side_walk(cv, k, ox, oy):
    """0행: 옆모습 걷기 → (오른쪽을 보고 4프레임 보행)."""
    pass  # placeholder (frames defined below)


SIDE_WALK = [
    # 4프레임 보행: 딛기(앞발 앞) → 지나가기 → 딛기(반대) → 지나가기
    dict(tilt=0.025, dy=0.004, sy=0.985, fx=[(0.175, 1.006), (-0.135, 1.006)], fa=[(0.14, 0.0), (-0.12, 0.0)]),
    dict(tilt=0.000, dy=-0.006, sy=1.020, fx=[(0.065, 0.955), (-0.045, 1.006)], fa=[(0.20, 0.0), (-0.04, 0.0)]),
    dict(tilt=-0.025, dy=0.004, sy=0.985, fx=[(-0.135, 1.006), (0.175, 1.006)], fa=[(-0.12, 0.0), (0.14, 0.0)]),
    dict(tilt=0.000, dy=-0.006, sy=1.020, fx=[(0.030, 1.006), (0.085, 0.955)], fa=[(0.04, 0.0), (-0.20, 0.0)]),
]


def make_side_walk(i):
    d = SIDE_WALK[i]

    def f(cv, k, ox, oy):
        A.chick_side(cv, k, ox, oy, tilt=d['tilt'], dy=d['dy'], sy=d['sy'], feet=(d['fx'], d['fa']))
    return f


# row 1 — 3/4 back view walking up-right
BACK_WALK = [
    dict(tilt=0.035, dy=0.002, feet=[(-0.235, 0.950), (0.175, 1.002)]),
    dict(tilt=0.000, dy=-0.014, feet=[(-0.175, 1.002), (0.165, 1.002)]),
    dict(tilt=-0.035, dy=0.002, feet=[(-0.175, 1.002), (0.230, 0.950)]),
    dict(tilt=0.000, dy=-0.014, feet=[(-0.18, 1.002), (0.168, 1.002)]),
]


def make_back_walk(i):
    d = BACK_WALK[i]

    def f(cv, k, ox, oy):
        A.chick_back(cv, k, ox, oy, tilt=d['tilt'], dy=d['dy'], feet=d['feet'])
    return f


# row 2 — running / jumping side view →
RUN = [
    dict(tilt=0.20, dy=-0.010, sy=1.03, sx=0.985, wing='out', wr=0.0,
         fx=[(0.235, 1.000), (-0.215, 0.985)], fa=[(0.30, 0.0), (-0.26, 0.0)]),
    dict(tilt=0.27, dy=-0.045, sy=1.05, sx=0.97, wing='up', wr=0.0,
         fx=[(0.185, 0.925), (-0.255, 0.918)], fa=[(0.36, 0.0), (-0.30, 0.0)]),
    dict(tilt=0.10, dy=-0.072, sy=1.05, sx=0.98, wing='up', wr=0.10,
         fx=[(0.105, 0.985), (-0.100, 0.982)], fa=[(0.20, 0.0), (-0.16, 0.0)]),
    dict(tilt=0.17, dy=0.008, sy=0.965, sx=1.02, wing='down', wr=0.0,
         fx=[(0.205, 1.008), (-0.150, 1.008)], fa=[(0.28, 0.0), (-0.18, 0.0)]),
]


def make_run(i):
    d = RUN[i]

    def f(cv, k, ox, oy):
        A.chick_side(cv, k, ox, oy, tilt=d['tilt'], dy=d['dy'], sy=d['sy'], sx=d['sx'], wing=d['wing'],
                     wing_raise=d['wr'], feet=(d['fx'], d['fa']), wing_pts=(
                         [(-0.03, 0.52), (-0.01, 0.62), (0.07, 0.67), (0.16, 0.63), (0.22, 0.55)] if d['wing'] == 'down' else None))
    return f


# row 3 — front idle + cute (c0 대기 · c1 애교/삐약 · c2 눈감음(깜빡·잠) · c3 환호+하트)
def r3_idle(cv, k, ox, oy):
    A.chick_front(cv, k, ox, oy)


def r3_cute1(cv, k, ox, oy):
    # 삐약! — 한쪽 날개를 높이 들어 흔들며 입을 벌린 애교 컷
    A.chick_front(cv, k, ox, oy, sy=1.035, dy=-0.012, eyes='open', beak='open',
                  wings=('mid', 'up'), wing_len=0.30, foot_dy=(0.0, -0.012))


def r3_sleep(cv, k, ox, oy):
    # 눈 감음 (깜빡임 + 잘 때)
    A.chick_front(cv, k, ox, oy, sy=0.975, eyes='sleep', beak='closed', foot_dy=(0.0, 0.0))


def r3_cheer(cv, k, ox, oy):
    A.chick_front(cv, k, ox, oy, sy=1.04, dy=-0.016, eyes='happy', beak='open',
                  wings=('up', 'up'), wing_len=0.28, foot_dy=(0.0, -0.014))
    # heart floating top-right (셀 위쪽이 잘리지 않게 안쪽에)
    T = A.make_T(k, ox, oy)
    A.draw_heart(cv, T, 0.43, 0.085, 1.08, rot=0.22)


# ------------------------------------------------------------------ rows 4·5 (down strip)
FRONT_WALK = [
    dict(tilt=-0.075, dx=-0.036, sy=0.985, dy=0.004, fd=[0.0, -0.052], fdx=[0.0, 0.030], fa=[(0.0, 0.0), (-0.46, 0.0)], wings=('low', 'mid')),
    dict(tilt=0.000, dx=0.000, sy=1.045, dy=-0.028, fd=[-0.016, -0.016], fdx=[0.0, 0.0], fa=[(0.05, 0.0), (-0.05, 0.0)], wings=('mid', 'low')),
    dict(tilt=0.075, dx=0.036, sy=0.985, dy=0.004, fd=[-0.052, 0.0], fdx=[-0.030, 0.0], fa=[(0.46, 0.0), (0.0, 0.0)], wings=('mid', 'low')),
    dict(tilt=0.000, dx=0.000, sy=1.045, dy=-0.028, fd=[-0.016, -0.016], fdx=[0.0, 0.0], fa=[(-0.05, 0.0), (0.05, 0.0)], wings=('low', 'mid')),
]


def make_front_walk(i):
    d = FRONT_WALK[i]

    def f(cv, k, ox, oy):
        # foot order in chick_front: (-1 left, +1 right) -> fd/fa index 0 = left foot, 1 = right foot
        A.chick_front(cv, k, ox, oy, tilt=d['tilt'], dx=d['dx'], sy=d['sy'], dy=d['dy'],
                      feet='walk', foot_dy=d['fd'], foot_dx=d['fdx'], foot_ang=d['fa'], wings=d['wings'], wing_len=0.20,
                      beak='closed', eyes='open')
    return f


FRONT345_WALK = [
    dict(tilt=0.050, dx=0.020, sy=0.985, dy=0.004, fd=[0.0, -0.052], fdx=[0.0, 0.030], fa=[(0.0, 0.0), (-0.46, 0.0)], wings=('low', 'mid')),
    dict(tilt=0.036, dx=0.020, sy=1.040, dy=-0.026, fd=[-0.018, -0.018], fdx=[0.0, 0.0], fa=[(0.04, 0.0), (-0.04, 0.0)], wings=('mid', 'mid')),
    dict(tilt=0.050, dx=0.020, sy=0.985, dy=0.004, fd=[-0.052, 0.0], fdx=[-0.030, 0.0], fa=[(0.46, 0.0), (0.0, 0.0)], wings=('mid', 'low')),
    dict(tilt=0.036, dx=0.020, sy=1.040, dy=-0.026, fd=[-0.018, -0.018], fdx=[0.0, 0.0], fa=[(-0.04, 0.0), (0.04, 0.0)], wings=('low', 'mid')),
]


def make_345_walk(i):
    d = FRONT345_WALK[i]

    def f(cv, k, ox, oy):
        A.chick_front(cv, k, ox, oy, tilt=d['tilt'], dx=d['dx'], sy=d['sy'], dy=d['dy'],
                      feet='walk', foot_dy=d['fd'], foot_dx=d['fdx'], foot_ang=d['fa'], wings=d['wings'], wing_len=0.20,
                      head_dx=0.072, beak_x=0.0, tail=True, shade=True)
    return f


# ------------------------------------------------------------------ glass nuzzle close-up (1024×1024)
def build_glass(out_path, size=1024):
    """유리 부비부비: 화면 가득 다가온 새 병아리 얼굴 + 양 날개를 유리에 콕."""
    from PIL import ImageDraw
    ss = 2
    S = size * ss
    cv = A.Cv(size, size, ss)
    k = S * 0.84                      # 1 unit = 84% of canvas -> 큼직한 클로즈업
    ox, oy = S * 0.50, S * 0.20
    T = A.make_T(k, ox, oy)
    # wings raised & leaning on the glass (body 양옆으로 또렷하게 보이게)
    for side in (-1, 1):
        A.wing_shape(cv, T, (side * 0.38, 0.60), (side * 0.475, 0.365), 0.20, 0.16, 0.028 * k, feathers=True)
    # body + tuft + face
    A.draw_tuft_body(cv, T, A.FRONT_BODY, 0.028 * k, shade=True)
    A.draw_eye(cv, T, -0.150, 0.335, 0.054)
    A.draw_eye(cv, T, 0.150, 0.335, 0.054)
    A.draw_beak(cv, T, 0.0, 0.435, 1.40, 'open', 0.016 * k)
    img = cv.finish(ss)               # RGBA (alpha = painted coverage)
    # glass shine arcs + soft steam
    shine = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(shine)
    d.arc([size * 0.12, size * 0.08, size * 0.88, size * 0.84], start=203, end=252, fill=(255, 255, 255, 150), width=int(size * 0.020))
    d.arc([size * 0.19, size * 0.15, size * 0.81, size * 0.77], start=266, end=288, fill=(255, 255, 255, 120), width=int(size * 0.011))
    for cx, cy, rx, ry, al in ((0.24, 0.72, 0.085, 0.058, 92), (0.765, 0.69, 0.075, 0.052, 82)):
        st = Image.new('L', (size, size), 0)
        ImageDraw.Draw(st).ellipse([size * (cx - rx), size * (cy - ry), size * (cx + rx), size * (cy + ry)], fill=al)
        st = st.filter(ImageFilter.GaussianBlur(size * 0.018))
        sh = Image.new('RGBA', (size, size), (255, 255, 255, 0))
        sh.putalpha(st)
        shine = Image.alpha_composite(shine, sh)
    img = Image.alpha_composite(img, shine)
    # trim to opaque body bbox bottom-aligned (object-fit contain uses full square; keep 1024 square)
    img.save(out_path, optimize=True)
    return out_path


def main():
    os.makedirs(GEN, exist_ok=True)
    # ---- 4×4 sheet
    sheet = Image.new('RGB', (CW * 4, CH * 4), (255, 255, 255))
    fns = [make_side_walk(i) for i in range(4)] + [make_back_walk(i) for i in range(4)] + \
          [make_run(i) for i in range(4)] + [r3_idle, r3_cute1, r3_sleep, r3_cheer]
    for i, fn in enumerate(fns):
        t = cell(fn)
        r, c = i // 4, i % 4
        sheet.paste(t, (c * CW, r * CH), t)
    sheet.save(os.path.join(GEN, 'ppiyak_sheet.png'), optimize=True)

    # ---- 2×4 down strip
    down = Image.new('RGB', (CW * 4, CH * 2), (255, 255, 255))
    fns2 = [make_front_walk(i) for i in range(4)] + [make_345_walk(i) for i in range(4)]
    for i, fn in enumerate(fns2):
        t = cell(fn)
        r, c = i // 4, i % 4
        down.paste(t, (c * CW, r * CH), t)
    down.save(os.path.join(GEN, 'ppiyak_down.png'), optimize=True)

    # preview copy
    prev = Image.new('RGB', (sheet.width, sheet.height + down.height), (255, 255, 255))
    prev.paste(sheet, (0, 0)); prev.paste(down, (0, sheet.height))
    prev.save('/workspace/tmp/mongeul-v20/v20_sheet_light.png')

    # ---- build spr_ppiyak.png / i5_ppiyak.png / spr.json / spr.js
    print('building spr_ppiyak ...')
    subprocess.run([sys.executable, os.path.join(HERE, 'build_new_pets.py'), 'ppiyak'], check=True, cwd=ROOT)

    if '--no-glass' not in sys.argv:
        build_glass(os.path.join(ROOT, 'glass_ppiyak.png'))
        print('glass_ppiyak.png saved')


if __name__ == '__main__':
    main()
