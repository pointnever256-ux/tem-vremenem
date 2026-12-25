"""Рисунок к выпуску: уголь, резинка и мел на сложенном листе.

Сверху там, снизу здесь, между ними сгиб. Рисунок считает: до рассвета 83 дня — на листе
83 штриха. Внизу всегда одно и то же окно. Людей на листе нет, только палец на поле.
Рисует скрипт по фактам выпуска, без генератора картинок. Один выпуск — всегда один и тот же лист.
"""
import re
import zlib

import cv2
import numpy as np

W, H, FOLD, M = 1080, 1350, 900, 62
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
PAPER, COAL, CHALK, LAMP = (np.array(c, np.float32) for c in
    ((.800, .748, .655), (.078, .071, .066), (.955, .930, .872), (.965, .860, .640)))

def blur(im, sx, sy=None): return cv2.GaussianBlur(im, (0, 0), float(sx), sigmaY=float(sy or sx))
def noise(rng, s): n = blur(rng.normal(0, 1, (H, W)).astype(np.float32), s); return n / n.std()
def fbm(rng, w, h, cell, octs=5, gain=.55):
    out = np.zeros((h, w), np.float32); a, tot = 1., 0.
    for o in range(octs):
        gw, gh = int(w / cell * 2**o) + 2, int(h / cell * 2**o) + 2
        if gw > w or (gh > h and h > 1): break
        out += a * cv2.resize(rng.normal(0, 1, (gh, gw)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC); tot += a * a; a *= gain
    return out / np.sqrt(max(tot, 1e-6))
def wob(rng, n, k=4):                      # медленная дрожь вдоль линии
    p = rng.normal(0, 1, k + 3); return np.interp(np.linspace(0, k, n), np.arange(k + 3), p) * .7 + np.interp(np.linspace(0, k * 4, n), np.arange(k * 4 + 1), rng.normal(0, 1, k * 4 + 1)) * .3

class Sheet:
    def __init__(s, seed):
        s.rng = np.random.default_rng(seed); r = s.rng
        t = noise(r, .9) * .75 + noise(r, 2.0) * .55 + noise(r, .5) * .35       # зуб бумаги
        s.tooth = np.clip(.5 + t / t.std() * .29, 0, 1)
        s.coal, s.rub, s.chalk, s.lamp = (np.zeros((H, W), np.float32) for _ in range(4))

    def stroke(s, pts, w, press=1., where="coal", taper=.06, streak=.5, dry=.0):
        """Один след: пучок волосков с общим нажимом. Нажим дышит, края рвутся."""
        r = s.rng; pts = np.asarray(pts, np.float32); n = len(pts)
        d = np.gradient(pts, axis=0); nrm = np.stack([-d[:, 1], d[:, 0]], 1) / (np.hypot(d[:, 0], d[:, 1])[:, None] + 1e-6)
        k = np.linspace(0, 1, n); a = np.clip(np.minimum(k / taper, (1 - k) / taper), 0, 1)**.6 if taper else np.ones(n)
        a = a * np.clip(1 + .22 * wob(r, n, max(3, n // 9)) - dry * (wob(r, n, 6) > .8), .05, 1.4)
        ww = w * np.clip(1 + .16 * wob(r, n), .5, 1.6)
        S = np.zeros((H, W), np.float32); m = max(1, int(w / 1.25))
        for o in (np.linspace(-.5, .5, m) if m > 1 else [0.]):
            b = press * (1 - streak * r.uniform(0, 1)**1.6) * (1 - abs(o * 2)**5 * .8)
            i0, i1 = int(r.uniform(0, .025) * n), n - int(r.uniform(0, .035) * n)
            q = pts + nrm * (o * ww)[:, None]
            for i in range(i0, i1 - 1):
                cv2.line(S, (int(q[i, 0] * 8), int(q[i, 1] * 8)), (int(q[i + 1, 0] * 8), int(q[i + 1, 1] * 8)), float(b * a[i]), 2 if w > 3 else 1, cv2.LINE_AA, 3)
        T = getattr(s, where); T[:] = 1 - (1 - T) * (1 - np.clip(S, 0, 1))

    def path(s, x0, y0, x1, y1, amp=3., n=44, bow=0.):
        t = np.linspace(0, 1, n); L = np.hypot(x1 - x0, y1 - y0) + 1e-6; nx, ny = -(y1 - y0) / L, (x1 - x0) / L
        o = wob(s.rng, n) * amp + bow * np.sin(np.pi * t)
        return np.stack([x0 + (x1 - x0) * t + nx * o, y0 + (y1 - y0) * t + ny * o], 1)

    def scribble(s, x0, y0, x1, y1, w=30, pitch=20, press=.85, ang=.5, layers=1, where="coal", ragged=9):
        """Закрашено от руки, туда-обратно. Линия кончается там, где устала рука."""
        r = s.rng; k = np.tan(ang) if abs(ang) < 1.4 else 6.
        for _ in range(layers):
            c0, c1 = (y0 - max(0, k * (x1 - x0)), y1 - min(0, k * (x1 - x0))); c, side = c0 + r.uniform(0, pitch), 1; run = []
            while c < c1:
                X = np.linspace(x0, x1, 60); Yl = c + k * (X - x0); ok = (Yl > y0) & (Yl < y1)
                if ok.sum() > 3:
                    X, Yl = X[ok], Yl[ok]; a, b = (X[0], Yl[0]), (X[-1], Yl[-1]); j = lambda q: q + r.normal(0, ragged)  # noqa: E731
                    a, b = (j(a[0]), j(a[1])), (j(b[0]), j(b[1])); n = max(6, int(np.hypot(b[0] - a[0], b[1] - a[1]) / 22))
                    p = s.path(*a, *b, 4., n, bow=r.normal(0, 5)); run.append(p if side > 0 else p[::-1]); side = -side
                c += pitch * r.uniform(.6, 1.45) / np.cos(np.arctan(k))
                if run and (len(run) > r.integers(5, 14) or c >= c1):              # рука оторвалась, взяла уголь снова
                    s.stroke(np.concatenate(run), w * r.uniform(.8, 1.15), press * r.uniform(.78, 1.08), where, taper=.004, streak=.62); run = []

    def smear(s, mask, sx=36, sy=3, k=.6):
        c = blur(s.coal, sx, sy); s.rub[:] = np.maximum(s.rub, c * mask * k)
    def erase(s, mask):
        s.coal *= 1 - mask; s.rub *= 1 - mask * .9

    def blob(s, cx, cy, rx, ry, soft):      # мягкое пятно с неровным краем
        d = np.hypot((xx - cx) / rx, (yy - cy) / ry) + fbm(s.rng, W, H, 120, 4) * .07
        return 1 / (1 + np.exp(np.clip((d - 1) / soft, -40, 40)))

    def dab(s, x, y, q, p):
        """Мел на кончике пальца: круглое пятно, придавленное неровно."""
        r = s.rng; R = int(q * 2.2) + 4; X0, X1, Y0, Y1 = max(0, int(x) - R), min(W, int(x) + R), max(0, int(y) - R), min(H, int(y) + R)
        if X1 <= X0 or Y1 <= Y0: return
        gx, gy = xx[Y0:Y1, X0:X1] - x, yy[Y0:Y1, X0:X1] - y; a = r.uniform(0, 3.1); u, v = gx * np.cos(a) + gy * np.sin(a), -gx * np.sin(a) + gy * np.cos(a)
        th = np.arctan2(v, u); rad = q * (1 + .16 * np.sin(2 * th + r.uniform(0, 6)) + .10 * np.sin(3 * th + r.uniform(0, 6)) + .07 * np.sin(5 * th + r.uniform(0, 6)))
        d = np.hypot(u, v * r.uniform(1., 1.35)); m = p * np.clip((rad - d) / (q * .55) + .25, 0, 1) * (1 - .25 * r.uniform() * (d < rad * .35))
        c = s.chalk[Y0:Y1, X0:X1]; c[:] = np.maximum(c, m)

    def window(s, x, y, w=96, h=132, lit=1., glow=1.):
        """Одно окно. Ночью это место, где уголь стёрт до бумаги. Днём — тёмный прямоугольник."""
        r = s.rng; j = lambda: r.normal(0, 4.5); fat = 5 * max(1., w / 110)  # noqa: E731
        A, B, C, D = (x - w / 2 + j(), y - h / 2 + j()), (x + w / 2 + j(), y - h / 2 + j()), (x + w / 2 + j(), y + h / 2 + j()), (x - w / 2 + j(), y + h / 2 + j())
        q = np.zeros((H, W), np.float32); cv2.fillConvexPoly(q, np.array([A, B, C, D], np.int32), 1., cv2.LINE_AA)
        if lit:
            g = blur(q, 60) * 3.2 * glow + blur(q, 22) * .9 * glow
            s.erase(np.clip(g * (1 + .35 * fbm(r, W, H, 60, 4)), 0, .82))
            s.erase(np.clip(blur(q, 1.6) * 1.1, 0, .97)); s.lamp = np.maximum(s.lamp, blur(q, 2.2) * (.80 + .16 * noise(r, 3)) * lit + np.clip(g, 0, 1) * .16 * lit)
        else:
            for i in range(9):
                yy0 = y - h / 2 + (i + .5) * h / 9; s.stroke(s.path(x - w / 2 + r.normal(3, 3), yy0 + r.normal(0, 3), x + w / 2 + r.normal(-3, 3), yy0 - 6 + r.normal(0, 3), 2, 14), 15, .95)
        for a, b in ((A, B), (B, C), (C, D), (D, A)):
            for _ in range(2):
                a2, b2 = (a[0] + r.normal(0, 2.5), a[1] + r.normal(0, 2.5)), (b[0] + r.normal(0, 2.5), b[1] + r.normal(0, 2.5))
                e = .05; s.stroke(s.path(a2[0] - (b2[0] - a2[0]) * e, a2[1] - (b2[1] - a2[1]) * e, b2[0] + (b2[0] - a2[0]) * e, b2[1] + (b2[1] - a2[1]) * e, 1.6, 16), fat, 1.0 if lit else 1.0, taper=.1)
        mid = (A[0] + B[0]) / 2 + r.normal(0, 3), (A[1] + D[1]) / 2 - h * .14
        tone = "coal" if lit else "chalk"
        s.stroke(s.path(mid[0], A[1], mid[0] + r.normal(0, 4), D[1], 1.6, 16), fat, .95, tone, taper=.05)
        s.stroke(s.path(A[0], mid[1], B[0], mid[1] + r.normal(0, 4), 1.6, 16), fat, .95, tone, taper=.05)

    def thumb(s, cx, cy, a, k=.5):
        """Отпечаток пальца на поле: единственный след человека."""
        r = s.rng; c, sn = np.cos(a), np.sin(a); u, v = (xx - cx) * c + (yy - cy) * sn, -(xx - cx) * sn + (yy - cy) * c
        d = np.hypot(u / 50, v / 68); ph = np.hypot(u * 1.1 + 5 * np.sin(v / 24), (v + 16) * .72) + fbm(r, W, H, 80, 4) * 5.5
        s.rub[:] = np.maximum(s.rub, np.clip(1.25 - d, 0, 1)**.6 * (.25 + .75 * np.clip(.5 + 1.1 * np.sin(ph * .86), 0, 1)) * k * np.clip(.75 + .4 * fbm(r, W, H, 60, 4), 0, 1.2) * (d < 1.2))

    def render(s):
        r = s.rng; e = np.exp(-np.abs(yy - FOLD - 3 * fbm(r, W, 1, 500, 3)[0][None]) / 2.2); e2 = np.exp(-np.abs(yy - H / 3 + 2 * fbm(r, W, 1, 500, 3)[0][None]) / 1.8)
        worn = np.clip(e * (.75 + .5 * noise(r, 1.4)) + e2 * (.55 + .5 * noise(r, 1.4)), 0, 1)          # на сгибе уголь осыпался
        dep = np.clip((s.coal * 1.22 - s.tooth * .80) / .24, 0, 1)
        dust = np.clip(blur(s.coal, 9) * .30 + s.rub, 0, .93)
        k = (1 - (1 - dep * .97) * (1 - dust * (.80 + .32 * s.tooth))) * (1 - worn * .72)
        ch = np.clip((s.chalk * 1.2 - s.tooth * .80) / .24, 0, 1) * .95
        p = PAPER * (1 + .035 * fbm(r, W, H, 380, 5) + .022 * noise(r, 1.0) + .016 * noise(r, 3.5))[..., None]
        for _ in range(9):                                                        # бурые пятна старой бумаги
            x, y, q = r.uniform(0, W), r.uniform(0, H), r.uniform(5, 22); p = p * (1 - (np.exp(-(np.hypot(xx - x, yy - y) / q)**2) * r.uniform(.04, .13))[..., None] * np.array([.5, .8, 1.3], np.float32))
        fold = (np.tanh((yy - FOLD) / 40) * np.exp(-np.abs(yy - FOLD) / 90) * .055 - e * .16 - np.tanh((yy - H / 3) / 40) * np.exp(-np.abs(yy - H / 3) / 90) * .035 - e2 * .10)
        p = p * (1 + fold)[..., None]; r2 = np.hypot((xx - W / 2) / W, (yy - H / 2) / H); p = p * (1.03 - .26 * r2**2.4)[..., None]
        lamp = np.clip(s.lamp, 0, 1)[..., None]; p = p * (1 - lamp) + LAMP * (1 + .02 * noise(r, 1.2))[..., None] * lamp
        im = p * (1 - k[..., None]) + COAL * (1 + .5 * (s.tooth - .5))[..., None] * k[..., None]
        im = im * (1 - ch[..., None]) + CHALK * ch[..., None]
        im = np.clip(im + (noise(r, .7) * .012)[..., None], 0, 1)
        return (im * 255).astype(np.uint8)[..., ::-1]

# ---------- там ----------

def dark(s, x0=70, y0=72, x1=W - 70, y1=880, press=.95):
    s.scribble(x0, y0, x1, y1, 34, 25, press, .62); s.scribble(x0, y0, x1, y1, 30, 34, press * .84, -.38)
    s.scribble(x0 + 230, y0, x1 - 20, y0 + (y1 - y0) * .7, 30, 40, press * .7, 1.12); s.smear(((yy > y0 - 8) & (yy < y1 + 10)).astype(np.float32), 26, 18, .74)

def light_line(s, p, w=2.6):
    """Линия света: резинка прошла по углю, сверху мел. Ниже сгиба та же линия углём."""
    up = p[p[:, 1] < FOLD - 6]; dn = p[p[:, 1] >= FOLD - 6]
    e = np.zeros((H, W), np.float32); cv2.polylines(e, [(up * 8).astype(np.int32)], False, 1., 5, cv2.LINE_AA, 3); s.erase(np.clip(blur(e, 3.4) * .85, 0, .62))
    if len(up) > 2: s.stroke(up, w, 1.05, "chalk", taper=.01, streak=.15)
    if len(dn) > 2: s.stroke(dn, 3.2, .92, "coal", taper=.03, streak=.2)

def tick(s, q, L=19, where=None):
    s.stroke(s.path(q[0] - L, q[1] + 4, q[0] + L, q[1] - 4, 1.6, 8), 4.4, 1., where or ("chalk" if q[1] < FOLD - 6 else "coal"), taper=.1, streak=.2)

def disc(s, x, y, R, press=1., w=None):
    """Кружок, закрашенный по спирали, как ребёнок красит солнце."""
    r = s.rng; w = w or max(4., R * .44); turns = max(2.2, R / w * 1.25); n = int(26 * turns); a = np.linspace(0, turns * 6.283, n) + r.uniform(0, 6); q = np.linspace(.08, 1, n)**.8 * (R - w * .35)
    q = q * (1 + .10 * wob(r, n, int(turns * 3))); s.stroke(np.stack([x + q * np.cos(a), y + q * np.sin(a) * r.uniform(.92, 1.05)], 1), w, press, taper=.01, streak=.4)

def loop(s, x, y, rx, ry, turns=1., w=4., press=.9, where="coal", drift=.03, n=70):
    r = s.rng; N = int(n * turns); a = np.linspace(0, turns * 6.283, N) + r.uniform(0, 6); k = 1 + drift * np.interp(np.linspace(0, turns, N), np.arange(int(turns) + 3), r.normal(0, 1, int(turns) + 3)) + .020 * wob(r, N, int(turns * 5) + 2) + .008 * wob(r, N, int(turns * 13) + 2)
    s.stroke(np.stack([x + rx * k * np.cos(a) + np.interp(np.linspace(0, 1, N), np.linspace(0, 1, int(turns) + 2), r.normal(0, rx * drift * .5, int(turns) + 2)), y + ry * k * np.sin(a)], 1), w, press, where, taper=.01, streak=.35, dry=.1)

def nights(s, n):
    top, bot = 78, 872; pitch = (bot - top) / max(n - 1, 1); r = s.rng
    for i in range(n):
        k = i / max(n - 1, 1); y = top + (bot - top) * k
        s.stroke(s.path(74 + r.normal(0, 7), y + r.normal(0, 1.6), W - 74 + r.normal(0, 9), y + r.normal(-2, 2.2), 2.4, 46, bow=-3), min(30, pitch * 1.2) * (1 - .6 * k**1.5), 1.02 - .80 * k**1.7, taper=.015, streak=.45, dry=.10)
    s.smear(np.clip(1.1 - (yy - top) / 620, 0, 1) * (yy < FOLD), 60, 5, .55)

def black_suns(s, n):
    r = s.rng; cols = max(1, int(np.ceil(np.sqrt(n * 930 / 800)))); rws = int(np.ceil(n / cols)); cw, ch = 930 / cols, 800 / rws; R = min(cw, ch) * .36
    for i in range(n):
        x, y = 75 + cw * (i % cols + .5) + r.normal(0, cw * .05), 78 + ch * (i // cols + .5) + r.normal(0, ch * .05); disc(s, x, y, R * r.uniform(.86, 1.12), r.uniform(.72, 1.1))
    s.smear((yy < FOLD - 10).astype(np.float32), 16, 7, .42)

def under(s, n):
    """Солнце под горизонтом. По линии — дни до восхода."""
    r = s.rng
    for _ in range(2): s.stroke(s.path(66, 430 + r.normal(0, 4), W - 66, 424 + r.normal(0, 4), 8, 50), 4.6, .9, taper=.02, dry=.25)
    disc(s, 540 + r.normal(0, 30), 662, 168, 1.05, 34); s.smear(((yy > 440) & (yy < FOLD)).astype(np.float32), 30, 16, .5)
    for i in range(min(n, 120)): x = 90 + (W - 180) * (i + .5) / min(n, 120); s.stroke(s.path(x, 414, x + r.normal(0, 2), 414 - r.uniform(20, 40), 1, 8), 3.4, .85, taper=.1)

def coil(s, n):
    """Солнце ходит кругом и не садится: один день — один оборот, рука не отрывается."""
    s.rub = np.maximum(s.rub, np.clip(1 - np.abs(np.hypot((xx - 540) / 330, (yy - 470) / 262) - 1) / .22, 0, 1) * .22)
    loop(s, 540, 470, 318, 252, n, 4.2, .92, drift=.115, n=60)

def thread(s, hours, minutes=0, x=318, up=False):
    dark(s); r = s.rng; Y0, Y1 = 186, 1034; T = hours + minutes / 60; n = 320; t = np.linspace(0, 1, n); m = max(0., (T - 6) / 18)
    xs = x + (556 - x) * t**1.6 + wob(r, n, 7) * 22 * np.sin(np.pi * t)**.8 + wob(r, n, 13) * 2.4 + m * 250 * np.sin(t * 6.283 * 3.5) * np.sin(np.pi * np.clip(t * 1.05, 0, 1))
    p = np.stack([np.clip(xs, 96, W - 96), Y0 + (Y1 - Y0) * t], 1); g = np.exp(-np.hypot(xx - x, yy - Y0) / 62); s.erase(np.clip(g * .62 * (1 + .3 * fbm(r, W, H, 50, 4)), 0, .7)); light_line(s, p)
    L = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))]); L /= L[-1]
    for h in range(1, int(T) + 1): tick(s, p[min(int(np.searchsorted(L, h / T)), n - 1)], 19 if T < 9 else 11)
    for _ in range(5): s.dab(x + r.normal(0, 2.6), Y0 + r.normal(0, 2.6), 8.5, 1.1)

def silence(s, years):
    """Линия обрывается там, где пришёл последний сигнал. Дальше годы без ответа."""
    dark(s); r = s.rng; n = 260; t = np.linspace(0, 1, n); p = np.stack([560 + 300 * t**1.25 + wob(r, n, 8) * 10, 1034 - 880 * t], 1); cut = int(n * .46); light_line(s, p[:cut][::-1])
    for i in range(years):
        k = .50 + .47 * (i + 1) / years; q = p[int((n - 1) * k)]; L = 13; e = np.zeros((H, W), np.float32); cv2.line(e, (int(q[0] - L), int(q[1] + 3)), (int(q[0] + L), int(q[1] - 3)), 1., 4, cv2.LINE_AA)
        s.erase(np.clip(blur(e, 1.6) * (.95 - .55 * i / years), 0, .9)); s.stroke(s.path(q[0] - L, q[1] + 3, q[0] + L, q[1] - 3, 1.2, 7), 2.6, .62 - .42 * i / years, "chalk", taper=.1)
    s.dab(p[-1, 0], p[-1, 1] - 6, 4.2, .8)

def orbit(s, years):
    """Комета прошла дальний край и летит обратно. Засечки — годы, которые ей осталось."""
    r = s.rng; a = np.linspace(0, 2 * np.pi, 361); c, sn = np.cos(-.80), np.sin(-.80); A, B = 470, 118
    f = lambda q: np.stack([552 + A * np.cos(q) * c - B * np.sin(q) * sn, 462 + A * np.cos(q) * sn + B * np.sin(q) * c], 1)  # noqa: E731
    for k in range(2): s.stroke(f(a[::3] + r.uniform(0, 6)) + np.stack([wob(r, 121, 14), wob(r, 121, 14)], 1) * 7, 5.6, 1.0 - .38 * k, taper=.004, streak=.42, dry=.22)
    fx, fy = 552 - (A - 16) * c, 462 - (A - 16) * sn; disc(s, fx + 12 * c, fy + 12 * sn, 21, 1.1, 8)
    for i in range(years):
        q = .20 + (np.pi - .34) * (i + 1) / years; u, v = f(np.array([q]))[0], f(np.array([q + .02]))[0]; d = (v - u) / (np.hypot(*(v - u)) + 1e-6); s.stroke(s.path(u[0] - d[1] * 13, u[1] + d[0] * 13, u[0] + d[1] * 13, u[1] - d[0] * 13, 1, 7), 4.4, 1.1, taper=.06, streak=.2)
    u = f(np.array([.16]))[0]; disc(s, u[0], u[1], 12, 1.1, 6); s.smear((yy < FOLD - 10).astype(np.float32), 22, 9, .35)

def moon(s, loops, R=262, x=560, y=468):
    dark(s); r = s.rng; m = 1 / (1 + np.exp(np.clip((np.hypot(xx - x, (yy - y) * 1.02) - R) / 7 + fbm(r, W, H, 90, 4) * .9, -40, 40))); g = np.exp(-np.maximum(np.hypot(xx - x, yy - y) - R, 0) / 60)
    s.erase(np.clip(g * .38, 0, .5)); s.erase(np.clip(m * (.95 - .10 * np.maximum(fbm(r, W, H, 150, 4), 0)), 0, .97)); s.rub = np.maximum(s.rub, m * np.clip(blur(np.maximum(fbm(r, W, H, 230, 4), 0), 30) * .34 - .06, 0, .30))
    s.chalk = np.maximum(s.chalk, m * np.clip(.30 + .16 * fbm(r, W, H, 200, 3) - s.rub, 0, .44)); loop(s, x, y, R, R * .985, loops, 5.4, 1.05, drift=.034)

def magnetogram(s, hours, kp):
    """Лента самописца: час — строка."""
    r = s.rng; n = 260; t = np.linspace(0, 1, n)
    for i in range(hours):
        k = (i + .5) / hours; amp = 8 + 74 * k**1.6 * kp / 6; e = np.clip(np.sin(np.pi * np.clip(t * 1.1 - .05, 0, 1)), 0, 1)**.6
        y = 120 + 700 * k + e * amp * (.62 * wob(r, n, 16) + .55 * wob(r, n, 46) + .30 * r.normal(0, 1, n)); s.stroke(np.stack([74 + (W - 148) * t + r.normal(0, 4), y], 1), 5.4, 1.12, taper=.01, streak=.15, dry=.10)
    s.smear((yy < FOLD - 8).astype(np.float32), 30, 10, .45)

def wind(s, n):
    r = s.rng; cx, cy, R = 720, 470, 40
    for i in range(n):
        y = 92 + 770 * (i + .5) / n + r.normal(0, 3); x0 = r.uniform(60, 260); x1 = r.uniform(780, W - 60); t = np.linspace(0, 1, 60); X = x0 + (x1 - x0) * t; d = y - cy; push = np.sign(d or 1) * np.exp(-np.abs(d) / 95) * 78 / (1 + np.exp(-(X - (cx - 92)) / 34))
        s.stroke(np.stack([X, y + push * (1 - .35 * np.clip((X - cx) / 300, 0, 1)) + wob(r, 60) * 3], 1), r.uniform(2.6, 5.4), r.uniform(.5, .95), taper=.12, dry=.2)
    loop(s, cx, cy, R, R, 3, 4.4, 1., drift=.05)

def waves(s, h, rows_n, shore=True):
    r = s.rng; n = 160; t = np.linspace(0, 1, n)
    if shore: s.stroke(s.path(700, 118, 906, 113, 5, 20), 6, .95, taper=.15)
    for i in range(rows_n):
        k = (i + 1) / rows_n; y = 190 + 640 * k**1.25 - 20; A = (7 + 46 * k) * min(1.5, h / 3.2); f = 9 - 5.2 * k; ph = r.uniform(0, 6); q = t * 6.283 * f + ph + .5 * wob(r, n, 8); Y = y - A * (np.abs(np.sin(q / 2))**.8 * 1.5 - .8) + wob(r, n, 9) * 3
        P = np.stack([64 + (W - 128) * t, Y], 1); s.stroke(P, 3 + 5 * k, .55 + .4 * k, taper=.01, dry=.15)
        for j in range(3): s.stroke(P[int(r.uniform(0, 50)):int(r.uniform(90, n))] + [0, (j + 1) * (5 + 9 * k)], 3 + 4 * k, .5 - .12 * j, taper=.1, dry=.4)
    s.smear((yy < FOLD - 6).astype(np.float32), 40, 6, .6)

def between(s, sec):
    r = s.rng
    for y in (230, 720): waves_line(s, y, 54)
    for i in range(sec): y = 300 + 340 * (i + .5) / sec; s.stroke(s.path(488 + r.normal(0, 9), y, 592 + r.normal(0, 9), y - 5, 2, 12), 5.5, .85, taper=.08)

def waves_line(s, y, A):
    r = s.rng; n = 160; t = np.linspace(0, 1, n)
    for j in range(4): q = t * 6.283 * 4 + .3 + .4 * wob(r, n, 8); s.stroke(np.stack([64 + (W - 128) * t, y + j * 13 - A * (np.abs(np.sin(q / 2))**.8 * 1.5 - .8)], 1), 7 - j, .95 - .2 * j, taper=.01, dry=.15 + .1 * j)

def flow(s, v):
    r = s.rng; n = int(np.clip(round(v * 24), 8, 60)); t = np.linspace(0, 1, 90)
    for i in range(n):
        y = 90 + 770 * (i + .5) / n; s.stroke(np.stack([60 + (W - 120) * t, y + 46 * np.sin(t * 5.2 + i * .07) + 20 * np.sin(t * 11 + i * .16) + wob(r, 90) * 3], 1), r.uniform(3, 7), r.uniform(.5, 1.), taper=.02, dry=.2)
    s.smear((yy < FOLD - 6).astype(np.float32), 44, 8, .5)

def frost(s, n):
    """Мороз: от нуля вниз, градус — ступень. Чем ниже, тем темнее."""
    r = s.rng
    for _ in range(2): s.stroke(s.path(66, 104 + r.normal(0, 3), W - 66, 98 + r.normal(0, 3), 6, 50), 5, .95, taper=.02, dry=.2)
    p = min(30, 730 / n)
    for i in range(n):
        k = (i + 1) / n; L = 118 + r.normal(0, 13) + (46 if (i + 1) % 10 == 0 else 0); y = 112 + p * (i + 1)
        s.stroke(s.path(540 - L, y + r.normal(0, 1.8), 540 + L, y + r.normal(-2, 1.8), 2.2, 20), min(14, p * .62) * (.6 + .5 * k), .55 + .55 * k, taper=.05, streak=.45)
    s.smear(((yy > 110) & (yy < FOLD - 8)).astype(np.float32), 34, 8, .5)

def rain(s, n):
    """Дождь нарисован и стёрт."""
    r = s.rng; cols = max(4, int(np.ceil(np.sqrt(n * 1.9)))); rws = int(np.ceil(n / cols)); cw, ch = 930 / cols, 740 / rws
    for i in range(n):
        x = 100 + (i % cols) * cw + r.normal(0, 13) + (i // cols % 2) * 30; y = 112 + (i // cols) * ch + r.normal(0, 15); s.stroke(s.path(x, y, x - 13 + r.normal(0, 4), y + ch * r.uniform(.44, .78), 2., 18), 7.5, .95, taper=.12)
    c = s.coal.copy(); hand = np.zeros((H, W), np.float32)
    for y in range(120, 860, 92): cv2.polylines(hand, [(s.path(40, y + r.normal(0, 14), W - 40, y - 26 + r.normal(0, 14), 9, 30) * 8).astype(np.int32)], False, float(r.uniform(.86, 1.)), int(r.uniform(74, 104)), cv2.LINE_AA, 3)
    hand = blur(hand, 5) * (yy < FOLD - 22); s.smear(hand, 44, 7, .85); s.coal *= 1 - np.clip(hand * .97, 0, 1); s.coal = np.maximum(s.coal, c * .33 * (yy < FOLD)); s.rub = np.maximum(s.rub * .8, blur(c, 38, 7) * hand * .30)
    for _ in range(3): s.stroke(s.path(64 + r.normal(0, 14), 866 + r.normal(0, 5), W - 66 + r.normal(0, 14), 854 + r.normal(0, 5), 10, 50), 4.4, .85, taper=.02, dry=.3)

def quake(s, mag, depth):
    r = s.rng; y = 250 + 470 * min(1., depth / 650); x = 540 + r.normal(0, 60)
    for _ in range(2): s.stroke(s.path(66, 176 + r.normal(0, 4), W - 66, 170 + r.normal(0, 4), 6, 50), 4.6, .9, taper=.02, dry=.2)
    for i in range(1, int(round(mag)) + 1):
        for _ in range(2): loop(s, x, y, 74 * i, 66 * i, .93, 7.5 - i, .95 - .11 * i, drift=.03)
    disc(s, x, y, 24, 1.1, 9); s.coal *= 1 - .92 * (yy < 166); s.smear(((yy > 180) & (yy < FOLD - 8)).astype(np.float32), 30, 14, .5)

def flyby(s, n=1):
    dark(s); r = s.rng; m = np.exp(-np.maximum(np.hypot(xx - 420, yy - 520) - 96, 0) / 6); s.erase(np.clip(m * .9, 0, .92)); loop(s, 420, 520, 98, 98, 3, 4, .9)
    t = np.linspace(0, 1, 120); light_line(s, np.stack([140 + 800 * t, 210 + 150 * t + 260 * t**3 + wob(r, 120) * 5], 1)); s.dab(866, 612, 8, 1.1)

def near_sun(s, n):
    disc(s, 540, 470, 120, 1.05, 30)
    for i in range(n): loop(s, 540, 470, 158 + 250 * (i + 1) / n, 150 + 215 * (i + 1) / n, .96, 4, .85 - .5 * i / n, drift=.02)
    s.smear((yy < FOLD - 8).astype(np.float32), 22, 14, .4)

def strokes(s, n):
    r = s.rng; n = int(np.clip(n, 1, 120)); cols = int(np.ceil(np.sqrt(n * 2.2))); rws = int(np.ceil(n / cols)); cw, ch = 900 / cols, 770 / rws
    for i in range(n): x, y = 100 + cw * (i % cols + .4) + r.normal(0, 5), 92 + ch * (i // cols) + r.normal(0, 7); s.stroke(s.path(x, y, x - 8 + r.normal(0, 4), y + ch * .74, 2, 18), min(16, cw * .3), .95, taper=.06)
    s.smear((yy < FOLD - 8).astype(np.float32), 24, 9, .4)


# ---------- здесь ----------

WX, WY = 560, 1108

def here(s, id, n, alt):
    """Окно всегда на одном месте. Ночью горит, днём тёмное. alt — высота Солнца в Москве."""
    r = s.rng; night, lamp = alt < -7, float(np.clip((1.5 - alt) / 5, 0, 1)); low = yy > FOLD + 6
    if id == "here_snow":
        if night: s.scribble(72, 922, W - 72, 1282, 30, 20, .92, -.42); s.scribble(72, 922, W - 72, 1282, 26, 27, .70, .30); s.smear(low.astype(np.float32), 30, 12, .72)
        else: s.scribble(72, 922, W - 72, 1282, 30, 26, .62, -.42); s.smear(low.astype(np.float32), 34, 16, .9)
    elif night:
        s.rub = np.maximum(s.rub, s.blob(WX, 1130, 330, 150, .20) * .80 * (.82 + .16 * fbm(r, W, H, 90, 4)) * low); s.scribble(236, 992, 888, 1236, 24, 22, .72, -.40); s.scribble(300, 1000, 840, 1230, 22, 34, .5, .5)
    else:
        k = float(np.clip((6 - alt) / 14, 0, 1)); s.rub = np.maximum(s.rub, s.blob(WX, 1190, 420, 60, .5) * (.20 + .30 * k) * low)
        if k > .5: s.scribble(300, 1010, 830, 1210, 22, 34, .40 * k + .16, -.40)
    if id == "here_overcast":
        for i in range(min(n, 110)): x = r.uniform(60, 760); y = 934 + 88 * r.uniform(0, 1); s.stroke(s.path(x, y, x + r.uniform(110, 320), y + r.normal(0, 5), 4, 18), 7, .42, taper=.2)
        s.smear(((yy > 920) & (yy < 1046)).astype(np.float32), 60, 9, .9)
    if id == "here_moon_hidden":
        s.scribble(676, 940, 914, 1060, 20, 17, .72, -.25, ragged=12); loop(s, 792, 996, 38, 38, 1.6, 4.4, .62, 'chalk'); s.smear(((np.hypot((xx - 792) / 150, (yy - 992) / 84)) < 1).astype(np.float32), 30, 8, .8)
    s.window(WX, WY, lit=lamp if lamp > .08 else 0, glow=.9 if night else .45)
    ground = lambda y=1196, p=.85: s.stroke(s.path(96, y, W - 90, y - 8, 7, 50), 4.6, p, taper=.03, dry=.2)  # noqa: E731
    if id in ("here_to_sunrise", "here_to_sunset", "here_night", "here_night_was"):
        for i in range(min(n, 20)): p = 15 if n < 8 else 72 / n; s.stroke(s.path(236 + r.normal(0, 8), 1244 + i * p, 886 + r.normal(0, 8), 1241 + i * p, 2.2, 40), 5.5 if n < 8 else 3.4, .92 - .3 * i / max(n, 1), taper=.03)
    elif id == "here_sunless":
        for i in range(min(n, 40)): p = min(40, 640 / n); x = WX - p * (min(n, 40) - 1) / 2 + i * p + r.normal(0, 3); s.stroke(s.path(x, 1236 + r.normal(0, 5), x - 5, 1296 + r.normal(0, 6), 2., 14), 8.5, 1.05, taper=.05)
    elif id == "here_day_gain":
        for i in range(min(n, 60)): x = 150 + 800 * (i + .5) / n; (s.dab if night else lambda a, b, q, p: disc(s, a, b, q * .9, .9, 4))(x + r.normal(0, 3), 1262 + r.normal(0, 5), 6.4, 1.05)
        ground(1222, .75)
    elif id == "here_noon":
        ground(1206); t = np.linspace(0, np.pi, 40); hgt = 150 * n / 34.7; q = np.stack([250 + 620 * (1 - np.cos(t)) / 2 + 60, 1198 - hgt * 1.7 * np.sin(t)], 1)
        for i in range(0, 39, 2): s.stroke(np.linspace(q[i], q[i + 1], 6), 4.6, 1.15, "chalk" if night else "coal", taper=.05, streak=.15)
        x, y = 822, 1198 - hgt * 1.7 * np.sin(np.arccos(1 - 2 * (822 - 310) / 620)); s.erase(np.clip(np.exp(-np.hypot(xx - x, yy - y) / 26) * 1.1, 0, .9)); [s.dab(x + r.normal(0, 2), y + r.normal(0, 2), 13, 1.1) for _ in range(3)]; loop(s, x, y, 19, 19, 1.8, 3, .8)
    elif id == "here_snow":
        hrs = int(np.clip(n, 1, 24))
        for g in range(hrs):
            for _ in range(int((230 + 40 * min(hrs, 8)) / hrs)):
                y = 936 + (g + .5) * 344 / hrs + r.normal(0, 90 / hrs + 8); x = r.uniform(80, W - 80); q = 3.2 + 9.5 * r.uniform(0, 1)**2.6 + 2 * g / hrs
                if 916 < y < 1288 and not (abs(x - WX) < 52 and abs(y - WY) < 70 and r.uniform() < .85): s.dab(x, y, q, r.uniform(.62, 1.15))
    elif id == "here_month_sun":
        ground()
        for i in range(min(n, 30)): x = 806 + (i % 6) * 46 - (0 if n > 3 else -4); y = 1128 - (i // 6) * 46 + r.normal(0, 4); loop(s, x, y, 17, 17, 1.9, 5.2, 1.12, n=30)
    elif id in ("here_sunrise_now", "here_sunrise_was"):
        ground(); x = 826; t = np.linspace(np.pi, 2 * np.pi, 30)
        for k in range(3): s.stroke(np.stack([x + (44 + k * 2) * np.cos(t), 1190 + (44 + k * 2) * np.sin(t)], 1) + r.normal(0, 1.2, (30, 2)), 3.6, .85, taper=.04)
    elif id == "here_wind":
        ground()
        for i in range(min(n, 24)): y = 960 + 34 * i + r.normal(0, 6); s.stroke(s.path(70 + r.uniform(0, 60), y, 430 + r.uniform(0, 60), y - 22, 7, 30), 5, .8, taper=.15, dry=.3)
    elif id == "here_temp":
        ground()
        for i in range(min(n, 40)): x = 190 + i * min(30, 280 / max(n, 1)); s.stroke(s.path(x, 1192, x + r.normal(0, 5), 1192 - r.uniform(30, 58), 2, 9), 4.4, .85, taper=.12)
    elif id == "here_snow_depth":
        for i in range(min(n, 14)): ground(1192 + i * min(15, 90 / n), .9 - .5 * i / n)
    elif id == "here_zero":
        ground(1196); s.stroke(s.path(250, 1090, 430, 1276, 5, 30), 5, .9, taper=.05)
    elif not night: ground()
    else: s.stroke(s.path(236, 1252, 886, 1246, 3, 40), 5, .8, taper=.03)


# ---------- выпуск ----------

def first(text, unit=""):
    """Первое число перед словом: «83 дня» → 83."""
    m = re.search(r"(\d[\d\s\u00a0\u202f]*(?:,\d+)?)[\s\u00a0\u202f]*" + unit, text or "")
    return float(re.sub(r"[\s\u00a0\u202f]", "", m[1]).replace(",", ".")) if m else None

def days_between(a, b): return max(1, int(round(abs((b - a).total_seconds()) / 86400)))

def there(s, id, place, line, basis, at):
    """Какой счёт стоит за строкой «там». Незнакомый факт рисуется просто штрихами."""
    import datetime as dt
    iso = lambda k: dt.datetime.fromisoformat(basis[k])  # noqa: E731
    d = first(line, r"д(?:ень|ня|ней)\b"); hrs, mins = first(line, r"час"), first(line, r"минут")
    if id == "north_pole": return nights(s, days_between(at, iso("until")))
    if id.endswith("_sun") and id != "vostok_sun": return black_suns(s, days_between(iso("since"), at))
    if id.endswith("_today"): return under(s, days_between(at, iso("until")))
    if id in ("vostok_sun", "south_pole"): return coil(s, days_between(iso("since"), at))
    if "light_s" in basis: return thread(s, int(basis["light_s"] // 3600), basis["light_s"] % 3600 / 60)
    if id == "pioneer10_silence": return silence(s, at.year - 2003 - (at.timetuple().tm_yday < 23))
    if id == "halley_return": return orbit(s, int((dt.datetime(2061, 7, 28, tzinfo=at.tzinfo) - at).days // 365.25))
    if id == "moon_closest": m = re.search(r"\b(20\d\d) года", line); return moon(s, int(np.clip(int(m[1]) - at.year if m else 3, 2, 14)))
    if id == "moon_step": moon(s, 2, 220); return loop(s, 590, 452, 236, 236, 1.4, 3, .6, "chalk")
    if id == "sun_near": return near_sun(s, int(np.clip(days_between(at, dt.datetime(at.year + 1, 1, 3, tzinfo=at.tzinfo)), 2, 40)))
    if id == "solar_wind": return wind(s, int(np.clip(round(basis["km_s"] / 10), 12, 90)))
    if id == "magnetic_storm": n = days_h(basis) or 9; return magnetogram(s, int(np.clip(n, 2, 24)), basis.get("kp", 5))
    if id.startswith("flyby"): return flyby(s)
    if id.endswith("_wave"): return waves(s, basis.get("m", 3), int(np.clip(round((basis.get("path_h") or 120) / 24), 3, 9)), bool(basis.get("land")))
    if id.endswith("_period"): return between(s, int(np.clip(round(basis["s"]), 2, 24)))
    if id.endswith("_current"): return flow(s, basis["km_h"])
    if id.endswith("_cold"): return frost(s, int(np.clip(round(abs(basis["c"])), 3, 80)))
    if id == "atacama_dry": return rain(s, int(basis["days"]))
    if id.startswith("quake"): return quake(s, basis["mag"], basis.get("depth_km") or 10)
    return strokes(s, d or hrs or mins or first(line) or 5)

def days_h(basis):
    import datetime as dt
    return round((dt.datetime.fromisoformat(basis["to"]) - dt.datetime.fromisoformat(basis["from"])).total_seconds() / 3600) if "to" in basis else None

def sheet(there_id, place, there_line, here_id, here_line, basis, at, alt, seed="", struck=False):
    s = Sheet(zlib.crc32((seed + there_id + here_id).encode())); there(s, there_id, place, there_line, basis, at)
    s.coal *= yy < FOLD + 26; s.rub *= np.clip((FOLD + 30 - yy) / 26, 0, 1)
    here(s, here_id, int(np.clip(round(first(here_line) or 1), 1, 120)), alt); r = s.rng
    x, y = ((966, 1240), (112, 1244), (118, 92), (968, 92))[int(r.integers(0, 2)) if there_id != "atacama_dry" else 2]; s.thumb(x + r.normal(0, 14), y + r.normal(0, 10), r.uniform(-.6, .6), .32)
    if struck:
        for a, b in (((96, 150), (W - 110, H - 170)), ((W - 120, 130), (120, H - 150))):
            p = s.path(*a, *b, 12, 60, bow=r.normal(0, 26)); s.stroke(p, 19, 1.15, taper=.03, streak=.4); s.stroke(p + [3, 0], 6, .75, 'chalk', taper=.05, streak=.5)
    return s.render()
