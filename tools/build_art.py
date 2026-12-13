#!/usr/bin/env python3
"""Slice generated 2x2 pose sheets and 3x2 walk strips into transparent,
trimmed, consistently scaled PNGs for the mongeul-pet app, and emit art.json."""
import json, os
from collections import deque
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art_src')
OUT = ROOT
REF_H = 420.0  # normalized height of the sitting "happy" pose


def remove_white(im, tol=34):
    """Flood-fill the flat studio background from every border pixel."""
    im = im.convert('RGBA')
    rgb = im.convert('RGB')
    w, h = rgb.size
    px = rgb.load()
    mask = Image.new('L', (w, h), 0)
    dm = mask.load()
    q = deque()
    # background is sampled from the border (often warm cream, not pure white)
    border = [px[x, y] for x in range(w) for y in (0, h - 1)] + [px[x, y] for y in range(h) for x in (0, w - 1)]
    br = sum(c[0] for c in border) / len(border)
    bgc = (sum(c[1] for c in border) / len(border), sum(c[2] for c in border) / len(border))
    bgg = sum(c[1] for c in border) / len(border)
    bgb = sum(c[2] for c in border) / len(border)
    br, bgg, bgb = int(br), int(bgg), int(bgb)

    def bg(x, y):
        r, g, b = px[x, y]
        if r >= 240 and g >= 240 and b >= 240:
            return True
        return abs(r - br) <= tol and abs(g - bgg) <= tol and abs(b - bgb) <= tol

    for x in range(w):
        for y in (0, h - 1):
            if bg(x, y) and not dm[x, y]:
                dm[x, y] = 1; q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if bg(x, y) and not dm[x, y]:
                dm[x, y] = 1; q.append((x, y))
    while q:
        x, y = q.popleft()
        for nx, ny in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
            if 0 <= nx < w and 0 <= ny < h and not dm[nx, ny] and bg(nx, ny):
                dm[nx, ny] = 1; q.append((nx, ny))
    alpha = im.split()[3]
    ap = alpha.load()
    for y in range(h):
        for x in range(w):
            if dm[x, y]:
                ap[x, y] = 0
    im.putalpha(alpha)
    # soften the 1px white fringe left on the silhouette edge
    for y in range(h):
        for x in range(w):
            if dm[x, y]:
                continue
            near = False
            for nx, ny in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
                if 0 <= nx < w and 0 <= ny < h and dm[nx, ny]:
                    near = True; break
            if near:
                r, g, b, aa = im.getpixel((x, y))
                if min(r, g, b) > 232:
                    im.putpixel((x, y), (r, g, b, int(aa * 0.45)))
    return im


def trim(im):
    bb = im.split()[3].getbbox()
    return im.crop(bb) if bb else im


def keep_main(im, frac=0.06):
    """Drop detached specks (stray lines, zzz, confetti) from a cut-out."""
    import numpy as np
    from scipy import ndimage
    a = np.array(im.split()[3])
    mask = a > 24
    lab, n = ndimage.label(mask)
    if n <= 1:
        return trim(im)
    sizes = ndimage.sum(mask, lab, range(1, n + 1))
    keep = sizes >= sizes.max() * frac
    out = np.where(keep[lab - 1] & mask, a, 0).astype('uint8')
    im.putalpha(Image.fromarray(out, 'L'))
    return trim(im)


def head_anchor(im, scale):
    """Center x of the opaque pixels in the top 12% band, in output pixels."""
    a = im.split()[3]
    w, h = im.size
    xs = [x for y in range(max(1, int(h * .12))) for x in range(w) if a.getpixel((x, y)) > 40]
    cx = (min(xs) + max(xs)) / 2 if xs else w / 2
    return [round(cx * scale, 1), round(h * scale * .06, 1)]


def slice_grid(path, cols, rows):
    im = Image.open(path).convert('RGBA')
    w, h = im.size
    cw, ch = w / cols, h / rows
    out = []
    for r in range(rows):
        for c in range(cols):
            cell = im.crop((int(c * cw), int(r * ch), int((c + 1) * cw), int((r + 1) * ch)))
            out.append(keep_main(remove_white(cell)))
    return out


def put(pid, name, im, scale, art):
    wi, hi = max(1, round(im.width * scale)), max(1, round(im.height * scale))
    im2 = im.resize((wi, hi), Image.LANCZOS)
    im2.save(os.path.join(OUT, f'i_{pid}_{name}.png'))
    art.setdefault(pid, {})[name] = [im2.width, im2.height, head_anchor(im, scale)]


def main():
    art = {}
    new = {
        'mochi': ('rabbit', 1.13),
        'pong': ('penguin', 1.34),
        'lulu': ('fox', 1.06),
        'hodu': ('squirrel', 1.16),
        'byeol': ('star', 1.03),
    }
    for pid, (base, calib) in new.items():
        poses = slice_grid(os.path.join(SRC, f'{base}_poses.png'), 2, 2)
        f_ref = REF_H / poses[0].height
        for name, im in zip(['happy', 'sleep', 'sulk', 'lie'], poses):
            put(pid, name, im, f_ref, art)
        walks = slice_grid(os.path.join(SRC, f'{base}_walk.png'), 3, 2)
        fw = (REF_H * 0.62 * calib) / walks[0].height
        frames = []
        for i, im in enumerate(walks):
            wi, hi = max(1, round(im.width * fw)), max(1, round(im.height * fw))
            im2 = im.resize((wi, hi), Image.LANCZOS)
            im2.save(os.path.join(OUT, f'i_w_{pid}_{i}.png'))
            frames.append([im2.width, im2.height])
        art[pid]['walk'] = frames

    for pid in ['cloud', 'cheese', 'bori', 'mong']:
        happy = trim(Image.open(os.path.join(SRC, 'legacy', f'i_{pid}_happy.png')).convert('RGBA'))
        f_ref = REF_H / happy.height
        for name in ['happy', 'sleep', 'sulk', 'lie']:
            im = trim(Image.open(os.path.join(SRC, 'legacy', f'i_{pid}_{name}.png')).convert('RGBA'))
            put(pid, name, im, f_ref, art)
        base_h = trim(Image.open(os.path.join(SRC, 'legacy', f'i_w_{pid}_0.png')).convert('RGBA')).height
        fw = (REF_H * 0.62) / base_h
        frames = []
        for i in range(6):
            im = trim(Image.open(os.path.join(SRC, 'legacy', f'i_w_{pid}_{i}.png')).convert('RGBA'))
            wi, hi = max(1, round(im.width * fw)), max(1, round(im.height * fw))
            im2 = im.resize((wi, hi), Image.LANCZOS)
            im2.save(os.path.join(OUT, f'i_w_{pid}_{i}.png'))
            frames.append([im2.width, im2.height])
        art[pid]['walk'] = frames
    with open(os.path.join(OUT, 'art.json'), 'w') as f:
        json.dump(art, f, indent=1)
    with open(os.path.join(OUT, 'art.js'), 'w') as f:
        f.write('/* generated by tools/build_art.py */\nconst ART=' + json.dumps(art, separators=(',', ':')) + ';\n')
    for pid, d in art.items():
        print(pid, {k: (v if k != 'walk' else [v[0], '...', v[-1]]) for k, v in d.items()})


if __name__ == '__main__':
    main()
