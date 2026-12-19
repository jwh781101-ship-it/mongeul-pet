#!/usr/bin/env python3
"""몽글펫 v15 — 신규 3종(골디·폴디·삐약) 24컷(4열×6행) 스프라이트 빌더.

art_src_v15/<pet>_sheet.png  (4×4 = 16컷: 측면 걷기·뒷모습·달리기·정면 앉기/애교)
art_src_v15/<pet>_down.png   (2×4 = 8컷: 정면 걷기 4컷 + 정면 3/4 걷기 4컷)

build_sheets.py 와 같은 방식으로 흰 배경을 지우고 행/열을 정렬해
  · spr_<pet>.png  4열×6행(24컷) 투명 시트
  · i5_<pet>.png   친구들 카드용 정면 앉기 정지컷
  · spr.json / spr.js 메타데이터 갱신(기존 9종 유지)

사용: python3 tools/build_new_pets.py [pet ...]
"""
import json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.path.join(ROOT, 'art_src_v15')
OUT = ROOT

ROW_TARGET_H = [330, 330, 300, 350]
BODY_H = 330
PAD = 14
NEW_IDS = ['goldi', 'foldi', 'ppiyak']
# 달리기(2행)가 왼쪽을 보고 그려진 펫은 좌우 반전
ROW2_FLIP = {}
# v17: 원본 생성 시트에서 일부 컷만 반대 방향을 보고 그려진 경우의 프레임별 좌우 반전 (row, col)
#   폴디(foldi) 원본 4x4 시트: 0행(옆모습 걷기) 3·4번째 컷이 왼쪽을 보고 있고,
#   1행(뒷모습 3/4) 4번째 컷이 왼쪽을 보고 있다 → 보행 프레임이 좌우로 번갈아 보이던 원인
FRAME_FLIP = {'foldi': [(1, 2), (1, 3), (2, 2), (2, 3)],
              'angora': [(1, 0), (1, 3), (2, 3)],
              'ragdoll': [(1, 3)]}


def bg_mask(im, thr=236):
    rgb = np.asarray(im.convert('RGB')).astype(np.int16)
    near = (rgb.min(axis=2) >= thr)
    h, w = near.shape
    seed = np.zeros((h, w), bool)
    seed[0, :] = near[0, :]; seed[-1, :] = near[-1, :]
    seed[:, 0] = near[:, 0]; seed[:, -1] = near[:, -1]
    lab, n = ndimage.label(near)
    keep = np.unique(lab[seed]); keep = keep[keep > 0]
    return np.isin(lab, keep)


