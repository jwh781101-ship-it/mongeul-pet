#!/usr/bin/env python3
"""몽글펫 v7 — 2행(대각선 위 뒷모습) 교체 패처.

`images` 로 새로 그린 '오른쪽 위 3/4 뒷모습 걷기 4컷' 가로 스트립을 잘라
기존 spr_<pet>.png 의 2행(row 1) 칸에 맞춰 갈아 끼운다.

  · 흰 배경 제거(가장자리 플러드필) + 작은 티끌 제거
  · 4개 덩어리를 x 순으로 정렬 (프레임 순서)
  · 행 목표 몸높이(330)로 정규화 — 다른 행과 키가 맞게
  · 기존 2행 컷의 머리 중심 x / 발바닥 기준선에 정렬 — 셀 안에서 튀지 않게
  · (--flip) 좌우를 뒤집어 '오른쪽 위 보기'로 통일

사용: python3 tools/patch_row1.py cloud bori mong mochi pong byeol
      python3 tools/patch_row1.py --flip lulu hodu
"""
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = '/workspace/downloads/mongeul-v7'
ROW = 1
ROW_H = 330          # build_sheets.py ROW_TARGET_H[1]
PAD = 14


def bg_mask(im, thr=236):
    rgb = np.asarray(im.convert('RGB')).astype(np.int16)
    near = (rgb.min(axis=2) >= thr)
    h, w = near.shape
    seed = np.zeros((h, w), bool)
    seed[0, :] = near[0, :]
    seed[-1, :] = near[-1, :]
    seed[:, 0] = near[:, 0]
    seed[:, -1] = near[:, -1]
    lab, n = ndimage.label(near)
    return np.isin(lab, np.unique(lab[seed]))


