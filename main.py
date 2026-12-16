#!/usr/bin/env python3
"""Snowman on his first beach job: an original flat illustration.

A proud snowman ice-cream seller stands behind his beach cart. He has
opened the freezer door in his own belly to show his stock is safe,
while his melting twig arm drips soft-serve into the cone he is
serving. His body is his inventory.

Standard library only, no network. Renders at 2048x2048 and box-
downscales to a 1024x1024 PNG for clean anti-aliased edges.
Deterministic: same bytes on every run.
"""

import struct
import sys
import zlib
from math import cos, pi, sin, sqrt

SIZE = 1024          # final image size
SS = 2               # supersampling factor
W = SIZE * SS        # internal canvas size

# ---------------------------------------------------------------- canvas

class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def set(self, x, y, rgb):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(rgb)

    def blend(self, x, y, rgb, a):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            inv = 1.0 - a
            self.px[i] = int(self.px[i] * inv + rgb[0] * a)
            self.px[i + 1] = int(self.px[i + 1] * inv + rgb[1] * a)
            self.px[i + 2] = int(self.px[i + 2] * inv + rgb[2] * a)

    def span(self, x0, x1, y, rgb):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        row = bytes(rgb) * (x1 - x0 + 1)
        i = (y * self.w + x0) * 3
        self.px[i:i + len(row)] = row

    def rect(self, x0, y0, x1, y1, rgb):
        for y in range(int(y0), int(y1) + 1):
            self.span(int(x0), int(x1), y, rgb)

    def vgradient(self, x0, y0, x1, y1, top, bottom):
        span_h = max(1, y1 - y0)
        for y in range(int(y0), int(y1) + 1):
            t = (y - y0) / span_h
            rgb = tuple(int(top[i] + (bottom[i] - top[i]) * t)
                        for i in range(3))
            self.span(int(x0), int(x1), y, rgb)

    def ellipse(self, cx, cy, rx, ry, rgb):
        y0, y1 = int(cy - ry), int(cy + ry)
        for y in range(y0, y1 + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * sqrt(1 - t * t)
            self.span(int(cx - dx), int(cx + dx), y, rgb)

    def circle(self, cx, cy, r, rgb):
        self.ellipse(cx, cy, r, r, rgb)

    def polygon(self, pts, rgb):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x_a, y_a = pts[i]
                x_b, y_b = pts[(i + 1) % n]
                if y_a == y_b:
                    continue
                if (y_a <= y < y_b) or (y_b <= y < y_a):
                    xs.append(x_a + (y - y_a) * (x_b - x_a) / (y_b - y_a))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(int(xs[i]), int(xs[i + 1]), y, rgb)

    def line(self, x0, y0, x1, y1, width, rgb):
        dist = sqrt((x1 - x0) ** 2 + (y1 - y0) ** 2)
        steps = max(1, int(dist * 2))
        r = width / 2
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, rgb)

    def arc(self, cx, cy, rx, ry, a0, a1, width, rgb):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) * 1.5))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.circle(cx + rx * cos(a), cy + ry * sin(a),
                        width / 2, rgb)

    def rrect(self, x0, y0, x1, y1, r, rgb):
        self.rect(x0 + r, y0, x1 - r, y1, rgb)
        self.rect(x0, y0 + r, x1, y1 - r, rgb)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, rgb)


def C(hexstr):
    return tuple(int(hexstr[i:i + 2], 16) for i in (0, 2, 4))


# palette
SKY_TOP, SKY_BOT = C("2e7fd9"), C("a8dcf5")
SEA_TOP, SEA_BOT = C("0e7d99"), C("27b3b8")
SAND_TOP, SAND_BOT = C("f7dc9a"), C("f2c877")
WHITE, SNOW_SH = C("ffffff"), C("e6f3fc")
OUTLINE = C("7fb2d9")
RED, RED_DK = C("e63946"), C("c1273a")
TEAL, TEAL_DK = C("0f7d8c"), C("0a4d63")
CREAM = C("fff6e3")
BROWN, BROWN_DK = C("8a5a33"), C("6b4125")
CONE_TAN, CONE_DK = C("e0a458"), C("b97c35")
PINK, PINK_DK = C("ff9eb5"), C("f26d8d")
INK = C("22303c")


