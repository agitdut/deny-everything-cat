#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

A deterministic, standard-library-only program that draws one picture:
a cat caught sitting on a keyboard, one paw raised in denial, the other
still planted on the glowing ENTER key, gibberish already sent to the boss.
Writes /output/entry.png (1024x1024), falling back to ./output/entry.png.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor for anti-aliased edges
SW, SH = W * SS, H * SS

# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self):
        self.px = bytearray(SW * SH * 3)

    def span(self, y, x0, x1, color):
        """Fill a horizontal span on supersampled row y."""
        if y < 0 or y >= SH:
            return
        x0 = max(0, x0)
        x1 = min(SW - 1, x1)
        if x1 < x0:
            return
        i = (y * SW + x0) * 3
        n = x1 - x0 + 1
        self.px[i:i + n * 3] = bytes(color) * n

    def blend_span(self, y, x0, x1, color, alpha):
        if y < 0 or y >= SH:
            return
        x0 = max(0, x0)
        x1 = min(SW - 1, x1)
        if x1 < x0:
            return
        r, g, b = color
        ia = 1.0 - alpha
        base = y * SW * 3
        for x in range(x0, x1 + 1):
            i = base + x * 3
            self.px[i] = int(self.px[i] * ia + r * alpha)
            self.px[i + 1] = int(self.px[i + 1] * ia + g * alpha)
            self.px[i + 2] = int(self.px[i + 2] * ia + b * alpha)

    def rect(self, x, y, w, h, color):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span(yy, int(x * SS), int((x + w) * SS) - 1, color)

    def blend_rect(self, x, y, w, h, color, alpha):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.blend_span(yy, int(x * SS), int((x + w) * SS) - 1, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        y0 = int((cy - ry) * SS)
        y1 = int((cy + ry) * SS)
        for yy in range(y0, y1 + 1):
            t = ((yy / SS) - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            if alpha >= 1.0:
                self.span(yy, int((cx - dx) * SS), int((cx + dx) * SS), color)
            else:
                self.blend_span(yy, int((cx - dx) * SS), int((cx + dx) * SS),
                                color, alpha)

    def rrect(self, x, y, w, h, rad, color):
        rad = min(rad, w / 2, h / 2)
        for yy in range(int(y * SS), int((y + h) * SS)):
            ly = yy / SS - y
            if ly < rad:
                inset = rad - math.sqrt(max(0.0, rad * rad - (rad - ly) ** 2))
            elif ly > h - rad:
                d = ly - (h - rad)
                inset = rad - math.sqrt(max(0.0, rad * rad - d * d))
            else:
                inset = 0.0
            self.span(yy, int((x + inset) * SS), int((x + w - inset) * SS) - 1,
                      color)

    def poly(self, pts, color, alpha=1.0):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
        n = len(pts)
        for yy in range(y0, y1 + 1):
            y = yy / SS
            nodes = []
            for i in range(n):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % n]
                if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                    nodes.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                if alpha >= 1.0:
                    self.span(yy, int(nodes[i] * SS), int(nodes[i + 1] * SS), color)
                else:
                    self.blend_span(yy, int(nodes[i] * SS),
                                    int(nodes[i + 1] * SS), color, alpha)

    def thick_line(self, x1, y1, x2, y2, r, color):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist / (r * 0.4)))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, color)

    def arc(self, cx, cy, rx, ry, a0, a1, r, color):
        steps = 60
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.thick_line(prev[0], prev[1], p[0], p[1], r, color)
            prev = p