def cut_frames(path, expect=4):
    im = Image.open(path).convert('RGBA')
    m = bg_mask(im)
    a = np.asarray(im.split()[3]).copy()
    a[m] = 0
    a[a < 24] = 0
    im.putalpha(Image.fromarray(a, 'L'))
    mask = a > 24
    lab, n = ndimage.label(mask)
    sizes = ndimage.sum(mask, lab, range(1, n + 1))
    big = [i + 1 for i, s in enumerate(sizes) if s >= sizes.max() * 0.04]
    if len(big) != expect:
        raise SystemExit(f'{os.path.basename(path)}: 덩어리 {len(big)}개 ({expect}개 필요)')
    boxes = []
    for k in big:
        ys, xs = np.where(lab == k)
        boxes.append((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    boxes.sort(key=lambda b: b[0])
    return [im.crop(b) for b in boxes]


def cut_rows(path):
    """2행 x 4열 스트립 → [윗줄 4컷(정면 걷기), 아랫줄 4컷(정면 3/4 걷기)]"""
    im = Image.open(path).convert('RGBA')
    m = bg_mask(im)
    a = np.asarray(im.split()[3]).copy()
    a[m] = 0
    a[a < 24] = 0
    im.putalpha(Image.fromarray(a, 'L'))
    mask = a > 24
    lab, n = ndimage.label(mask)
    sizes = ndimage.sum(mask, lab, range(1, n + 1))
    big = [i + 1 for i, s in enumerate(sizes) if s >= sizes.max() * 0.04]
    if len(big) != 8:
        raise SystemExit(f'{os.path.basename(path)}: 덩어리 {len(big)}개 (8개 필요)')
    boxes = []
    for k in big:
        ys, xs = np.where(lab == k)
        boxes.append((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    boxes.sort(key=lambda b: (b[1] + b[3]) / 2)
    top = sorted(boxes[:4], key=lambda b: b[0])
    bot = sorted(boxes[4:], key=lambda b: b[0])
    return [[im.crop(b) for b in top], [im.crop(b) for b in bot]]


def head_cx(im, band=0.18):
    a = np.asarray(im.split()[3])
    h = a.shape[0]
    top = a[: max(2, int(h * band)), :]
    cols = np.where((top > 40).any(axis=0))[0]
    return (cols.min() + cols.max()) / 2.0 if len(cols) else im.width / 2.0


def cell_stats(sheet, cw, ch, row):
    """기존 행 컷의 (머리중심x, 바닥y) 평균."""
    hx, by = [], []
    for c in range(4):
        cell = sheet.crop((c * cw, row * ch, (c + 1) * cw, (row + 1) * ch))
        bb = cell.split()[3].getbbox()
        if not bb:
            continue
        hx.append(head_cx(cell.crop(bb)) + bb[0])
        by.append(bb[3])
    return float(np.mean(hx)), float(np.mean(by))


def patch(pid, flip=False):
    sdir = ROOT
    sheet_path = os.path.join(sdir, f'spr_{pid}.png')
    sheet = Image.open(sheet_path).convert('RGBA')
    cw, ch = sheet.width // 4, sheet.height // 4

    if flip:      # 기존 2행을 그대로 뒤집어 방향만 통일
        for c in range(4):
            cell = sheet.crop((c * cw, ROW * ch, (c + 1) * cw, (ROW + 1) * ch))
            sheet.paste(Image.new('RGBA', cell.size, (0, 0, 0, 0)), (c * cw, ROW * ch))
            sheet.alpha_composite(cell.transpose(Image.FLIP_LEFT_RIGHT), (c * cw, ROW * ch))
        save(sheet, sheet_path)
        print(f'{pid}: flipped row{ROW}')
        return

    gen_path = os.path.join(GEN, f'gen_{pid}_r1.png')
    frames = cut_frames(gen_path)
    ref_hx, ref_by = cell_stats(sheet, cw, ch, ROW)

    hs = sorted(f.height for f in frames)
    sc = ROW_H / float(hs[len(hs) // 2])
    out = []
    for f in frames:
        w = max(1, int(round(f.width * sc)))
        h = max(1, int(round(f.height * sc)))
        g = f.resize((w, h), Image.LANCZOS)
        if flip:
            g = g.transpose(Image.FLIP_LEFT_RIGHT)
        out.append(g)

    # 셀 폭을 넘으면 살짝 줄인다
    maxw = max(g.width for g in out)
    if maxw > cw - 2 * PAD:
        k = (cw - 2 * PAD) / float(maxw)
        out = [g.resize((int(g.width * k), int(g.height * k)), Image.LANCZOS) for g in out]

    canvas = Image.new('RGBA', sheet.size, (0, 0, 0, 0))
    canvas.alpha_composite(sheet)
    for c, g in enumerate(out):
        canvas.paste(Image.new('RGBA', (cw, ch), (0, 0, 0, 0)), (c * cw, ROW * ch))
        x = int(round(c * cw + ref_hx - head_cx(g)))
        y = int(round(ROW * ch + ref_by - g.height))
        x = max(c * cw + 2, min(x, (c + 1) * cw - g.width - 2))
        y = max(ROW * ch + 2, min(y, (ROW + 1) * ch - g.height - 2))
        canvas.alpha_composite(g, (x, y))
    save(canvas, sheet_path)
    dx = []
    for g in out:
        a = np.asarray(g.split()[3]) > 40
        ys, xs = np.where(a)
        y0, y1 = ys.min(), ys.max()
        h = y1 - y0
        hx = xs[(ys < y0 + h * 0.35)].mean()
        tx = xs[(ys > y0 + h * 0.55)].mean()
        dx.append(round(float(hx - tx), 1))
    print(f'{pid}: patched row{ROW} cw={cw} ch={ch} head-torso dx={dx}')


def save(im, path):
    im.quantize(colors=200, method=Image.FASTOCTREE).save(path, optimize=True)


def patch_down(pid):
    """정면 걷기(row 4) + 정면 3/4 걷기(row 5, 오른쪽 아래 보기)를 시트 뒤에 붙인다."""
    sheet_path = os.path.join(ROOT, f'spr_{pid}.png')
    sheet = Image.open(sheet_path).convert('RGBA')
    cw, ch = sheet.width // 4, sheet.height // 4
    rows = sheet.height // ch
    gen_path = os.path.join(GEN, f'gen_{pid}_down.png')
    new_rows = cut_rows(gen_path)
    ref_hx, ref_by = cell_stats(sheet, cw, ch, 0)     # 옆모습 행의 발바닥 기준선

    out_h = max(rows, 6)
    canvas = Image.new('RGBA', (cw * 4, ch * out_h), (0, 0, 0, 0))
    canvas.alpha_composite(sheet)
    for i, frames in enumerate(new_rows):
        row = 4 + i
        hs = sorted(f.height for f in frames)
        sc = ROW_H / float(hs[len(hs) // 2])
        sized = [f.resize((max(1, int(round(f.width * sc))), max(1, int(round(f.height * sc)))), Image.LANCZOS) for f in frames]
        maxw = max(g.width for g in sized)
        if maxw > cw - 2 * PAD:
            k = (cw - 2 * PAD) / float(maxw)
            sized = [g.resize((int(g.width * k), int(g.height * k)), Image.LANCZOS) for g in sized]
        for c, g in enumerate(sized):
            x = int(round(c * cw + cw / 2 - g.width / 2))
            y = int(round(ref_by - g.height))
            x = max(c * cw + 2, min(x, (c + 1) * cw - g.width - 2))
            y = max(row * ch + 2, min(y, (row + 1) * ch - g.height - 2))
            canvas.alpha_composite(g, (x, y))
    save(canvas, sheet_path)
    print(f'{pid}: rows 4·5 추가 (cw={cw} ch={ch} rows {rows}→{out_h})')


if __name__ == '__main__':
    args = sys.argv[1:]
    flip = '--flip' in args
    down = '--down' in args
    ids = [a for a in args if not a.startswith('--')]
    for pid in ids:
        if down:
            patch_down(pid)
        else:
            patch(pid, flip=flip)
