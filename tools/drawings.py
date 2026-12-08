"""
THE GOVERNOR — procedural 1-bit drawings.

Style rules (from the brief): pure black and white on transparent, small pixel
grid scaled up nearest-neighbour; forms built from ellipses, discs, rectangles
and tapering tubes; mirrored then broken once; each shape a solid black
silhouette with a 1px white outline; holes punched through; ONE shading mode
per drawing (rim / inverse / hatch / contour); white or black detail marks on top.

Each drawing belongs to one of the narration's linking words, so the site can
summon the right one. Output: media/drawings/<tag>_<n>.png at native size,
plus a contact sheet for checking.
"""
import numpy as np, json, os, math, random, sys
from PIL import Image, ImageDraw
from scipy import ndimage

N = 64                                   # native grid per drawing
OUT = sys.argv[1] if len(sys.argv) > 1 else "media/drawings"
os.makedirs(OUT, exist_ok=True)
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 + 1 / 32
YY, XX = np.mgrid[0:N, 0:N]
BAY = BAYER[YY % 4, XX % 4]

# ---------------- primitives (return boolean masks) ----------------
def ellipse(cx, cy, rx, ry, rot=0):
    x, y = XX - cx, YY - cy
    if rot:
        c, s = math.cos(rot), math.sin(rot); x, y = c * x + s * y, -s * x + c * y
    return (x / max(rx, .5)) ** 2 + (y / max(ry, .5)) ** 2 <= 1
def disc(cx, cy, r): return ellipse(cx, cy, r, r)
def rect(x0, y0, x1, y1): return (XX >= x0) & (XX <= x1) & (YY >= y0) & (YY <= y1)
def poly(pts):
    im = Image.new("L", (N, N), 0); ImageDraw.Draw(im).polygon([tuple(p) for p in pts], fill=255)
    return np.array(im) > 0
def tube(pts, r0, r1=None):
    """thick stroke along a path whose radius tapers from r0 to r1"""
    r1 = r0 if r1 is None else r1
    pts = np.array(pts, float); m = np.zeros((N, N), bool)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1); total = seg.sum() or 1; acc = 0
    for (a, b), L in zip(zip(pts[:-1], pts[1:]), seg):
        steps = max(2, int(L * 2))
        for t in np.linspace(0, 1, steps):
            p = a + (b - a) * t; u = (acc + L * t) / total
            m |= disc(p[0], p[1], r0 + (r1 - r0) * u)
        acc += L
    return m
def curve(p0, p1, bend=0, n=12):
    """a gently bent path between two points"""
    p0, p1 = np.array(p0, float), np.array(p1, float); d = p1 - p0; nrm = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-9)
    return [p0 + d * t + nrm * bend * math.sin(math.pi * t) for t in np.linspace(0, 1, n)]
def mirror(m): return m | m[:, ::-1]
def mx(x): return N - 1 - x                # mirrored x coordinate

# ---------------- a drawing ----------------
class D:
    def __init__(self, shading):
        self.shapes = []; self.holes = np.zeros((N, N), bool)
        self.white = []; self.black = []; self.shading = shading
    def add(self, m, sym=False): self.shapes.append(mirror(m) if sym else m); return self
    def hole(self, m, sym=False): self.holes |= (mirror(m) if sym else m); return self
    def mark(self, m, sym=False): self.white.append(mirror(m) if sym else m); return self
    def ink(self, m, sym=False): self.black.append(mirror(m) if sym else m); return self

    def render(self, seed=0):
        rng = np.random.default_rng(seed)
        M = np.zeros((N, N), bool)
        for s in self.shapes: M |= s
        M &= ~self.holes
        Dst = ndimage.distance_transform_edt(M)
        W = np.zeros((N, N), bool)
        R = max(3.0, Dst.max() * .55)
        if self.shading == "rim":           # bright at the edge, fading inward, lit from upper left
            gy, gx = np.gradient(Dst)
            lam = np.clip((gx + gy) / math.sqrt(2) / (np.hypot(gx, gy) + 1e-6), -1, 1)   # inward normal · (1,1)
            val = np.clip(1 - Dst / R, 0, 1) * (.3 + .7 * np.clip(lam, 0, 1)) + np.clip(1 - Dst / 2.2, 0, 1) * .25
            W |= M & (val > BAY)
        elif self.shading == "inverse":     # pale inside, dithered darker to the edge
            val = np.clip(Dst / R, 0, 1) ** .8 * .9
            W |= M & (val > BAY)
        elif self.shading == "hatch":       # diagonal hatching, crosshatched where darkest
            dark = 1 - np.clip(1 - Dst / R, 0, 1)
            W |= M & (dark > .25) & ((XX + YY) % 3 == 0)
            W |= M & (dark > .6) & ((XX - YY) % 3 == 0)
        elif self.shading == "contour":     # concentric lines following the form inward
            W |= M & (Dst >= 2) & (np.floor(Dst) % 3 == 0)
        # 1px white outline of every shape (so the construction stays legible)
        for s in self.shapes:
            s = s & ~self.holes
            W |= s & ~ndimage.binary_erosion(s)
        for m in self.white: W |= m & M
        Bk = np.zeros((N, N), bool)
        for m in self.black: Bk |= m & M
        W &= ~Bk
        # a few single-pixel specks, black and white
        sp = rng.random((N, N))
        W |= M & (sp < .006); W &= ~(M & (sp > .994))
        rgba = np.zeros((N, N, 4), np.uint8)
        rgba[M, 3] = 255; rgba[W] = [255, 255, 255, 255]
        return rgba