def cutout(path):
    im = Image.open(path).convert('RGBA')
    m = bg_mask(im)
    a = np.asarray(im.split()[3]).copy()
    a[m] = 0
    dil = ndimage.binary_dilation(m, iterations=2)
    edge = dil & ~m
    rgb = np.asarray(im.convert('RGB')).astype(np.int16)
    pale = edge & (rgb.min(axis=2) > 226)
    a[pale] = (a[pale] * 0.45).astype(np.uint8)
    a[a < 24] = 0
    mask = a > 24
    lab, n = ndimage.label(mask)
    sizes = ndimage.sum(mask, lab, range(1, n + 1))
    big = [i + 1 for i, s in enumerate(sizes) if s >= sizes.max() * 0.02]
    im.putalpha(Image.fromarray(a, 'L'))
    raw = []
    for k in big:
        ys, xs = np.where(lab == k)
        raw.append(((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1), float(sizes[k - 1])))
    # v18: 몸에서 떨어진 작은 장식(하트·움직임 표시 등, 몸 면적의 25% 미만)은 가장 가까운 몸 덩어리의 박스에 합친다.
    main = [b for b, s in raw if s >= sizes.max() * 0.25]
    acc = [b for b, s in raw if s < sizes.max() * 0.25]
    merged = [list(b) for b in main]
    for b in acc:
        cx, cy = (b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0
        j = min(range(len(merged)), key=lambda m: ((merged[m][0] + merged[m][2]) / 2.0 - cx) ** 2 + ((merged[m][1] + merged[m][3]) / 2.0 - cy) ** 2)
        merged[j] = [min(merged[j][0], b[0]), min(merged[j][1], b[1]), max(merged[j][2], b[2]), max(merged[j][3], b[3])]
    boxes = [tuple(b) for b in merged]
    return im, boxes


def cut16(path):
    im, boxes = cutout(path)
    if len(boxes) != 16:
        raise SystemExit(f'{os.path.basename(path)}: 덩어리 {len(boxes)}개 (16개 필요)')
    cy = np.array([(b[1] + b[3]) / 2 for b in boxes])
    order = np.argsort(cy)
    gaps = [(cy[order[i + 1]] - cy[order[i]], i) for i in range(15)]
    cuts = sorted(i for _, i in sorted(gaps, reverse=True)[:3])
    rows, prev, groups = [], 0, []
    for c in cuts + [15]:
        groups.append(list(order[prev:c + 1])); prev = c + 1
    for g in groups:
        r = sorted(g, key=lambda i: boxes[i][0])
        if len(r) != 4:
            raise SystemExit(f'{os.path.basename(path)}: 행 구성 {[len(x) for x in groups]}')
        rows += r
    return [im.crop(boxes[i]) for i in rows]


def cut_rows(path):
    im, boxes = cutout(path)
    if len(boxes) != 8:
        raise SystemExit(f'{os.path.basename(path)}: 덩어리 {len(boxes)}개 (8개 필요)')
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


def build(pid):
    frames = cut16(os.path.join(GEN, f'{pid}_sheet.png'))
    if ROW2_FLIP.get(pid):
        for c in range(4):
            frames[8 + c] = frames[8 + c].transpose(Image.FLIP_LEFT_RIGHT)
    for (r, c) in FRAME_FLIP.get(pid, []):
        frames[r * 4 + c] = frames[r * 4 + c].transpose(Image.FLIP_LEFT_RIGHT)

    scales = []
    for r in range(4):
        hs = sorted(frames[r * 4 + c].height for c in range(4))
        scales.append(ROW_TARGET_H[r] / float(hs[len(hs) // 2]))
    sized, anchors = [], []
    for i, im in enumerate(frames):
        s = scales[i // 4]
        im2 = im.resize((max(1, int(round(im.width * s))), max(1, int(round(im.height * s)))), Image.LANCZOS)
        sized.append(im2); anchors.append(head_cx(im2))

    left = max(anchors) + PAD
    right = max(im.width - hx for im, hx in zip(sized, anchors)) + PAD
    cw = int(round(left + right))
    pad_top = max(18, int(round(PAD * 1.6)))
    ch = int(max(im.height for im in sized) + pad_top + PAD)
    if cw % 2: cw += 1
    if ch % 2: ch += 1

    sheet = Image.new('RGBA', (cw * 4, ch * 6), (0, 0, 0, 0))
    stats = []
    for i, (im, hx) in enumerate(zip(sized, anchors)):
        r, c = i // 4, i % 4
        x = int(round(left - hx)); y = int(round(ch - PAD - im.height))
        assert x >= 0 and y >= 0 and x + im.width <= cw and y + im.height <= ch, (pid, i, x, y, im.size, cw, ch)
        sheet.alpha_composite(im, (c * cw + x, r * ch + y))
        stats.append([x, y, im.width, im.height])

    # ---- 아래 걷기 2행(4: 정면, 5: 정면 3/4) ----
    down = cut_rows(os.path.join(GEN, f'{pid}_down.png'))
    ref_hx, ref_by = None, max(stats[0][1] + stats[0][3], stats[1][1] + stats[1][3], stats[2][1] + stats[2][3], stats[3][1] + stats[3][3])
    ref_hx = float(np.mean([s[0] + s[2] / 2.0 for s in stats[0:4]]))
    for i, fr in enumerate(down):
        row = 4 + i
        hs = sorted(f.height for f in fr)
        sc = ROW_TARGET_H[0] / float(hs[len(hs) // 2])
        sg = [f.resize((max(1, int(round(f.width * sc))), max(1, int(round(f.height * sc)))), Image.LANCZOS) for f in fr]
        maxw = max(g.width for g in sg)
        if maxw > cw - 2 * PAD:
            k = (cw - 2 * PAD) / float(maxw)
            sg = [g.resize((int(g.width * k), int(g.height * k)), Image.LANCZOS) for g in sg]
        for c, g in enumerate(sg):
            x = int(round(c * cw + cw / 2 - g.width / 2))
            y = int(round(row * ch + ref_by - g.height))
            x = max(c * cw + 2, min(x, (c + 1) * cw - g.width - 2))
            y = max(row * ch + 2, min(y, (row + 1) * ch - g.height - 2))
            sheet.alpha_composite(g, (x, y))

    sheet.quantize(colors=200, method=Image.FASTOCTREE).save(os.path.join(OUT, f'spr_{pid}.png'), optimize=True)

    front = sheet.crop((0, 3 * ch, cw, 4 * ch))
    bb = front.split()[3].getbbox()
    still = front.crop(bb)
    still.resize((int(still.width * 0.62), int(still.height * 0.62)), Image.LANCZOS).save(
        os.path.join(OUT, f'i5_{pid}.png'), optimize=True)

    fx, fy, fw, fh = stats[12]
    return {
        'cw': cw, 'ch': ch, 'bh': BODY_H,
        'sheet': f'spr_{pid}.png',
        'acc': [round((fx + fw / 2.0) / cw, 4), round(fy / ch, 4)],
        'run': 1,
        'k': 'v5',
    }


def main():
    ids = [a for a in sys.argv[1:] if not a.startswith('-')] or NEW_IDS
    meta = json.load(open(os.path.join(OUT, 'spr.json'), encoding='utf-8'))
    for pid in ids:
        meta[pid] = build(pid)
        print(pid, meta[pid]['cw'], 'x', meta[pid]['ch'], os.path.getsize(os.path.join(OUT, f'spr_{pid}.png')) // 1024, 'KB')
    with open(os.path.join(OUT, 'spr.json'), 'w') as f:
        json.dump(meta, f, indent=1)
    with open(os.path.join(OUT, 'spr.js'), 'w') as f:
        f.write('/* generated by tools/build_sheets.py */\nconst SPR=' + json.dumps(meta, separators=(',', ':')) + ';\n')


if __name__ == '__main__':
    main()
