#!/usr/bin/env python3
"""몽글펫 v20 — 헬로펫(Hello Pet) 병아리 리서치 기반 삐약(ppiyak) 24컷 · 썸네일 · 유리 부비부비 벡터 렌더러.

리서치(2026-12-19, :3 Hellopet 공식 유튜브 "10분 내에 헬로펫 병아리 100개 알까기 | Hatch 100 Hellopet Eggs in 10 minutes"
썸네일·자동 스틸 3장 + 사용자 제공 IMG_5419 + 나무위키/공식 앱 소개 문구)에서 확인한 특징:
  · 머리·몸통이 하나로 이어진 달걀/물방울 실루엣(배가 가장 넓고 머리는 약간 좁음), 정수리에 작은 깃털 뾰족(솔)
  · 눈: 작은 검은 점눈 + 왼쪽 위 작은 흰 반짝이, 얼굴 위쪽(높이 ~0.35), 간격 ~0.31 (몸 너비의 1/3)
  · 부리: 눈 사이 아래의 작은 주황 다이아몬드(입 벌린 컷은 아래가 벌어진 삼각)
  · 볼터치 없음 · 옆모습 날개는 몸통 안쪽 갈고리(U) 선 하나, 뒷모습은 양쪽 날개 선 두 개
  · 발: 주황 3발가락의 아주 짧은 발 2개(몸 바로 아래), 꽁지는 옆모습 뒤쪽의 작은 뾰족 돌기
  · 색: 몸 #FCE06C(플랫한 파스텔 노랑), 외곽선 짙은 올리브갈색 #6C581A (얇게), 부리·발 #F2A424
  · 전체 방에서 아주 작은 병아리(화면 높이의 약 5%) — sizeScale 로 반영

모든 컷은 이 파일의 벡터 드로잉으로 새로 그린다(헬로펫 원본 픽셀을 복사하지 않음).
"""
import math
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

PAL = dict(
    body=(252, 224, 108), body_sh=(246, 210, 82), body_hi=(254, 235, 150),
    out=(106, 86, 24), eye=(38, 30, 26), hi=(255, 255, 255),
    beak=(242, 164, 36), beak_d=(146, 84, 14), mouth=(122, 62, 16), tongue=(240, 128, 108),
    foot=(248, 170, 42), foot_d=(168, 100, 20),
    heart=(246, 98, 112), heart_o=(154, 44, 58),
    white=(255, 255, 255),
)