def s(v):
    """Scale a 1024-space coordinate to the internal canvas."""
    return v * SS


# ---------------------------------------------------------------- pieces

def draw_cone(cv, cx, top_y, w, h, scoop, cherry=True):
    """Ice-cream cone: scoop circle on a waffle triangle."""
    r = w / 2
    cv.polygon([(s(cx - r * 0.82), s(top_y + r * 0.55)),
                (s(cx + r * 0.82), s(top_y + r * 0.55)),
                (s(cx), s(top_y + h))], CONE_TAN)
    # waffle crosshatch
    for t in (0.25, 0.5, 0.75):
        y = top_y + r * 0.55 + (h - r * 0.55) * t
        half = r * 0.82 * (1 - t)
        cv.line(s(cx - half), s(y), s(cx + half), s(y), s(3), CONE_DK)
    cv.circle(s(cx), s(top_y + r * 0.45), s(r), scoop)
    cv.circle(s(cx - r * 0.35), s(top_y + r * 0.15), s(r * 0.28),
              tuple(min(255, c + 45) for c in scoop))
    if cherry:
        cv.circle(s(cx + r * 0.25), s(top_y - r * 0.28), s(r * 0.22), RED)


def draw_soft_serve(cv, cx, base_y, w, h):
    """Pink/white swirled soft-serve stack sitting on base_y."""
    layers = 4
    for i in range(layers):
        t = i / layers
        lw = w * (1 - 0.62 * t)
        ly = base_y - h * t
        col = PINK if i % 2 == 0 else WHITE
        cv.ellipse(s(cx), s(ly), s(lw / 2), s(h * 0.30), col)
        cv.ellipse(s(cx - lw * 0.18), s(ly - h * 0.05),
                   s(lw * 0.30), s(h * 0.16),
                   PINK_DK if i % 2 == 0 else SNOW_SH)
    # curl tip
    cv.circle(s(cx + w * 0.10), s(base_y - h * 1.02), s(w * 0.13), PINK)


def draw_twig(cv, pts, width=11):
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        cv.line(s(x0), s(y0), s(x1), s(y1), s(width), BROWN_DK)
        cv.line(s(x0), s(y0 - 2), s(x1), s(y1 - 2), s(width * 0.45), BROWN)


# ---------------------------------------------------------------- scene