# ---------------- detail helpers (masks to lay on top) ----------------
def rings(cx, cy, r, step=2, rx=None, ry=None):
    m = np.zeros((N, N), bool); rx = rx or r; ry = ry or r
    for k in range(1, int(r // step) + 1):
        a = ellipse(cx, cy, rx * k * step / r, ry * k * step / r); m |= a & ~ndimage.binary_erosion(a)
    return m
def bands(y0, y1, step=3): return ((YY - y0) % step == 0) & (YY >= y0) & (YY <= y1)
def vbands(x0, x1, step=3): return ((XX - x0) % step == 0) & (XX >= x0) & (XX <= x1)
def stitch(p0, p1, every=3, tick=2):
    """a seam: a line with cross-ticks"""
    m = np.zeros((N, N), bool); p0, p1 = np.array(p0, float), np.array(p1, float); d = p1 - p0; L = np.linalg.norm(d)
    nrm = np.array([-d[1], d[0]]) / (L + 1e-9)
    for i, t in enumerate(np.linspace(0, 1, int(L) + 1)):
        p = p0 + d * t; m[int(round(p[1])) % N, int(round(p[0])) % N] = True
        if i % every == 0:
            for s in range(-tick, tick + 1):
                q = p + nrm * s; m[int(round(q[1])) % N, int(round(q[0])) % N] = True
    return m
def line(p0, p1): return stitch(p0, p1, every=10 ** 6, tick=0)
def zigzag(x0, x1, y, amp=2, per=4):
    m = np.zeros((N, N), bool)
    for x in range(int(x0), int(x1) + 1):
        ph = (x - x0) % per; yy = y + (amp - abs(ph - per / 2) * 2 * amp / (per / 2)) / 2
        m[int(round(yy)) % N, x % N] = True
    return m

C = N // 2
# ---------------- the vocabulary: one function per subject ----------------
def mosquito(sh):
    d = D(sh)
    d.add(ellipse(C, 26, 5, 6))                                      # head
    d.add(ellipse(C, 44, 4, 12))                                     # abdomen
    d.add(ellipse(C, 33, 6, 5))                                      # thorax
    d.add(ellipse(C - 14, 24, 12, 5, rot=.5), sym=True)              # wings
    d.add(tube(curve((C - 5, 34), (C - 22, 52), 4), 1, .6), sym=True) # legs
    d.add(tube(curve((C - 5, 31), (C - 24, 38), -3), 1, .6), sym=True)
    d.add(tube([(C, 20), (C + 3, 4)], 1.2, .5))                     # proboscis, bent: the asymmetry
    d.mark(bands(36, 56, 3)).mark(rings(C - 14, 24, 10, 3, 12, 5), sym=True)
    return d
def swarm(sh):
    d = D(sh); rng = random.Random(7)
    for i in range(9):
        x, y, s = rng.uniform(10, 54), rng.uniform(10, 54), rng.uniform(2, 3.5)
        d.add(ellipse(x, y, s * .6, s)); d.add(ellipse(x - s, y - s * .6, s, s * .4, rot=.6)); d.add(ellipse(x + s, y - s * .6, s, s * .4, rot=-.6))
    return d
def larva(sh):
    d = D(sh)
    d.add(tube(curve((C, 6), (C + 2, 58), 6, 16), 6, 2))
    d.add(disc(C, 8, 7)); d.hole(disc(C - 3, 7, 1.2)).hole(disc(C + 3, 7, 1.2))
    d.mark(bands(14, 56, 4)); d.add(tube([(C + 2, 58), (C + 8, 62)], 1.5, .8))
    return d
def governor(sh):
    d = D(sh)
    d.add(rect(C - 2, 4, C + 2, 60))                                 # spindle
    d.add(tube([(C, 10), (C - 18, 34)], 1.6, 1.2), sym=True)         # upper arms
    d.add(tube([(C, 40), (C - 12, 30)], 1.2), sym=True)              # lower links
    d.add(disc(C - 19, 36, 7), sym=True)                             # flyballs
    d.add(rect(C - 8, 40, C + 8, 44)); d.add(rect(C - 12, 56, C + 12, 60))
    d.add(tube([(C + 12, 58), (C + 26, 50)], 1.5, 1))               # the valve lever: asymmetric
    d.mark(rings(C - 19, 36, 6, 2), sym=True).mark(bands(4, 60, 4) & rect(C - 2, 4, C + 2, 60))
    return d
def gear(sh):
    d = D(sh)
    d.add(disc(C, C, 20))
    for k in range(12):
        a = k * math.pi / 6; d.add(ellipse(C + 22 * math.cos(a), C + 22 * math.sin(a), 4, 3, rot=a))
    d.hole(disc(C, C, 6)); d.hole(rect(C - 1, C - 9, C + 1, C - 6))
    d.mark(rings(C, C, 16, 3))
    return d
def piston(sh):
    d = D(sh)
    d.add(rect(C - 12, 6, C + 12, 34)); d.add(rect(C - 14, 30, C + 14, 36))
    d.add(tube([(C, 34), (C + 6, 58)], 3, 2)); d.add(disc(C + 6, 58, 4))
    d.mark(bands(8, 28, 4)).mark(stitch((C - 12, 33), (C + 12, 33)))
    return d
def droplet(sh):
    d = D(sh)
    d.add(disc(C, 40, 16)); d.add(poly([(C, 4), (C - 14, 34), (C + 14, 34)]))
    d.hole(ellipse(C - 7, 38, 2, 4, rot=.3))
    return d
def ripples(sh):
    d = D(sh)
    d.add(ellipse(C, 40, 28, 10)); d.mark(rings(C, 40, 26, 4, 26, 9))
    d.add(tube([(C, 38), (C, 18)], 1.5, .5)); d.add(disc(C, 14, 3))
    return d
def tree(sh):
    d = D(sh)
    d.add(tube([(C, 62), (C, 30)], 5, 3))
    d.add(disc(C, 22, 16)); d.add(disc(C - 12, 30, 9), sym=True)
    d.add(tube(curve((C, 50), (C + 16, 40), 3), 2, 1))             # one branch, one side only
    d.mark(rings(C, 22, 14, 3))
    return d
def palm(sh):
    d = D(sh)
    d.add(tube(curve((C, 63), (C + 3, 22), 3), 3, 2))
    for (ex, ey, b) in ((-26, 34, -6), (-22, 46, -5), (-12, 8, 4)):    # fronds arch out and droop
        d.add(tube(curve((C, 20), (C + ex, ey), b), 3, .5), sym=True)
    d.add(ellipse(C, 20, 5, 4))
    d.mark(bands(24, 62, 3) & tube(curve((C, 63), (C + 3, 22), 3), 3, 2))
    return d
def roots(sh):
    d = D(sh)
    d.add(rect(C - 10, 8, C + 10, 24)); d.mark(rings(C, 8, 9, 2, 10, 3)); d.add(ellipse(C, 8, 10, 3))
    for x, b in ((-18, 4), (-8, -3)):
        d.add(tube(curve((C + x / 2, 24), (C + x, 60), b), 3, .5), sym=True)
    d.add(tube(curve((C + 4, 24), (C + 2, 62), 2), 2.5, .5))
    return d
def stump(sh):
    d = D(sh)
    d.add(rect(C - 14, 24, C + 14, 52)); d.add(ellipse(C, 24, 14, 5)); d.add(ellipse(C, 52, 18, 4))
    d.mark(rings(C, 24, 13, 2, 13, 4)); d.mark(vbands(C - 12, C + 12, 4) & rect(0, 28, N, 50))
    d.add(tube([(C + 12, 30), (C + 26, 12)], 1.5, 1)); d.add(poly([(C + 22, 8), (C + 32, 12), (C + 26, 20)]))   # the axe left in it
    return d
def rails(sh):
    d = D(sh)
    d.add(tube([(C - 26, 63), (C - 3, 6)], 2.5, .8), sym=True)
    for k in range(7):
        y = 60 - k * k * 1.15; w = 28 - y * 0 - (60 - y) * .42
        d.add(rect(C - w, y, C + w, y + max(1, 3 - k * .4)))
    d.add(disc(C + 18, 10, 2))                                       # signal lamp, one side
    return d
def loco(sh):
    d = D(sh)
    d.add(rect(C - 20, 22, C + 20, 56)); d.add(disc(C, 26, 14)); d.add(rect(C - 4, 2, C + 4, 14))
    d.add(rect(C - 7, 0, C + 7, 3)); d.add(disc(C - 13, 56, 6), sym=True)
    d.hole(disc(C, 26, 5)); d.mark(rings(C, 26, 12, 3)).mark(rings(C - 13, 56, 5, 2), sym=True)
    d.add(poly([(C - 22, 62), (C + 22, 62), (C + 14, 54), (C - 14, 54)]))
    d.add(ellipse(C + 12, 6, 6, 3))                                   # a puff of smoke, one side
    return d
def blooddrop(sh):
    d = D(sh)
    for (x, y, r) in ((C, 40, 13), (C - 16, 18, 6), (C + 14, 54, 4)):
        d.add(disc(x, y, r)); d.add(poly([(x, y - r * 2.2), (x - r * .85, y - r * .5), (x + r * .85, y - r * .5)]))
    return d
def veins(sh):
    d = D(sh)
    d.add(tube(curve((C, 62), (C, 30), 0), 4, 3))
    for a, L, b in ((-.6, 26, 3), (-1.2, 22, -3)):
        d.add(tube(curve((C, 32), (C + L * math.sin(a), 32 - L * math.cos(a)), b), 3, .6), sym=True)
    d.add(tube(curve((C, 44), (C + 22, 40), 3), 2, .5))
    d.mark(stitch((C, 60), (C, 34), 4, 1))
    return d
def thermometer(sh):
    d = D(sh)
    d.add(rect(C - 5, 4, C + 5, 46)); d.add(ellipse(C, 4, 5, 3)); d.add(disc(C, 52, 10))
    d.ink(rect(C - 1, 20, C + 1, 52)); d.mark(rect(C - 1, 8, C + 1, 19) & ~bands(8, 19, 2))
    for y in range(8, 44, 4): d.mark(rect(C + 2, y, C + 4 + (y % 8 == 0) * 2, y))
    d.add(tube(curve((C + 14, 40), (C + 22, 24), 3), 1, .5))                     # one wavy heat line
    return d
def spiral(sh):
    d = D(sh); pts = [(C + (2 + t * 1.6) * math.cos(t), C + (2 + t * 1.6) * math.sin(t)) for t in np.linspace(0, 16, 140)]
    d.add(tube(pts, .9, 2.4)); d.add(disc(C + 26, C - 22, 3))
    return d
def tally(sh):
    d = D(sh)
    for k in range(4): d.add(tube([(14 + k * 9, 52), (16 + k * 9, 12)], 2, 1.5))
    d.add(tube([(8, 44), (52, 20)], 2.2, 1.2))
    d.mark(bands(12, 52, 6) & ~rect(0, 0, 8, N))
    return d
def abacus(sh):
    d = D(sh)
    d.add(rect(6, 6, 57, 9)); d.add(rect(6, 54, 57, 57)); d.add(rect(6, 6, 9, 57), sym=True)
    for r, (y, beads) in enumerate(((16, 5), (27, 3), (38, 6), (48, 2))):
        d.add(rect(8, y, 55, y))
        for b in range(beads): d.add(ellipse(14 + b * 6 + r % 2 * 20 * (b > 2), y, 3, 4))
    return d
def moon(sh):
    d = D(sh)
    d.add(disc(C - 4, C, 22)); d.hole(disc(C + 8, C - 6, 18))
    d.add(disc(C + 22, 12, 1.5)); d.add(disc(C + 18, 50, 1))
    d.mark(rings(C - 4, C, 20, 4))
    return d
def eye(sh):
    d = D(sh)
    d.add(ellipse(C, C, 28, 14)); d.hole(disc(C, C, 4))
    d.mark(rings(C, C, 12, 2)); d.add(tube(curve((C - 26, C - 4), (C + 26, C - 4), -14), 1.2), sym=False)
    d.mark(zigzag(C - 22, C + 22, C - 17, 2, 4))
    return d
def ingot(sh):
    d = D(sh)
    d.add(poly([(10, 46), (54, 46), (46, 22), (18, 22)])); d.add(poly([(10, 46), (54, 46), (54, 52), (10, 52)]))
    d.mark(stitch((18, 34), (46, 34), 3, 1)); d.ink(rect(26, 26, 38, 30))
    d.add(poly([(40, 10), (48, 10), (44, 18)]))                      # the assay mark above, off-centre
    return d
def tincan(sh):
    d = D(sh)
    d.add(rect(C - 14, 12, C + 14, 54)); d.add(ellipse(C, 12, 14, 4)); d.add(ellipse(C, 54, 14, 4))
    d.mark(bands(18, 50, 5)); d.mark(rings(C, 12, 13, 2, 13, 3))
    d.hole(disc(C + 6, 32, 3))                                       # punched through
    return d
def hole(sh):
    d = D(sh)
    d.add(ellipse(C, C, 28, 20)); d.hole(ellipse(C, C + 2, 12, 8)); d.mark(rings(C, C, 26, 3, 26, 18))
    d.add(tube([(C + 20, C - 18), (C + 28, C - 26)], 1.5, .8))
    return d
def falling(sh):
    d = D(sh)
    pts = [(6, 10), (18, 18), (26, 14), (36, 34), (46, 30), (58, 56)]
    d.add(tube(pts, 2.5, 1.5)); d.add(poly([(58, 62), (50, 52), (62, 50)]))
    for p in pts[1:-1]: d.add(disc(p[0], p[1], 3))
    d.mark(bands(0, N, 8) & rect(0, 0, 4, N))
    return d
def pickaxe(sh):
    d = D(sh)
    d.add(tube([(C - 2, 62), (C + 2, 14)], 2.5, 2))
    d.add(tube(curve((C - 26, 26), (C + 26, 26), -10, 20), 1, 4.5))  # the head tapers to one point
    d.mark(stitch((C - 1, 58), (C + 1, 32), 3, 1))
    return d
def shovel(sh):
    d = D(sh)
    d.add(tube([(C, 4), (C, 36)], 2)); d.add(rect(C - 8, 2, C + 8, 6))
    d.add(poly([(C - 12, 36), (C + 12, 36), (C + 10, 54), (C, 62), (C - 10, 54)]))
    d.mark(rings(C, 46, 8, 3)); d.add(disc(C + 18, 58, 3)); d.add(disc(C + 24, 54, 2))   # spilled earth
    return d
def stairs(sh):
    d = D(sh)
    for k in range(6): d.add(rect(6 + k * 9, 52 - k * 8, 58, 56 - k * 8 + 8))
    d.add(tube([(8, 58), (58, 8)], 1, 1)); d.add(poly([(58, 2), (50, 6), (56, 12)]))
    return d
def plume(sh):
    d = D(sh)
    for x0, ph, r in ((C - 14, 0, 3), (C, 1.4, 4), (C + 14, 2.6, 2.5)):
        pts = [(x0 + 5 * math.sin(t * 1.3 + ph), 60 - t * 6) for t in np.linspace(0, 9, 30)]
        d.add(tube(pts, r, .8))
    d.add(ellipse(C, 62, 26, 5))
    return d
def lungs(sh):
    d = D(sh)
    d.add(ellipse(C - 13, 36, 11, 20), sym=True); d.add(tube([(C, 4), (C, 22)], 3)); d.add(tube([(C, 20), (C - 10, 28)], 2), sym=True)
    d.mark(rings(C - 13, 36, 10, 3, 10, 18), sym=True); d.hole(ellipse(C + 13, 46, 2, 3))
    return d
def pole(sh):
    d = D(sh)
    d.add(rect(C - 2, 6, C + 2, 62)); d.add(rect(C - 24, 12, C + 24, 15)); d.add(rect(C - 18, 24, C + 18, 26))
    for x in (C - 20, C - 10): d.add(ellipse(x, 10, 2, 3), sym=True)
    d.add(tube(curve((C + 24, 13), (63, 30), -4), .6))                # one wire running away
    d.mark(bands(30, 60, 6) & rect(C - 2, 0, C + 2, N))
    return d
def spark(sh):
    d = D(sh)
    d.add(tube([(10, 8), (34, 26), (24, 32), (54, 58)], 3, 1))
    d.add(rings(10, 8, 6, 2)); d.mark(rings(54, 58, 8, 3))
    d.add(disc(54, 58, 3))
    return d
def sun(sh):
    d = D(sh)
    d.add(disc(C, C, 13))
    for k in range(12):
        a = k * math.pi / 6; L = 28 if k % 2 == 0 else 22
        d.add(tube([(C + 16 * math.cos(a), C + 16 * math.sin(a)), (C + L * math.cos(a), C + L * math.sin(a))], 2, .5))
    d.mark(rings(C, C, 11, 3)); d.hole(disc(C + 4, C - 4, 2))
    return d
def heatwaves(sh):
    d = D(sh)
    for x in (C - 16, C, C + 16):
        d.add(tube([(x + 4 * math.sin(t), 60 - t * 5.5) for t in np.linspace(0, 10, 30)], 2.5, .6))
    d.add(rect(4, 58, 59, 62))
    return d
def hills(sh):
    d = D(sh)
    d.add(ellipse(C - 14, 58, 24, 22)); d.add(ellipse(C + 16, 60, 20, 16)); d.add(rect(0, 56, N, N))
    d.mark(rings(C - 14, 58, 22, 4)); d.add(tube([(C + 16, 42), (C + 18, 30)], 1, .5))     # a breath rising from one hill
    return d
def rock(sh):
    d = D(sh)
    d.add(poly([(10, 54), (16, 26), (30, 14), (48, 20), (56, 40), (50, 56)]))
    d.mark(stitch((22, 30), (40, 48), 3, 1)); d.mark(zigzag(14, 50, 54, 1, 3))
    return d
def lantern(sh):
    d = D(sh)
    d.add(tube(curve((C - 10, 14), (C + 10, 14), -12), 1.2)); d.add(rect(C - 12, 16, C + 12, 20)); d.add(ellipse(C, 36, 12, 15))
    d.add(rect(C - 14, 50, C + 14, 54)); d.mark(rings(C, 36, 10, 2, 10, 13)); d.hole(ellipse(C, 36, 2, 4))
    d.add(disc(C + 22, 30, 1.5)); d.add(disc(C - 24, 40, 1)); d.add(disc(C + 18, 46, 1))
    return d
def canopy(sh):
    d = D(sh)
    d.add(ellipse(C, 22, 28, 12)); d.hole(rect(0, 23, N, 40) & ellipse(C, 22, 28, 12))
    d.add(rect(C - 1, 22, C + 1, 56)); d.add(tube(curve((C, 56), (C + 6, 60), 2), 1))
    d.add(ellipse(C, 60, 22, 3)); d.mark(vbands(C - 26, C + 26, 7) & ellipse(C, 22, 28, 12))
    return d
def weight(sh):
    d = D(sh)
    d.add(poly([(12, 60), (52, 60), (44, 26), (20, 26)])); d.add(tube(curve((C - 10, 26), (C + 10, 26), -14), 3))
    d.mark(bands(32, 56, 4)); d.ink(rect(C - 6, 40, C + 6, 46))
    return d
def scales(sh):
    d = D(sh)
    d.add(rect(C - 1, 8, C + 1, 58)); d.add(rect(C - 12, 58, C + 12, 61))
    d.add(tube([(C - 24, 14), (C + 24, 20)], 1.5))                    # the beam, tipped
    d.add(ellipse(C - 22, 36, 9, 3)); d.add(ellipse(C + 22, 42, 9, 3))
    d.add(line((C - 24, 14), (C - 28, 36)) | line((C - 24, 14), (C - 16, 36)))
    d.add(line((C + 24, 20), (C + 16, 42)) | line((C + 24, 20), (C + 28, 42)))
    d.add(disc(C + 22, 37, 4))
    return d
def hand(sh):
    d = D(sh)
    d.add(ellipse(C, 44, 13, 15)); d.add(rect(C - 8, 54, C + 8, 63))
    for x, top in ((-9, 10), (-3, 6), (3, 7), (9, 12)): d.add(tube([(C + x, 38), (C + x, top)], 3, 2.4))
    d.add(tube(curve((C - 12, 46), (C - 26, 30), 3), 3.5, 2.5))
    d.mark(stitch((C - 9, 30), (C + 9, 30), 3, 1)); d.hole(disc(C + 2, 44, 2))     # a wound through the palm
    return d
def ribs(sh):
    d = D(sh)
    d.add(rect(C - 2, 4, C + 2, 60))
    for k in range(6): d.add(tube(curve((C, 12 + k * 7), (C - 22 + k, 20 + k * 7), 5), 2, 1), sym=True)
    d.ink(rect(C - 1, 4, C + 1, 60) & bands(4, 60, 3))
    return d
def skullface(sh):
    d = D(sh)
    d.add(ellipse(C, 26, 20, 20)); d.add(rect(C - 4, 44, C + 4, 62))
    d.hole(disc(C - 8, 24, 5), sym=True); d.mark(rings(C - 8, 24, 4, 2), sym=True)
    d.add(rect(C - 9, 34, C + 9, 39)); d.ink(vbands(C - 8, C + 8, 3) & rect(0, 35, N, 38))
    d.add(disc(C + 14, 12, 3))                                       # one growth on the skull
    return d

# subject -> linking words in the narration
VOCAB = {
    "we": [mosquito, swarm, larva], "hunt": [governor], "engine": [gear, piston, governor],
    "water": [droplet, ripples, larva], "forest": [tree, palm, roots], "clearing": [stump, roots],
    "line": [rails, loco], "blood": [blooddrop, veins], "fever": [thermometer, spiral],
    "count": [tally, abacus], "night": [moon, lantern], "tin": [ingot, tincan],
    "loss": [hole, falling], "work": [pickaxe, shovel], "gradient": [stairs, rails],
    "breath": [plume, lungs], "signal": [pole, spark], "heat": [sun, heatwaves],
    "land": [hills, rock], "light": [lantern, sun], "shade": [canopy, tree],
    "weight": [weight, scales], "body": [hand, ribs], "inside": [eye, skullface, lungs],
}
MODES = ["rim", "inverse", "hatch", "contour"]
rendered = {}; manifest = {}; k = 0
for tag, fns in VOCAB.items():
    manifest[tag] = []
    for fn in fns:
        name = fn.__name__
        if name not in rendered:
            mode = MODES[k % 4]; k += 1
            img = Image.fromarray(fn(mode).render(seed=k), "RGBA")
            img.save(f"{OUT}/{name}.png"); rendered[name] = mode
        manifest[tag].append(f"media/drawings/{name}.png")
json.dump(manifest, open(f"{OUT}/manifest.json", "w"), indent=1)
# contact sheet at x4 on a dark ground
names = list(rendered); cols = 8; S = 4
sheet = Image.new("RGBA", (cols * (N * S + 12), ((len(names) + cols - 1) // cols) * (N * S + 12)), (40, 40, 40, 255))
for i, n in enumerate(names):
    im = Image.open(f"{OUT}/{n}.png").resize((N * S, N * S), Image.NEAREST)
    sheet.alpha_composite(im, ((i % cols) * (N * S + 12) + 6, (i // cols) * (N * S + 12) + 6))
sheet.save("/tmp/drawings_sheet.png")
print(len(names), "drawings:", ", ".join(f"{n}({rendered[n]})" for n in names))
