#!/usr/bin/env python3
"""몽글펫 v5 — 4x4 (16컷) 스프라이트 시트 빌더.

art_src_v5/<pet>_sheet.png (또는 cheese_sheet_src.jpg) 에서 16컷을 잘라
  · 흰 배경 제거(테두리 플러드필) + 고립된 티끌 제거
  · 16개 캐릭터 덩어리를 찾아 4행 x 4열로 묶음 (셀 경계를 넘어 그려진 컷도 안 잘리게)
  · 행(동작)별로 캐릭터 몸 크기 정규화 (같은 펫이 자세마다 커졌다 작아지지 않게)
  · 머리 중심 x / 발바닥 기준선에 맞춰 균일 셀에 정렬
  · spr_<pet>.png (4열 x 4행 단일 시트) + spr.js + 카드용 i5_<pet>.png 생성
"""
import json, os
from collections import deque

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art_src_v5')
OUT = ROOT

# 행 순서: 0 측면 걷기(오른쪽 보기) / 1 뒷모습 걷기 / 2 점프·달리기 / 3 정면 앉기
ROW_TARGET_H = [330, 330, 300, 350]   # 행별 목표 몸높이(px)
BODY_H = 330                          # 기준(측면) 몸높이 → JS 표시 배율 계산용
PAD = 14                              # 셀 여백
PET_IDS = ['cloud', 'cheese', 'bori', 'mong', 'mochi', 'pong', 'lulu', 'hodu', 'byeol']
CHEESE_SRC = os.path.join(SRC, 'cheese_sheet_src.jpg')
# 2행(점프·달리기)이 왼쪽을 보고 그려진 펫은 미리 좌우 반전해 모든 행이 오른쪽 보기가 되게 한다.
# hodu 는 2행 안에서 좌우가 섞여 있어 달리기 사이클로 쓰지 않는다(런타임에서 0행으로 대체).
ROW2_FLIP = {'bori': True, 'lulu': True}
ROW2_MIXED = {'hodu'}


def bg_mask(im, thr=236):
    """가장자리에서 번지는 '거의 흰색' 영역."""
    rgb = np.asarray(im.convert('RGB')).astype(np.int16)
    near = (rgb.min(axis=2) >= thr)
    h, w = near.shape
    seed = np.zeros((h, w), bool)
    seed[0, :] = near[0, :]
    seed[-1, :] = near[-1, :]
    seed[:, 0] = near[:, 0]
    seed[:, -1] = near[:, -1]
    lab, n = ndimage.label(near)
    keep = np.unique(lab[seed])
    keep = keep[keep > 0]
    return np.isin(lab, keep)