def render():
    cv = Canvas(W, W)

    # --- sky, sun, clouds, gulls
    cv.vgradient(0, 0, W - 1, s(400), SKY_TOP, SKY_BOT)
    cv.circle(s(905), s(105), s(58), C("ffd93b"))
    cv.circle(s(905), s(105), s(44), C("ffe873"))
    for cx, cy, sc in ((150, 95, 1.0), (640, 70, 0.75)):
        for dx, dy, r in ((-55, 8, 34), (0, -12, 46), (58, 6, 36),
                          (0, 14, 40)):
            cv.circle(s(cx + dx * sc), s(cy + dy * sc), s(r * sc), WHITE)
    for cx, cy in ((300, 150), (395, 118), (735, 175)):
        cv.arc(s(cx - 20), s(cy), s(20), s(13), pi * 1.08, pi * 1.92,
               s(5), INK)
        cv.arc(s(cx + 20), s(cy), s(20), s(13), pi * 1.08, pi * 1.92,
               s(5), INK)

    # --- sea + waves + foam shoreline
    cv.vgradient(0, s(372), W - 1, s(600), SEA_TOP, SEA_BOT)
    for i, (wx, wy, wl) in enumerate(((70, 430, 90), (880, 455, 80),
                                      (120, 520, 110), (850, 545, 100),
                                      (60, 480, 60), (930, 405, 55))):
        cv.arc(s(wx), s(wy), s(wl / 2), s(13), pi * 1.05, pi * 1.95,
               s(7), C("d8f6f7"))
    cv.ellipse(s(512), s(612), s(560), s(42), C("eafcfb"))
    cv.ellipse(s(512), s(626), s(560), s(40), SAND_TOP)

    # --- sand
    cv.vgradient(0, s(620), W - 1, W - 1, SAND_TOP, SAND_BOT)
    for dx, dy in ((90, 700), (950, 720), (140, 880), (905, 900),
                   (70, 790), (965, 815)):
        cv.ellipse(s(dx), s(dy), s(26), s(7), C("eab96e"))
    # starfish, bottom corners
    for cx, cy, col in ((92, 862, C("ff8c42")), (938, 858, PINK_DK)):
        for k in range(5):
            a = -pi / 2 + k * 2 * pi / 5
            cv.line(s(cx), s(cy), s(cx + 26 * cos(a)), s(cy + 26 * sin(a)),
                    s(19), col)
        cv.circle(s(cx), s(cy), s(11), col)

    # --- stall poles + striped awning (behind snowman head)
    for px in (128, 896):
        cv.rect(s(px - 9), s(150), s(px + 9), s(830), BROWN)
        cv.rect(s(px - 9), s(150), s(px - 2), s(830), C("a9744a"))
    awn_x0, awn_x1, awn_y0, awn_y1 = 88, 936, 52, 150
    stripe_w = (awn_x1 - awn_x0) / 12
    for i in range(12):
        col = RED if i % 2 == 0 else CREAM
        cv.rect(s(awn_x0 + i * stripe_w), s(awn_y0),
                s(awn_x0 + (i + 1) * stripe_w), s(awn_y1), col)
        cv.circle(s(awn_x0 + (i + 0.5) * stripe_w), s(awn_y1),
                  s(stripe_w / 2), col)  # scalloped edge
    cv.rect(s(awn_x0), s(awn_y0), s(awn_x1), s(awn_y0 + 10), RED_DK)

    # --- puddles peeking beside the cart (he is "not" melting)
    for cx in (150, 878):
        cv.ellipse(s(cx), s(952), s(88), s(20), C("a8dcf5"))
        cv.ellipse(s(cx - 20), s(946), s(38), s(9), C("d8f2fd"))

    # --- snowman body (big, centre)
    bx, by, brx, bry = 512, 615, 238, 262
    cv.ellipse(s(bx + 8), s(by + 10), s(brx), s(bry), OUTLINE)
    cv.ellipse(s(bx), s(by), s(brx), s(bry), WHITE)
    cv.ellipse(s(bx + brx * 0.55), s(by + bry * 0.25),
               s(brx * 0.42), s(bry * 0.62), SNOW_SH)
    cv.ellipse(s(bx - brx * 0.30), s(by - bry * 0.45),
               s(brx * 0.45), s(bry * 0.35), WHITE)

    # left arm waving proudly (viewer left)
    draw_twig(cv, [(330, 540), (238, 462), (196, 378)])
    draw_twig(cv, [(196, 378), (158, 330)], 8)
    draw_twig(cv, [(196, 378), (200, 322)], 8)
    draw_twig(cv, [(196, 378), (238, 338)], 8)
    # melt drip off waving hand
    cv.ellipse(s(172), s(408), s(9), s(16), C("bfe6fb"))
    cv.circle(s(172), s(392), s(7), C("bfe6fb"))

    # --- freezer door in the belly (the joke): open panel, then cavity
    fx0, fy0, fx1, fy1 = 398, 492, 638, 748
    # open door panel swung to the left, in perspective
    cv.polygon([(s(fx0), s(fy0)), (s(fx0 - 104), s(fy0 + 44)),
                (s(fx0 - 104), s(fy1 - 20)), (s(fx0), s(fy1))], TEAL)
    cv.polygon([(s(fx0 - 12), s(fy0 + 16)), (s(fx0 - 92), s(fy0 + 54)),
                (s(fx0 - 92), s(fy1 - 34)), (s(fx0 - 12), s(fy1 - 16))],
               C("dff4fb"))
    cv.line(s(fx0 - 84), s(600), s(fx0 - 84), s(668), s(13), RED)
    # cavity
    cv.rrect(s(fx0 - 14), s(fy0 - 14), s(fx1 + 14), s(fy1 + 14), s(34), RED)
    cv.rrect(s(fx0), s(fy0), s(fx1), s(fy1), s(24), TEAL_DK)
    cv.rrect(s(fx0 + 12), s(fy0 + 12), s(fx1 - 12), s(fy1 - 12), s(18),
             C("11677d"))
    # frost sparkles
    for dx, dy in ((30, 34), (205, 30), (118, 22), (36, 228), (200, 232)):
        cx, cy = fx0 + dx, fy0 + dy
        cv.line(s(cx - 9), s(cy), s(cx + 9), s(cy), s(4), C("cdeffb"))
        cv.line(s(cx), s(cy - 9), s(cx), s(cy + 9), s(4), C("cdeffb"))
    # shelves of cones: 3 x 2, big and colourful
    scoops = [PINK_DK, C("7fd8a4"), C("ffd93b"),
              C("6db3f2"), C("b388eb"), C("ff8c42")]
    for row in range(2):
        shelf_y = fy0 + 128 + row * 122
        cv.rect(s(fx0 + 16), s(shelf_y), s(fx1 - 16), s(shelf_y + 10),
                C("cdeffb"))
        for col_i in range(3):
            cx = fx0 + 58 + col_i * 72
            draw_cone(cv, cx, shelf_y - 104, 62, 104,
                      scoops[row * 3 + col_i])

    # --- right arm serving: twig fingers melt into soft-serve cone
    draw_twig(cv, [(688, 545), (792, 452), (838, 392)])
    draw_twig(cv, [(838, 392), (806, 338)], 8)
    draw_twig(cv, [(838, 392), (852, 330)], 8)
    draw_twig(cv, [(838, 392), (892, 352)], 8)
    # melt droplets falling from fingers into the swirl
    for dy, r, col in ((402, 13, PINK), (426, 10, WHITE), (448, 14, PINK)):
        cv.ellipse(s(838), s(dy), s(r * 0.72), s(r), col)
    cv.ellipse(s(806), s(430), s(8), s(15), C("ffd7e2"))
    cv.ellipse(s(872), s(418), s(8), s(15), C("bfe6fb"))
    # cone being served, swirl on top, twig fingers gripping it
    draw_cone(cv, 838, 560, 96, 150, PINK, cherry=False)
    draw_soft_serve(cv, 838, 566, 118, 118)
    draw_twig(cv, [(790, 596), (820, 626)], 8)
    draw_twig(cv, [(886, 596), (856, 626)], 8)

    # --- head
    hx, hy, hr = 512, 322, 138
    cv.circle(s(hx + 7), s(hy + 9), s(hr), OUTLINE)
    cv.circle(s(hx), s(hy), s(hr), WHITE)
    cv.ellipse(s(hx + hr * 0.55), s(hy + hr * 0.30),
               s(hr * 0.40), s(hr * 0.58), SNOW_SH)
    cv.ellipse(s(hx - hr * 0.32), s(hy - hr * 0.42),
               s(hr * 0.42), s(hr * 0.32), WHITE)
    # melt drip on forehead
    cv.ellipse(s(hx + 88), s(hy - 62), s(9), s(20), C("bfe6fb"))
    # cheeks
    cv.ellipse(s(hx - 84), s(hy + 34), s(27), s(17), PINK)
    cv.ellipse(s(hx + 84), s(hy + 34), s(27), s(17), PINK)
    # confident happy eyes (arcs) + brows
    for ex in (hx - 52, hx + 52):
        cv.arc(s(ex), s(hy - 8), s(24), s(20), pi * 1.12, pi * 1.88,
               s(10), INK)
    cv.arc(s(hx - 52), s(hy - 44), s(26), s(14), pi * 1.15, pi * 1.85,
           s(7), BROWN_DK)
    cv.arc(s(hx + 52), s(hy - 44), s(26), s(14), pi * 1.15, pi * 1.85,
           s(7), BROWN_DK)
    # carrot nose
    cv.polygon([(s(hx - 8), s(hy - 2)), (s(hx + 2), s(hy + 34)),
                (s(hx + 116), s(hy + 24))], C("f07d1a"))
    cv.line(s(hx + 34), s(hy + 10), s(hx + 38), s(hy + 26), s(5),
            C("c75e0e"))
    cv.line(s(hx + 62), s(hy + 15), s(hx + 65), s(hy + 26), s(5),
            C("c75e0e"))
    # proud grin
    cv.arc(s(hx - 8), s(hy + 38), s(46), s(34), pi * 0.12, pi * 0.82,
           s(9), INK)
    # straw hat, tilted, red band
    cv.ellipse(s(hx - 6), s(hy - hr + 26), s(168), s(40), C("f2c14e"))
    cv.ellipse(s(hx - 6), s(hy - hr + 18), s(168), s(40), C("ffd93b"))
    cv.ellipse(s(hx - 14), s(hy - hr - 16), s(96), s(58), C("ffd93b"))
    cv.ellipse(s(hx - 14), s(hy - hr + 8), s(97), s(30), RED)
    cv.ellipse(s(hx - 14), s(hy - hr - 30), s(80), s(42), C("ffe873"))

    # --- seller bowtie under the chin
    cv.polygon([(s(512), s(452)), (s(438), s(424)), (s(438), s(480))], RED)
    cv.polygon([(s(512), s(452)), (s(586), s(424)), (s(586), s(480))], RED)
    cv.polygon([(s(512), s(452)), (s(452), s(434)), (s(452), s(470))], RED_DK)
    cv.polygon([(s(512), s(452)), (s(572), s(434)), (s(572), s(470))], RED_DK)
    cv.circle(s(512), s(452), s(19), RED_DK)
    cv.circle(s(512), s(452), s(13), RED)

    # --- cart counter in front (bottom)
    cart_x0, cart_x1, cart_y0, cart_y1 = 168, 856, 796, 936
    cv.rrect(s(cart_x0 - 14), s(cart_y0 - 26), s(cart_x1 + 14),
             s(cart_y0 + 16), s(18), BROWN)
    cv.rrect(s(cart_x0 - 14), s(cart_y0 - 26), s(cart_x1 + 14),
             s(cart_y0 - 8), s(14), C("a9744a"))
    cv.rect(s(cart_x0), s(cart_y0), s(cart_x1), s(cart_y1), CREAM)
    # red/white striped skirt on the cart front
    stripe_w = (cart_x1 - cart_x0) / 10
    for i in range(10):
        if i % 2 == 0:
            cv.rect(s(cart_x0 + i * stripe_w), s(cart_y0 + 62),
                    s(cart_x0 + (i + 1) * stripe_w), s(cart_y1), RED)
    cv.rect(s(cart_x0), s(cart_y0 + 52), s(cart_x1), s(cart_y0 + 62), TEAL)
    # three painted mini cones on the cream band (no text)
    for i, col in enumerate((PINK_DK, C("7fd8a4"), C("ffd93b"))):
        draw_cone(cv, 392 + i * 120, cart_y0 + 6, 34, 46, col)
    # wheels
    for wx in (262, 762):
        cv.circle(s(wx), s(952), s(46), INK)
        cv.circle(s(wx), s(952), s(30), C("e8eef2"))
        cv.circle(s(wx), s(952), s(12), RED)
    # spare cones in a holder on the counter, left
    cv.polygon([(s(214), s(724)), (s(282), s(724)), (s(266), s(782)),
                (s(230), s(782))], TEAL)
    draw_cone(cv, 232, 668, 40, 62, C("7fd8a4"))
    draw_cone(cv, 266, 660, 40, 62, PINK_DK)
    # scoop tubs on the counter, right
    for i, col in enumerate((PINK_DK, C("ffd93b"))):
        tx = 700 + i * 74
        cv.rrect(s(tx), s(742), s(tx + 62), s(786), s(8), C("e8eef2"))
        cv.ellipse(s(tx + 31), s(742), s(31), s(13), col)

    return cv


# ---------------------------------------------------------------- output

def downscale(cv, factor):
    """Box-average downscale by an integer factor. Returns (w, h, bytes)."""
    w, h = cv.w // factor, cv.h // factor
    out = bytearray(w * h * 3)
    n = factor * factor
    src = cv.px
    for y in range(h):
        for x in range(w):
            r = g = b = 0
            for dy in range(factor):
                base = ((y * factor + dy) * cv.w + x * factor) * 3
                for dx in range(factor):
                    i = base + dx * 3
                    r += src[i]
                    g += src[i + 1]
                    b += src[i + 2]
            o = (y * w + x) * 3
            out[o] = r // n
            out[o + 1] = g // n
            out[o + 2] = b // n
    return w, h, bytes(out)


def write_png(path, w, h, rgb):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main(argv):
    out_path = argv[1] if len(argv) > 1 else "/output/entry.png"
    cv = render()
    w, h, rgb = downscale(cv, SS)
    size = write_png(out_path, w, h, rgb)
    print(f"wrote {out_path}: {w}x{h}, {size} bytes")


if __name__ == "__main__":
    main(sys.argv)
