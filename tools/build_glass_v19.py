#!/usr/bin/env python3
"""몽글펫 v19 — 유리 부비부비(glass nuzzle) 클로즈업 PNG 빌더.

tmp raw: tmp/mongeul-v19/glass/raw_<id>.png (1024x1024, 흰 배경, 아래쪽에서 얼굴 들이민 구도)
출력 : glass_<id>.png (1024x1024 RGBA, 투명 배경)

아래 가장자리에 캐릭터 몸이 닿아 있으므로 배경 지우기는 위·왼쪽·오른쪽 테두리에서만
플러드필한다(아래 테두리에서 흰 털이 배경으로 새어 나가지 않게).
"""
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDS = ['cloud', 'cheese', 'bori', 'mong', 'mochi', 'pong', 'lulu', 'hodu', 'byeol', 'goldi', 'foldi', 'ppiyak']


def cutout(path):
    im = Image.open(path).convert('RGBA')
    arr = np.asarray(im)
    rgb = arr[:, :, :3].astype(np.int16)
    mn = rgb.min(axis=2)
    mx = rgb.max(axis=2)
    near = (mn >= 242) & ((mx - mn) <= 14)
    h, w = near.shape
    seed = np.zeros((h, w), bool)
    seed[0, :] = near[0, :]
    seed[:, 0] = near[:, 0]
    seed[:, -1] = near[:, -1]
    lab, n = ndimage.label(near)
    keep = np.unique(lab[seed])
    keep = keep[keep > 0]
    mask = np.isin(lab, keep)
    a = arr[:, :, 3].copy()
    a[mask] = 0
    edge = ndimage.binary_dilation(mask, iterations=2) & ~mask
    pale = edge & (mn > 225)
    a[pale] = (a[pale].astype(np.float32) * 0.5).astype(np.uint8)
    a[a < 20] = 0
    out = arr.copy()
    out[:, :, 3] = a
    return Image.fromarray(out, 'RGBA'), int(mask.sum())


def main():
    raw_dir = sys.argv[1] if len(sys.argv) > 1 else '/workspace/tmp/mongeul-v19/glass'
    for pid in IDS:
        src = os.path.join(raw_dir, f'raw_{pid}.png')
        if not os.path.exists(src):
            print('missing', src)
            continue
        im, cleared = cutout(src)
        q = im.quantize(colors=160, method=Image.FASTOCTREE)
        dst = os.path.join(ROOT, f'glass_{pid}.png')
        q.save(dst, optimize=True)
        print(pid, im.size, 'bg px', cleared, os.path.getsize(dst) // 1024, 'KB')


if __name__ == '__main__':
    main()
