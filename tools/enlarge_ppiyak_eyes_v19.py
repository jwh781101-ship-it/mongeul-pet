#!/usr/bin/env python3
"""몽글펫 v19 — 삐약(ppiyak) 눈 약 2배 확대.

v18의 깔끔한 2D 병아리 시트(spr_ppiyak.png)를 유지한 채, 각 컷의 까만 점눈을
자동 검출해 약 2배 크기의 매끈한 타원 눈(+ 아주 작은 반짝 하이라이트)으로 다시 그린다.
감은 눈(웃는 눈·자는 눈) 컷은 건드리지 않는다.

사용: python3 tools/enlarge_ppiyak_eyes_v19.py [factor]
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHEET = os.path.join(ROOT, 'spr_ppiyak.png')
THUMB = os.path.join(ROOT, 'i5_ppiyak.png')
CW, CH = 392, 414
EYE_COLOR = (92, 68, 30)
SS = 8  # supersampling


def find_eyes(cell):
    rgb = cell[:, :, :3].astype(int)
    al = cell[:, :, 3]
    R, G, B = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    dark = (R < 150) & (G < 125) & (B < 95) & (al > 128)
    lab, n = ndimage.label(dark)
    eyes = []
    for k in range(1, n + 1):
        ys, xs = np.where(lab == k)
        area = len(xs)
        if not (100 <= area <= 500):
            continue
        w = xs.max() - xs.min() + 1
        h = ys.max() - ys.min() + 1
        fill = area / float(w * h)
        if 11 <= w <= 26 and 12 <= h <= 28 and fill > 0.62:
            eyes.append((float(xs.mean()), float(ys.mean()), w / 2.0, h / 2.0))
    return eyes


# 검출이 몸 외곽선과 붙어 한쪽만 잡힌 컷의 보완값 (r, c) -> [(cx, cy, rx, ry)]
MANUAL_EXTRA = {}


def draw_eye(arr, cx, cy, rx, ry, factor):
    h, w = arr.shape[:2]
    nrx, nry = rx * factor, ry * factor
    x0 = int(max(0, np.floor(cx - max(nrx, rx) - 10)))
    x1 = int(min(w, np.ceil(cx + max(nrx, rx) + 10)))
    y0 = int(max(0, np.floor(cy - max(nry, ry) - 10)))
    y1 = int(min(h, np.ceil(cy + max(nry, ry) + 10)))
    patch = arr[y0:y1, x0:x1].astype(np.float32)
    ph, pw = patch.shape[:2]
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float32)
    lx, ly = cx - x0, cy - y0

    # 1) 기존 점눈 주변의 몸 색(노랑)을 고리에서 중앙값으로 뽑는다
    d_old = ((xx - lx) / (rx + 2.0)) ** 2 + ((yy - ly) / (ry + 2.0)) ** 2
    d_ring = ((xx - lx) / (rx + 9.0)) ** 2 + ((yy - ly) / (ry + 9.0)) ** 2
    ring = (d_ring <= 1.0) & (d_old > 1.0)
    cols = patch[ring][:, :3]
    bg = np.median(cols, axis=0)

    # 2) 기존 점눈을 몸 색으로 지운다 (가장자리 안티앨리어싱)
    erase_a = np.clip((1.0 - np.sqrt(d_old)) * (rx + 2.0) / 1.2 + 0.5, 0, 1)
    patch[:, :, :3] = patch[:, :, :3] * (1 - erase_a[..., None]) + bg[None, None, :] * erase_a[..., None]

    # 3) 새 큰 눈 + 작은 하이라이트를 슈퍼샘플링으로 그린다
    S = SS
    layer = Image.new('RGBA', (pw * S, ph * S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(layer)
    ex0, ey0 = (lx - nrx) * S, (ly - nry) * S
    ex1, ey1 = (lx + nrx) * S, (ly + nry) * S
    dr.ellipse([ex0, ey0, ex1, ey1], fill=EYE_COLOR + (255,))
    # 아주 작은 반짝 하이라이트 (왼쪽 위)
    hr = max(nrx, nry) * 0.24
    hx, hy = lx - nrx * 0.32, ly - nry * 0.34
    dr.ellipse([(hx - hr) * S, (hy - hr) * S, (hx + hr) * S, (hy + hr) * S], fill=(255, 250, 232, 235))
    layer = layer.resize((pw, ph), Image.LANCZOS)
    la = np.asarray(layer).astype(np.float32)
    a = la[:, :, 3:4] / 255.0
    patch[:, :, :3] = patch[:, :, :3] * (1 - a) + la[:, :, :3] * a
    patch[:, :, 3] = np.maximum(patch[:, :, 3], la[:, :, 3] * np.where(la[:, :, 3] > 0, 1, 0))
    arr[y0:y1, x0:x1] = np.clip(patch, 0, 255).astype(np.uint8)
    return arr


def main():
    factor = float(sys.argv[1]) if len(sys.argv) > 1 else 2.0
    im = Image.open(SHEET).convert('RGBA')
    arr = np.asarray(im).astype(np.uint8).copy()
    report = []
    for r in range(6):
        for c in range(4):
            cell = arr[r * CH:(r + 1) * CH, c * CW:(c + 1) * CW]
            eyes = find_eyes(cell)
            eyes += MANUAL_EXTRA.get((r, c), [])
            for (cx, cy, rx, ry) in eyes:
                draw_eye(cell, cx, cy, rx, ry, factor)
            arr[r * CH:(r + 1) * CH, c * CW:(c + 1) * CW] = cell
            if eyes:
                report.append((r, c, [(round(e[0], 1), round(e[1], 1), round(e[2], 1), round(e[3], 1)) for e in eyes]))
    out = Image.fromarray(arr, 'RGBA')
    out.quantize(colors=200, method=Image.FASTOCTREE).save(SHEET, optimize=True)

    # 썸네일: build_new_pets.py 와 같은 방식(3행 col0 정면 대기 컷, bbox, 62%)
    front = out.crop((0, 3 * CH, CW, 4 * CH))
    bb = front.split()[3].getbbox()
    still = front.crop(bb)
    still.resize((int(still.width * 0.62), int(still.height * 0.62)), Image.LANCZOS).save(THUMB, optimize=True)

    for r, c, es in report:
        print(f'row{r} col{c}:', len(es), 'eyes', es)
    print('thumb', Image.open(THUMB).size)


if __name__ == '__main__':
    main()