def cutout(path):
    """시트 전체에서 배경을 지우고 16개 캐릭터 컷(bbox)을 행/열 순서로 돌려준다."""
    im = Image.open(path).convert('RGBA')
    m = bg_mask(im)
    a = np.asarray(im.split()[3]).copy()
    a[m] = 0
    # 실루엣 가장자리에 남은 흰 테두리 살짝 지우기
    dil = ndimage.binary_dilation(m, iterations=2)
    edge = dil & ~m
    rgb = np.asarray(im.convert('RGB')).astype(np.int16)
    pale = edge & (rgb.min(axis=2) > 226)
    a[pale] = (a[pale] * 0.45).astype(np.uint8)
    a[a < 24] = 0

    mask = a > 24
    lab, n = ndimage.label(mask)
    sizes = ndimage.sum(mask, lab, range(1, n + 1))
    # 큰 덩어리만 캐릭터로 인정 (반짝이·티끌 제거)
    big = [i + 1 for i, s in enumerate(sizes) if s >= sizes.max() * 0.02]
    im.putalpha(Image.fromarray(a, 'L'))

    boxes = []
    for k in big:
        ys, xs = np.where(lab == k)
        boxes.append((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    if len(boxes) != 16:
        raise SystemExit(f'{os.path.basename(path)}: 캐릭터 덩어리 {len(boxes)}개 (16개 필요)')

    # y 중심으로 4행 묶기: 가장 큰 간격 3곳에서 자른다
    cy = np.array([(b[1] + b[3]) / 2 for b in boxes])
    order = np.argsort(cy)
    gaps = [(cy[order[i + 1]] - cy[order[i]], i) for i in range(15)]
    cuts = sorted(i for _, i in sorted(gaps, reverse=True)[:3])
    rows, prev = [], 0
    for c in cuts + [15]:
        rows.append(list(order[prev:c + 1]))
        prev = c + 1
    rows = [sorted(r, key=lambda i: boxes[i][0]) for r in rows]
    if any(len(r) != 4 for r in rows):
        raise SystemExit(f'{os.path.basename(path)}: 행 구성 {[len(r) for r in rows]}')

    out = []
    for r in rows:
        for i in r:
            b = boxes[i]
            out.append(im.crop(b))
    return out


def head_cx(im, band=0.18):
    """상단 밴드 불투명 픽셀의 가로 중심 (머리 위치)."""
    a = np.asarray(im.split()[3])
    h = a.shape[0]
    top = a[: max(2, int(h * band)), :]
    cols = np.where((top > 40).any(axis=0))[0]
    return (cols.min() + cols.max()) / 2.0 if len(cols) else im.width / 2.0


def build_pet(pid, path):
    frames = cutout(path)
    if ROW2_FLIP.get(pid):
        for c in range(4):
            frames[8 + c] = frames[8 + c].transpose(Image.FLIP_LEFT_RIGHT)

    # 행별 크기 정규화 계수
    scales = []
    for r in range(4):
        hs = sorted(frames[r * 4 + c].height for c in range(4))
        med = hs[len(hs) // 2]
        scales.append(ROW_TARGET_H[r] / float(med))

    sized, anchors = [], []
    for i, im in enumerate(frames):
        s = scales[i // 4]
        w = max(1, int(round(im.width * s)))
        h = max(1, int(round(im.height * s)))
        im2 = im.resize((w, h), Image.LANCZOS)
        sized.append(im2)
        anchors.append(head_cx(im2))

    left = max(anchors) + PAD
    right = max(im.width - hx for im, hx in zip(sized, anchors)) + PAD
    cw = int(round(left + right))
    pad_top = max(18, int(round(PAD * 1.6)))
    ch = int(max(im.height for im in sized) + pad_top + PAD)
    if cw % 2:
        cw += 1
    if ch % 2:
        ch += 1

    sheet = Image.new('RGBA', (cw * 4, ch * 4), (0, 0, 0, 0))
    stats = []
    for i, (im, hx) in enumerate(zip(sized, anchors)):
        r, c = i // 4, i % 4
        x = int(round(left - hx))
        y = int(round(ch - PAD - im.height))
        assert x >= 0 and y >= 0 and x + im.width <= cw and y + im.height <= ch, (pid, i, x, y, im.size, cw, ch)
        sheet.alpha_composite(im, (c * cw + x, r * ch + y))
        stats.append([int(x), int(y), im.width, im.height])

    # 휴대폰 전송량을 위해 200색 팔레트 PNG로 저장 (표시 크기에서 육안 차이 없음)
    sheet.quantize(colors=200, method=Image.FASTOCTREE).save(os.path.join(OUT, f'spr_{pid}.png'), optimize=True)

    # 카드/게임용 정지컷 (정면 앉기 첫 컷)
    front = sheet.crop((0, 3 * ch, cw, 4 * ch))
    bb = front.split()[3].getbbox()
    still = front.crop(bb)
    still.resize((int(still.width * 0.62), int(still.height * 0.62)), Image.LANCZOS).save(
        os.path.join(OUT, f'i5_{pid}.png'), optimize=True)

    # 액세서리(🎀/👑) 기준점: 정면 첫 컷 머리 위
    fx, fy, fw, fh = stats[12]
    return {
        'cw': cw, 'ch': ch, 'bh': BODY_H,
        'sheet': f'spr_{pid}.png',
        'acc': [round((fx + fw / 2.0) / cw, 4), round(fy / ch, 4)],
        'run': 0 if pid in ROW2_MIXED else 1,
        'k': 'v5',
    }


def main():
    meta = {}
    for pid in PET_IDS:
        path = CHEESE_SRC if pid == 'cheese' else os.path.join(SRC, f'{pid}_sheet.png')
        meta[pid] = build_pet(pid, path)
        print(pid, meta[pid]['cw'], 'x', meta[pid]['ch'], os.path.getsize(os.path.join(OUT, f'spr_{pid}.png')) // 1024, 'KB')
    with open(os.path.join(OUT, 'spr.json'), 'w') as f:
        json.dump(meta, f, indent=1)
    with open(os.path.join(OUT, 'spr.js'), 'w') as f:
        f.write('/* generated by tools/build_sheets.py */\nconst SPR=' + json.dumps(meta, separators=(',', ':')) + ';\n')


if __name__ == '__main__':
    main()