# ---------------------------------------------------------------- font 5x7
FONT = {
    'a': ["     ", "     ", " ####", "    #", " ####", "#   #", " ####"],
    'b': ["#    ", "#    ", "#### ", "#   #", "#   #", "#   #", "#### "],
    'c': ["     ", "     ", " ####", "#    ", "#    ", "#    ", " ####"],
    'd': ["    #", "    #", " ####", "#   #", "#   #", "#   #", " ####"],
    'e': ["     ", "     ", " ####", "#   #", "#####", "#    ", " ####"],
    'f': ["  ## ", " #   ", "#### ", " #   ", " #   ", " #   ", " #   "],
    'g': ["     ", " ####", "#   #", "#   #", " ####", "    #", " ####"],
    'h': ["#    ", "#    ", "#### ", "#   #", "#   #", "#   #", "#   #"],
    'i': ["  #  ", "     ", " ##  ", "  #  ", "  #  ", "  #  ", " ### "],
    'j': ["   # ", "     ", "  ## ", "   # ", "   # ", "   # ", "##   "],
    'k': ["#    ", "#    ", "#  # ", "# #  ", "##   ", "# #  ", "#  # "],
    'l': ["##   ", " #   ", " #   ", " #   ", " #   ", " #   ", "###  "],
    'm': ["     ", "     ", "## # ", "# # #", "# # #", "# # #", "# # #"],
    'n': ["     ", "     ", "#### ", "#   #", "#   #", "#   #", "#   #"],
    'o': ["     ", "     ", " ####", "#   #", "#   #", "#   #", " ####"],
    'p': ["     ", "     ", "#### ", "#   #", "#### ", "#    ", "#    "],
    'q': ["     ", "     ", " ####", "#   #", "#   #", " ####", "    #"],
    'r': ["     ", "     ", "# ## ", "##  #", "#    ", "#    ", "#    "],
    's': ["     ", "     ", " ####", "#    ", " ### ", "    #", "#### "],
    't': [" #   ", " #   ", "#### ", " #   ", " #   ", " #  #", "  #  "],
    'u': ["     ", "     ", "#   #", "#   #", "#   #", "#  ##", " ## #"],
    'v': ["     ", "     ", "#   #", "#   #", "#   #", " # # ", "  #  "],
    'w': ["     ", "     ", "#   #", "# # #", "# # #", "# # #", " # # "],
    'x': ["     ", "     ", "#   #", " # # ", "  #  ", " # # ", "#   #"],
    'y': ["     ", "     ", "#   #", "#   #", "#   #", " ####", "    #"],
    'z': ["     ", "     ", "#####", "   # ", "  #  ", " #   ", "#####"],
    'A': [" ### ", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"],
    'B': ["#### ", "#   #", "#   #", "#### ", "#   #", "#   #", "#### "],
    'E': ["#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#####"],
    'N': ["#   #", "##  #", "# # #", "#  ##", "#   #", "#   #", "#   #"],
    'O': [" ### ", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "],
    'R': ["#### ", "#   #", "#   #", "#### ", "# #  ", "#  # ", "#   #"],
    'S': [" ####", "#    ", "#    ", " ### ", "    #", "    #", "#### "],
    'T': ["#####", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  "],
    ';': ["     ", "  #  ", "     ", "     ", "     ", "  #  ", " #   "],
    ':': ["     ", "  #  ", "     ", "     ", "     ", "  #  ", "     "],
    ']': ["  ###", "    #", "    #", "    #", "    #", "    #", "  ###"],
    '[': ["###  ", "#    ", "#    ", "#    ", "#    ", "#    ", "###  "],
    '\\': ["#    ", "#    ", " #   ", "  #  ", "   # ", "    #", "    #"],
    '/': ["    #", "    #", "   # ", "  #  ", " #   ", "#    ", "#    "],
    '.': ["     ", "     ", "     ", "     ", "     ", "     ", "  #  "],
    '!': ["  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "     ", "  #  "],
    ' ': ["     "] * 7,
}


def draw_text(cv, text, x, y, scale, color):
    cx = x
    for ch in text:
        glyph = FONT.get(ch, FONT[' '])
        for row, line in enumerate(glyph):
            for col, bit in enumerate(line):
                if bit == '#':
                    cv.rect(cx + col * scale, y + row * scale, scale, scale,
                            color)
        cx += 6 * scale
    return cx


def text_width(text, scale):
    return len(text) * 6 * scale - scale


# ---------------------------------------------------------------- palette
NAVY_TOP = (26, 34, 66)
NAVY_BOT = (10, 14, 32)
DESK = (96, 62, 40)
DESK_DARK = (74, 47, 30)
SCREEN = (226, 243, 255)
SCREEN_BAR = (178, 216, 246)
INK = (24, 42, 74)
FRAME = (30, 32, 44)
ORANGE = (246, 150, 48)
ORANGE_DARK = (214, 112, 28)
CREAM = (255, 238, 214)
PINK = (250, 150, 165)
KEY = (232, 236, 244)
KEY_EDGE = (168, 178, 198)
KB_BODY = (44, 48, 66)
RED = (232, 48, 56)
GREEN = (38, 176, 92)
YELLOW = (255, 206, 64)
BLACK = (22, 18, 20)
WHITE = (255, 255, 255)


def draw_scene(cv):
    # ---- room: gradient wall, desk band
    for yy in range(SH):
        t = yy / SH
        col = tuple(int(NAVY_TOP[i] + (NAVY_BOT[i] - NAVY_TOP[i]) * t)
                    for i in range(3))
        cv.span(yy, 0, SW - 1, col)
    cv.rect(0, 772, W, H - 772, DESK)
    cv.rect(0, 772, W, 10, DESK_DARK)

    # ---- monitor (right, behind the cat)
    cv.rrect(398, 42, 592, 438, 26, FRAME)
    cv.rrect(426, 70, 536, 382, 12, SCREEN)
    cv.rect(426, 70, 536, 58, SCREEN_BAR)
    cv.ellipse(462, 99, 11, 11, RED)
    cv.ellipse(496, 99, 11, 11, YELLOW)
    cv.ellipse(530, 99, 11, 11, GREEN)
    draw_text(cv, "To: BOSS", 566, 84, 4.4, INK)
    # gibberish the cat typed, big and dark on the bright screen,
    # kept clear of the cat's head so every line reads whole
    draw_text(cv, "asdfghjkl;", 540, 148, 6.8, INK)
    draw_text(cv, "qwertyuiop", 540, 230, 6.8, INK)
    draw_text(cv, "zzzzzzzz", 540, 312, 6.8, INK)
    cv.rect(540 + text_width("zzzzzzzz", 6.8) + 12, 312, 22, 48, INK)
    # the twist: it already sent
    cv.rrect(742, 386, 198, 52, 26, GREEN)
    draw_text(cv, "SENT!", 782, 398, 4.2, WHITE)
    # monitor stand
    cv.poly([(640, 480), (748, 480), (770, 540), (618, 540)], FRAME)
    cv.rrect(560, 534, 268, 22, 10, FRAME)
    # screen glow spilling onto the desk
    cv.ellipse(694, 560, 330, 60, (150, 200, 255), alpha=0.10)

    # ---- keyboard (foreground, wide and bright so it reads at a glance)
    cv.poly([(70, 788), (954, 788), (1002, 990), (22, 990)], KB_BODY)
    cv.poly([(70, 788), (954, 788), (962, 816), (62, 816)], (70, 78, 104))
    key_rows = [(806, 42), (856, 44), (908, 46)]
    for row, (ky, kh) in enumerate(key_rows):
        kx = 96 - row * 10
        while kx < 916:
            kw = 60
            if row == 2 and kx > 620:
                break
            cv.rrect(kx, ky, kw, kh, 8, KEY_EDGE)
            cv.rrect(kx, ky - 6, kw, kh, 8, KEY)
            kx += kw + 15
    # spacebar
    cv.rrect(292, 908, 310, 46, 8, KEY_EDGE)
    cv.rrect(292, 902, 310, 46, 8, KEY)
    # the big red ENTER key under the guilty paw
    cv.rrect(676, 902, 244, 56, 10, (160, 26, 34))
    cv.rrect(676, 894, 244, 56, 10, RED)
    draw_text(cv, "ENTER", 692, 912, 3.1, WHITE)

    # ---- cat shadow on desk/keyboard
    cv.ellipse(340, 952, 300, 52, (0, 0, 0), alpha=0.28)

    # ---- body: a round loaf parked on the keyboard
    cv.ellipse(338, 700, 258, 210, ORANGE)
    cv.ellipse(338, 758, 158, 146, CREAM)
    # sitting feet planted on the keys either side of the belly
    for fx in (168, 508):
        cv.ellipse(fx, 916, 66, 40, ORANGE)
        for tx in (-30, 0, 30):
            cv.arc(fx + tx, 896, 15, 13, math.radians(200),
                   math.radians(340), 5, ORANGE_DARK)
    # tail wrapped around the front of the left foot, cream tip flicking up
    cv.thick_line(96, 872, 66, 940, 30, ORANGE)
    cv.thick_line(66, 940, 150, 966, 30, ORANGE)
    cv.thick_line(150, 966, 252, 958, 28, ORANGE)
    for (tx, ty) in [(92, 952), (196, 964)]:
        cv.thick_line(tx, ty - 24, tx + 10, ty + 22, 10, ORANGE_DARK)
    cv.ellipse(272, 954, 32, 26, CREAM)
    # haunch stripes
    for i, (sx, sy) in enumerate([(150, 700), (138, 762), (526, 700),
                                  (538, 762)]):
        cv.arc(sx, sy, 44, 30, math.radians(200), math.radians(340), 9,
               ORANGE_DARK)

    # ---- guilty arm reaching right, paw planted on ENTER
    cv.thick_line(520, 676, 716, 850, 52, ORANGE)
    cv.thick_line(652, 800, 716, 850, 50, ORANGE)
    # click starburst where the paw lands
    cx, cy = 860, 902
    for k in range(8):
        a = k * math.pi / 4 + 0.39
        cv.thick_line(cx + 58 * math.cos(a), cy + 46 * math.sin(a),
                      cx + 96 * math.cos(a), cy + 76 * math.sin(a), 9,
                      YELLOW)
    cv.ellipse(cx, cy, 64, 48, ORANGE)
    cv.ellipse(cx, cy + 8, 50, 37, ORANGE)
    for tx in (-34, 0, 34):
        cv.arc(cx + tx, cy - 24, 16, 14, math.radians(200),
               math.radians(340), 5, ORANGE_DARK)

    # ---- head, turned to camera, caught mid-crime
    # ears (left one flopped outward)
    cv.poly([(196, 300), (168, 148), (300, 212)], ORANGE)
    cv.poly([(206, 272), (192, 186), (268, 222)], PINK)
    cv.poly([(452, 300), (492, 140), (356, 212)], ORANGE)
    cv.poly([(444, 272), (464, 182), (388, 222)], PINK)
    cv.ellipse(328, 398, 196, 182, ORANGE)
    # muzzle
    cv.ellipse(328, 492, 104, 72, CREAM)
    # forehead stripes
    for sx in (268, 328, 388):
        cv.thick_line(sx, 232, sx + (sx - 328) // 6, 292, 10, ORANGE_DARK)
    # cheek stripes
    for (sx, sy, ex) in [(152, 430, 208), (158, 478, 212), (504, 430, 448),
                         (498, 478, 444)]:
        cv.thick_line(sx, sy, ex, sy + 6, 8, ORANGE_DARK)

    # innocent wide eyes, pupils huge, glancing at the viewer
    for ex in (252, 404):
        cv.ellipse(ex, 398, 52, 60, WHITE)
        cv.ellipse(ex, 404, 34, 44, BLACK)
        cv.ellipse(ex - 13, 382, 12, 12, WHITE)
        cv.ellipse(ex + 14, 424, 6, 6, WHITE)
    # raised worried brows, inner ends up: the denial face
    cv.thick_line(206, 322, 292, 300, 11, ORANGE_DARK)
    cv.thick_line(450, 322, 364, 300, 11, ORANGE_DARK)

    # nose + small guilty "o" mouth
    cv.poly([(308, 470), (348, 470), (328, 492)], PINK)
    cv.ellipse(328, 524, 17, 21, (120, 52, 52))
    cv.ellipse(328, 530, 10, 12, (196, 96, 96))

    # whiskers
    for (x1, y1, x2, y2) in [(232, 486, 116, 462), (230, 508, 118, 510),
                             (424, 486, 540, 462), (426, 508, 538, 510)]:
        cv.thick_line(x1, y1, x2, y2, 4, WHITE)
    # blush
    cv.ellipse(196, 492, 34, 18, PINK, alpha=0.55)
    cv.ellipse(460, 492, 34, 18, PINK, alpha=0.55)

    # ---- denying paw raised beside the face, toe beans to camera,
    # drawn last so it waves in front of the cheek: "not me!"
    cv.thick_line(206, 672, 116, 512, 50, ORANGE)
    cv.ellipse(108, 448, 64, 74, ORANGE)
    cv.ellipse(108, 470, 31, 27, PINK)
    for (tx, ty) in [(60, 404), (94, 386), (130, 386), (158, 410)]:
        cv.ellipse(tx, ty, 14, 18, PINK)
    # denial motion arcs hugging the raised paw
    cv.arc(108, 448, 80, 96, math.radians(138), math.radians(224), 7, WHITE)
    cv.arc(108, 448, 98, 120, math.radians(146), math.radians(216), 7, WHITE)

    # sweat drop of pure innocence, clear of the screen text
    cv.poly([(132, 196), (108, 248), (156, 248)], (140, 210, 255))
    cv.ellipse(132, 248, 25, 22, (140, 210, 255))
    cv.ellipse(123, 242, 7, 9, WHITE)


# ---------------------------------------------------------------- output
def downsample(cv):
    """Box-downsample the supersampled canvas to W x H RGB rows."""
    rows = []
    px = cv.px
    for y in range(H):
        row = bytearray(W * 3)
        base0 = (2 * y) * SW * 3
        base1 = (2 * y + 1) * SW * 3
        for x in range(W):
            i0 = base0 + 6 * x
            i1 = base1 + 6 * x
            j = 3 * x
            row[j] = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2
            row[j + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4]) >> 2
            row[j + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5]) >> 2
        rows.append(bytes(row))
    return rows


def png_bytes(rows):
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    cv = Canvas()
    draw_scene(cv)
    data = png_bytes(downsample(cv))
    for path in ("/output/entry.png", "output/entry.png"):
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(data)
            print(f"wrote {path} ({len(data)} bytes)")
            return
        except OSError:
            continue
    raise SystemExit("could not write entry.png")


if __name__ == "__main__":
    main()