# ---------------------------------------------------------------- geometry helpers
def spline(pts, n=14, closed=True):
    """Catmull-Rom through pts -> dense list of (x,y)."""
    P = np.array(pts, float)
    if len(P) < 3:
        return [tuple(p) for p in P]
    if closed:
        P = np.vstack([P[-1], P, P[0], P[1]])
    else:
        P = np.vstack([P[0], P, P[-1]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for t in np.linspace(0, 1, n, endpoint=False):
            t2 = t * t
            t3 = t2 * t
            out.append(tuple(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                                    + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)))
    return out


def ellipse_pts(cx, cy, rx, ry, rot=0.0, n=40):
    c, s = math.cos(rot), math.sin(rot)
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        x, y = rx * math.cos(a), ry * math.sin(a)
        out.append((cx + x * c - y * s, cy + x * s + y * c))
    return out


def capsule(pts, w):
    """polyline expanded to capsule (just returns (pts,w) descriptor)"""
    return ('cap', pts, w)


def blob(pts, r):
    """closed polygon grown by r (circle-swept) — used for rounded shapes"""
    return ('blob', pts, r)


def mirror_x(pts):
    return [(-x, y) for (x, y) in pts]


# ---------------------------------------------------------------- canvas
class Cv:
    def __init__(self, w, h, ss=3, bg=(255, 255, 255)):
        self.ss = ss
        self.W, self.H = w * ss, h * ss
        self.rgb = np.zeros((self.H, self.W, 3), np.float32)
        self.rgb[:] = np.array(bg, np.float32)
        self.a = np.zeros((self.H, self.W), np.float32)

    # --- rasterize primitives into boolean mask at hi-res
    def _l(self):
        return Image.new('L', (self.W, self.H), 0)

    def m_poly(self, pts):
        im = self._l()
        ImageDraw.Draw(im).polygon([(float(x), float(y)) for x, y in pts], fill=255)
        return np.asarray(im) > 127

    def m_caps(self, pts, w):
        """thick round-capped polyline (w = full width in hi-res px)"""
        im = self._l()
        d = ImageDraw.Draw(im)
        r = w / 2.0
        pts = [(float(x), float(y)) for x, y in pts]
        for i in range(len(pts) - 1):
            d.line([pts[i], pts[i + 1]], fill=255, width=max(1, int(round(w))))
        for (x, y) in pts:
            d.ellipse([x - r, y - r, x + r, y + r], fill=255)
        return np.asarray(im) > 127

    def m_ellipse(self, cx, cy, rx, ry, rot=0.0):
        return self.m_poly(ellipse_pts(cx, cy, rx, ry, rot, 36))

    def dilate(self, mask, r):
        """grow mask by r px (euclidean, sub-pixel ok)"""
        if r <= 0:
            return mask.copy()
        d = ndimage.distance_transform_edt(~mask)
        return d <= r

    def paint(self, mask, color, alpha=1.0):
        a2 = (mask.astype(np.float32) * alpha)
        c = np.array(color, np.float32)
        self.rgb = self.rgb * (1 - a2[..., None]) + c * a2[..., None]
        self.a = self.a * (1 - a2) + a2

    def fill_outlined(self, mask, fill, outline, r_out, alpha=1.0):
        if outline is not None and r_out > 0:
            ring = self.dilate(mask, r_out)
            self.paint(ring, outline, alpha)
        self.paint(mask, fill, alpha)

    def stroke(self, pts, w, color, alpha=1.0):
        self.paint(self.m_caps(pts, w), color, alpha)

    def finish(self, ss_out=None):
        """downsample to (W/ss, H/ss) RGBA straight-alpha PIL image"""
        s = ss_out or self.ss
        w, h = self.W // s, self.H // s
        rgb = Image.fromarray(np.clip(self.rgb, 0, 255).astype(np.uint8), 'RGB').resize((w, h), Image.LANCZOS)
        a = Image.fromarray(np.clip(self.a * 255, 0, 255).astype(np.uint8), 'L').resize((w, h), Image.LANCZOS)
        out = rgb.convert('RGBA')
        out.putalpha(a)
        return out


# ---------------------------------------------------------------- silhouette definitions (unit space: body top y=0, belly bottom y=1)
FRONT_HALF = [
    (0.00, 0.022), (0.165, 0.032), (0.275, 0.085), (0.335, 0.185), (0.365, 0.315),
    (0.42, 0.455), (0.462, 0.60), (0.462, 0.735), (0.428, 0.855), (0.325, 0.945),
    (0.165, 0.995), (0.0, 1.004),
]
FRONT_BODY = spline(FRONT_HALF + [(-x, y) for (x, y) in reversed(FRONT_HALF[1:-1])], n=10, closed=True)

SIDE = [
    (-0.02, 0.02), (0.16, 0.03), (0.30, 0.09), (0.375, 0.21), (0.405, 0.35),
    (0.455, 0.50), (0.452, 0.66), (0.41, 0.80), (0.30, 0.915), (0.13, 0.985),
    (-0.05, 1.0), (-0.25, 0.965), (-0.39, 0.87), (-0.448, 0.745), (-0.505, 0.638),
    (-0.445, 0.595), (-0.435, 0.43), (-0.405, 0.27), (-0.32, 0.11), (-0.19, 0.03),
]
SIDE_BODY = spline(SIDE, n=10, closed=True)

BACK_HALF = [
    (0.00, 0.022), (0.16, 0.032), (0.262, 0.085), (0.32, 0.185), (0.35, 0.315),
    (0.402, 0.455), (0.445, 0.60), (0.445, 0.735), (0.412, 0.855), (0.315, 0.945),
    (0.16, 0.995), (0.0, 1.004),
]
BACK_BODY = spline(BACK_HALF + [(-x, y) for (x, y) in reversed(BACK_HALF[1:-1])], n=10, closed=True)

TUFT = [(-0.050, 0.052), (-0.040, 0.018), (-0.026, -0.012), (-0.008, -0.038), (0.000, -0.050), (0.008, -0.030), (0.022, -0.006), (0.038, 0.020), (0.050, 0.052), (0.0, 0.080)]


def make_T(k, ox, oy, tilt=0.0, sx=1.0, sy=1.0, dx=0.0, dy=0.0, pivot=(0.0, 1.0)):
    c, s = math.cos(tilt), math.sin(tilt)
    px, py = pivot

    def T(pts):
        out = []
        for (x, y) in pts:
            x = x * sx + dx
            y = y * sy + dy
            X = (x - px) * c - (y - py) * s
            Y = (x - px) * s + (y - py) * c
            out.append((ox + (X + px) * k, oy + (Y + py) * k))
        return out
    return T


# ---------------------------------------------------------------- parts
def draw_tuft_body(cv, T, body_pts, r_out, fill=None, shade=True):
    """body + head tuft as one outline shape"""
    m = cv.m_poly(T(body_pts)) | cv.m_poly(T(TUFT))
    cv.fill_outlined(m, fill or PAL['body'], PAL['out'], r_out)
    if shade:
        # 아주 옅은 아래쪽 명암(플랫 느낌 유지)
        sh = cv.m_poly(T(ellipse_pts(0.0, 0.86, 0.34, 0.115, 0, 30))) & m
        cv.paint(ndimage.gaussian_filter(sh.astype(np.float32), cv.ss * 1.6) > 0.5, PAL['body_sh'], 0.42) if False else \
            cv.paint(sh, PAL['body_sh'], 0.26)
    return m


def draw_foot(cv, T, cx, cy, toes, toe_len, toe_w, r_out, ang_off=0.0, flip=False, spread=0.62):
    """tiny orange 3-toe foot. toes = list of angles (rad from straight down, +right). cy = ankle y."""
    k = getattr(T, 'k', None)
    parts = []
    for a in toes:
        aa = a + ang_off + (math.pi - a if False else 0)
        ex = cx + math.sin(aa) * toe_len
        ey = cy + math.cos(aa) * toe_len
        pts = [(cx, cy), (cx + math.sin(aa) * toe_len * 0.55, cy + math.cos(aa) * toe_len * 0.55), (ex, ey)]
        parts.append(cv.m_caps(T(pts), toe_w))
    # small heel pad
    parts.append(cv.m_poly(T(ellipse_pts(cx, cy + 0.008, toe_len * 0.34, toe_len * 0.30, 0, 16))))
    m = parts[0]
    for p in parts[1:]:
        m = m | p
    cv.fill_outlined(m, PAL['foot'], PAL['foot_d'], r_out)
    return m


TOES_3 = (-0.52, 0.0, 0.52)


def draw_eye(cv, T, x, y, r=0.046, hi=True, rot=0.0):
    cv.paint(cv.m_poly(T(ellipse_pts(x, y, r, r * 1.04, rot, 26))), PAL['eye'])
    if hi:
        hx, hy = x - r * 0.36, y - r * 0.36
        cv.paint(cv.m_poly(T(ellipse_pts(hx, hy, r * 0.36, r * 0.36, 0, 16))), PAL['hi'])


def draw_eye_closed(cv, T, x, y, r=0.05, kind='sleep', w=0.020):
    """closed eye stroke. kind sleep = gentle downward arc '⌣' / '︶' ; happy = upward arc '⌒'"""
    if kind == 'sleep':
        pts = [(x - r, y - r * 0.10), (x - r * 0.5, y + r * 0.42), (x, y + r * 0.58), (x + r * 0.5, y + r * 0.42), (x + r, y - r * 0.10)]
    else:  # happy '^'
        pts = [(x - r, y + r * 0.30), (x - r * 0.5, y - r * 0.30), (x, y - r * 0.52), (x + r * 0.5, y - r * 0.30), (x + r, y + r * 0.30)]
    cv.paint(cv.m_caps(T(spline(pts, 10, closed=False)), w), PAL['eye'])


def draw_beak(cv, T, x, y, s=1.0, mode='closed', r_out=None, tilt=0.10):
    """small orange diamond beak at (x,y). closed / open"""
    k = getattr(T, 'k', 1)
    if r_out is None:
        r_out = 0.017 * k
    hh = 0.045 * s
    hw = 0.056 * s
    c, sn = math.cos(tilt), math.sin(tilt)

    def R(p):
        dx, dy = p[0], p[1]
        return (x + dx * c - dy * sn, y + dx * sn + dy * c)

    dia = [R(p) for p in [(0, -hh), (hw * 0.62, -hh * 0.34), (hw, 0), (hw * 0.62, hh * 0.34), (0, hh), (-hw * 0.62, hh * 0.34), (-hw, 0), (-hw * 0.62, -hh * 0.34)]]
    if mode == 'closed':
        m = cv.m_poly(T(spline(dia, 8, closed=True)))
        cv.fill_outlined(m, PAL['beak'], PAL['beak_d'], r_out)
    else:
        # upper diamond + open lower (mouth + small tongue)
        up = [R(p) for p in [(0, -hh * 1.02), (hw * 0.70, -hh * 0.42), (hw * 1.02, -hh * 0.02), (0, hh * 0.10), (-hw * 1.02, -hh * 0.02), (-hw * 0.70, -hh * 0.42)]]
        mouth = [R(p) for p in [(hw * 0.62, hh * 0.08), (0, hh * 0.16), (-hw * 0.62, hh * 0.08), (-hw * 0.36, hh * 0.82), (0, hh * 1.08), (hw * 0.36, hh * 0.82)]]
        lo = [R(p) for p in [(-hw * 0.70, hh * 0.56), (0, hh * 0.72), (hw * 0.70, hh * 0.56), (hw * 0.46, hh * 1.18), (0, hh * 1.34), (-hw * 0.46, hh * 1.18)]]
        mm = cv.m_poly(T(spline(mouth, 8, closed=True)))
        lm = cv.m_poly(T(spline(lo, 8, closed=True)))
        # outline of whole open beak
        allm = mm | cv.m_poly(T(spline(up, 8, closed=True))) | lm
        cv.paint(cv.dilate(allm, r_out), PAL['beak_d'])
        cv.paint(lm, PAL['beak'])
        cv.paint(mm, PAL['mouth'])
        tg = cv.m_poly(T(ellipse_pts(*R((0, hh * 0.62)), hw * 0.34, hh * 0.30, 0, 16))) & mm
        cv.paint(tg, PAL['tongue'])
        cv.paint(cv.m_poly(T(spline(up, 8, closed=True))), PAL['beak'])


def draw_wing_line(cv, T, pts, w=0.022, color=None, rmirror=False):
    cv.paint(cv.m_caps(T(spline(pts, 12, closed=False)), w), color or PAL['out'])


def wing_shape(cv, T, base, tip, w0, w1, r_out, feathers=True, fill=None):
    """raised wing: teardrop from base to tip (unit coords) with 2-3 feather bumps at the tip."""
    bx, by = base
    tx, ty = tip
    dx, dy = tx - bx, ty - by
    L = math.hypot(dx, dy) or 1e-6
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    pts = [(bx - nx * w0 * 0.5, by - ny * w0 * 0.5),
           (bx + dx * 0.45 - nx * w0 * 0.62, by + dy * 0.45 - ny * w0 * 0.62),
           (bx + dx * 0.88 - nx * w1 * 0.5, by + dy * 0.88 - ny * w1 * 0.5),
           (tx, ty),
           (bx + dx * 0.88 + nx * w1 * 0.5, by + dy * 0.88 + ny * w1 * 0.5),
           (bx + dx * 0.45 + nx * w0 * 0.62, by + dy * 0.45 + ny * w0 * 0.62),
           (bx + nx * w0 * 0.5, by + ny * w0 * 0.5),
           (bx, by)]
    m = cv.m_poly(T(spline(pts, 10, closed=True)))
    if feathers:
        for t, off in ((0.99, 0.0), (0.86, 0.36), (0.86, -0.36)):
            cx = bx + dx * t + nx * w1 * off
            cy = by + dy * t + ny * w1 * off
            m = m | cv.m_poly(T(ellipse_pts(cx, cy, L * 0.10, L * 0.085, 0, 14)))
    cv.fill_outlined(m, fill or PAL['body'], PAL['out'], r_out)
    return m


def draw_heart(cv, T, x, y, s=1.0, rot=0.0, r_out=None):
    k = getattr(T, 'k', 1)
    if r_out is None:
        r_out = 0.012 * k
    pts = []
    for i in range(40):
        t = 2 * math.pi * i / 40
        hx = 16 * math.sin(t) ** 3
        hy = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((x + hx / 16.0 * 0.10 * s, y + hy / 16.0 * 0.10 * s))
    if rot:
        c, sn = math.cos(rot), math.sin(rot)
        pts = [(x + (p[0] - x) * c - (p[1] - y) * sn, y + (p[0] - x) * sn + (p[1] - y) * c) for p in pts]
    m = cv.m_poly(T(pts))
    cv.fill_outlined(m, PAL['heart'], PAL['heart_o'], r_out)
    # shine
    cv.paint(cv.m_poly(T(ellipse_pts(x - 0.035 * s, y - 0.03 * s, 0.018 * s, 0.012 * s, -0.5, 12))), PAL['hi'], 0.85)


# ---------------------------------------------------------------- whole-chick renderers
def base_canvas(cw, ch, ss):
    cv = Cv(cw, ch, ss)
    return cv


def chick_front(cv, k, ox, oy, tilt=0.0, sx=1.0, sy=1.0, dx=0.0, dy=0.0,
                eyes='open', eye_dy=0.0, beak='closed', beak_x=0.0, beak_y=0.0, beak_s=1.0,
                wings=('none', 'none'), feet='plant', foot_dy=(0.0, 0.0), foot_ang=(0.0, 0.0),
                feet_x=0.165, head_dx=0.0, wing_len=0.24, body=True, shade=True, r_scale=1.0,
                wing_ang=None, tail=False, foot_dx=(0.0, 0.0)):
    """front (or front 3/4 with head_dx) chick. k = px/unit (hi-res). ox,oy = top-center."""
    T = make_T(k, ox, oy, tilt, sx, sy, dx, dy)
    r_out = 0.028 * k * r_scale
    r_foot = 0.011 * k * r_scale
    r_beak = 0.016 * k * r_scale
    # --- wings behind body
    wl, wr = wings
    for side, w in ((-1, wl), (1, wr)):
        if w in ('none', None):
            continue
        if w == 'up':      # raised beside head
            base = (side * 0.36, 0.50)
            tip = (side * (0.36 + 0.10 + wing_len * 0.30), 0.50 - wing_len * 0.95)
            wing_shape(cv, T, base, tip, 0.15, 0.12, r_out)
        elif w == 'wave':  # raised and leaning outward (one-side wave)
            base = (side * 0.36, 0.52)
            tip = (side * (0.36 + wing_len * 0.95), 0.52 - wing_len * 0.55)
            wing_shape(cv, T, base, tip, 0.15, 0.12, r_out)
        elif w == 'mid':   # little stubby wing sticking out sideways
            base = (side * 0.39, 0.55)
            tip = (side * (0.39 + wing_len * 0.55), 0.55 + 0.03)
            wing_shape(cv, T, base, tip, 0.15, 0.11, r_out)
        elif w == 'low':   # tiny flap pointing down-out
            base = (side * 0.36, 0.56)
            tip = (side * (0.36 + wing_len * 0.45), 0.56 + wing_len * 0.55)
            wing_shape(cv, T, base, tip, 0.14, 0.10, r_out)
    # --- feet
    for i, side in enumerate((-1, 1)):
        fy = 0.998 + foot_dy[i]
        fx = side * feet_x + foot_dx[i]
        draw_foot(cv, T, fx, fy, TOES_3, 0.106, 0.056 * r_scale, r_foot, ang_off=(foot_ang[i][0] if isinstance(foot_ang[i], (tuple, list)) else foot_ang[i]))
    # --- body (3/4 앞모습이면 왼쪽 아래에 작은 꽁지 돌기)
    if tail:
        tpts = spline([(-0.42, 0.70), (-0.52, 0.75), (-0.50, 0.83), (-0.38, 0.885), (-0.35, 0.79)], 8, closed=True)
        m = cv.m_poly(T(FRONT_BODY)) | cv.m_poly(T(TUFT)) | cv.m_poly(T(tpts))
        cv.fill_outlined(m, PAL['body'], PAL['out'], r_out)
        if shade:
            sh = cv.m_poly(T(ellipse_pts(0.0, 0.86, 0.34, 0.115, 0, 30))) & m
            cv.paint(sh, PAL['body_sh'], 0.26)
    else:
        m = draw_tuft_body(cv, T, FRONT_BODY, r_out, shade=shade)
    # --- face
    exl, exr = -0.150 * 1.0, 0.150 * 1.0
    ey = 0.345 + eye_dy
    hx = head_dx
    if eyes == 'open':
        draw_eye(cv, T, exl + hx, ey, 0.046)
        draw_eye(cv, T, exr + hx, ey, 0.046)
    elif eyes == 'open_big':
        draw_eye(cv, T, exl + hx, ey, 0.052)
        draw_eye(cv, T, exr + hx, ey, 0.052)
    elif eyes == 'happy':
        draw_eye_closed(cv, T, exl + hx, ey, 0.050, 'happy', 0.020 * k * r_scale / 1.0)
        draw_eye_closed(cv, T, exr + hx, ey, 0.050, 'happy', 0.020 * k * r_scale / 1.0)
    elif eyes == 'sleep':
        draw_eye_closed(cv, T, exl + hx, ey, 0.050, 'sleep', 0.020 * k * r_scale / 1.0)
        draw_eye_closed(cv, T, exr + hx, ey, 0.050, 'sleep', 0.020 * k * r_scale / 1.0)
    draw_beak(cv, T, hx + beak_x, 0.448 + beak_y, beak_s, beak, r_beak)
    return T


def chick_side(cv, k, ox, oy, tilt=0.0, sx=1.0, sy=1.0, dx=0.0, dy=0.0,
               eye='open', beak='closed', wing='line', wing_pts=None,
               feet='stand', wing_raise=0.0, r_scale=1.0, shade=True, foot_lift=(0.0, 0.0), foot_shift=(0.0, 0.0)):
    """side view facing RIGHT. feet='stand' | stride list of (dx,dy) per foot (near, far)."""
    T = make_T(k, ox, oy, tilt, sx, sy, dx, dy)
    r_out = 0.028 * k * r_scale
    r_foot = 0.011 * k * r_scale
    r_beak = 0.016 * k * r_scale
    # wings behind body (raised / spread)
    if wing in ('out', 'up', 'back', 'down'):
        if wing == 'out':      # stretched sideways-back (running)
            base = (-0.24, 0.50); tip = (-0.52 - wing_raise, 0.42 - wing_raise * 0.4)
        elif wing == 'up':     # flapped up
            base = (-0.20, 0.48); tip = (-0.36, 0.16 - wing_raise * 0.3)
        elif wing == 'back':   # swept back horizontally
            base = (-0.26, 0.52); tip = (-0.62 - wing_raise, 0.56)
        else:                  # down
            base = (-0.22, 0.52); tip = (-0.42, 0.82)
        wing_shape(cv, T, base, tip, 0.15, 0.11, r_out)
    # feet (far first then near)
    if feet == 'stand':
        fx = [(0.070, 1.002), (-0.085, 1.002)]
        fa = [(0.12, 0.0), (0.0, 0.0)]
    else:
        fx, fa = feet
    for i in (1, 0):
        fxx, fyy = fx[i]
        fxx += foot_shift[i]; fyy += foot_lift[i]
        ang, dy_ = fa[i][0], fa[i][1]
        toes = (-0.50 + ang, 0.0 + ang, 0.50 + ang)
        draw_foot(cv, T, fxx, fyy + dy_, toes, 0.106, 0.056, r_foot)
    m = draw_tuft_body(cv, T, SIDE_BODY, r_out, shade=shade)
    # face
    ey = 0.335
    if eye == 'open':
        draw_eye(cv, T, 0.215, ey, 0.046)
    elif eye == 'happy':
        draw_eye_closed(cv, T, 0.20, ey, 0.050, 'happy', 0.020 * k * r_scale)
    elif eye == 'sleep':
        draw_eye_closed(cv, T, 0.20, ey, 0.050, 'sleep', 0.020 * k * r_scale)
    # beak pointing right
    if beak == 'closed':
        pts = spline([(0.385, 0.355), (0.448, 0.372), (0.520, 0.402), (0.448, 0.440), (0.385, 0.455), (0.375, 0.405)], 8, closed=True)
        bm = cv.m_poly(T(pts)) & m
        bm = cv.m_poly(T(pts))
        cv.fill_outlined(bm, PAL['beak'], PAL['beak_d'], r_beak)
    else:  # open (two small triangles)
        up = spline([(0.385, 0.345), (0.45, 0.36), (0.545, 0.375), (0.46, 0.405), (0.39, 0.415)], 8, closed=True)
        lo = spline([(0.39, 0.425), (0.46, 0.425), (0.525, 0.455), (0.44, 0.48), (0.385, 0.47)], 8, closed=True)
        mo = spline([(0.39, 0.412), (0.47, 0.405), (0.52, 0.43), (0.44, 0.45), (0.39, 0.44)], 8, closed=True)
        allm = cv.m_poly(T(up)) | cv.m_poly(T(lo)) | cv.m_poly(T(mo))
        cv.paint(cv.dilate(allm, r_beak), PAL['beak_d'])
        cv.paint(cv.m_poly(T(lo)), PAL['beak']); cv.paint(cv.m_poly(T(up)), PAL['beak'])
        cv.paint(cv.m_poly(T(mo)), PAL['mouth'])
    # wing line on body
    if wing == 'line':
        wp = wing_pts or [(0.135, 0.515), (0.10, 0.595), (0.02, 0.655), (-0.075, 0.635), (-0.135, 0.555)]
        draw_wing_line(cv, T, wp, 0.023 * k * r_scale)
    return T


def chick_back(cv, k, ox, oy, tilt=0.0, sx=1.0, sy=1.0, dx=0.0, dy=0.0,
               feet='stand', foot_lift=(0.0, 0.0, 0.0, 0.0), foot_dx=(0.0, 0.0), r_scale=1.0):
    """3/4 back view facing upper-right: back of head, tuft, wings as hook lines on back, beak tip peeking right."""
    T = make_T(k, ox, oy, tilt, sx, sy, dx, dy)
    r_out = 0.028 * k * r_scale
    r_foot = 0.011 * k * r_scale
    # feet: 4 positions (back-left, back-right, front-left, front-right) — simple: two feet + two hints
    feet_xy = [(-0.175, 1.002), (0.165, 1.002)] if feet == 'stand' else feet
    for i, (fx, fy) in enumerate(feet_xy):
        lift = foot_lift[i] if i < len(foot_lift) else 0.0
        draw_foot(cv, T, fx, fy + lift, TOES_3, 0.106, 0.056, r_foot, ang_off=0.08 if fx > 0 else -0.08)
    # small tail nub bottom-left merged into body
    tail = spline([(-0.41, 0.74), (-0.495, 0.78), (-0.475, 0.855), (-0.37, 0.89), (-0.35, 0.80)], 8, closed=True)
    # beak tip peeking at right edge
    btip = spline([(0.385, 0.335), (0.455, 0.345), (0.49, 0.362), (0.44, 0.39), (0.385, 0.40)], 8, closed=True)
    m = cv.m_poly(T(BACK_BODY)) | cv.m_poly(T(TUFT)) | cv.m_poly(T(tail))
    cv.fill_outlined(m, PAL['body'], PAL['out'], r_out)
    if True:
        sh = cv.m_poly(T(ellipse_pts(0.0, 0.86, 0.33, 0.115, 0, 30))) & m
        cv.paint(sh, PAL['body_sh'], 0.26)
    bm = cv.m_poly(T(btip))
    cv.fill_outlined(bm, PAL['beak'], PAL['beak_d'], 0.016 * k * r_scale)
    # wings on the back: left and right hook curves (seen from behind)
    draw_wing_line(cv, T, [(-0.245, 0.47), (-0.205, 0.555), (-0.14, 0.59), (-0.08, 0.565)], 0.022 * k * r_scale)
    draw_wing_line(cv, T, [(0.265, 0.475), (0.22, 0.55), (0.15, 0.585), (0.09, 0.56)], 0.022 * k * r_scale)
    return T
