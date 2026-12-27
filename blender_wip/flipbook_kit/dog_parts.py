"""Pieces every dog breed is built from. A breed file supplies the numbers that give it its outline."""
import sys
sys.dont_write_bytecode = True
import numpy as np
from mathutils import Vector
from make_chicken import Part, SHEET, SIZE, uv


def head(p, front, rings, muzzle):
    """front: (y, z, half width, half height) of the flat face. muzzle: two (forward, down, width scale, height scale)."""
    mid, w, h = Vector((0, front[0], front[1])), front[2], front[3]
    ring = p.tube("head", [front] + rings)[0]
    spot = lambda q, k: uv("face", .5 + (q.x / w) * .5 * k, .5 - ((q.z - mid.z) / h) * .5 * k)
    loops = [(ring, 1)]
    for (forward, down, wide, tall), paint in zip(muzzle, (.62, .36)):
        loops.append(([Vector((q.x * wide, mid.y - forward, mid.z - down + (q.z - mid.z) * tall)) for q in ring], paint))
    for (a, sa), (b, sb) in zip(loops, loops[1:]):
        for k in range(8):
            n = (k + 1) % 8
            p.face([a[n], a[k], b[k], b[n]], [spot(ring[n], sa), spot(ring[k], sa), spot(ring[k], sb), spot(ring[n], sb)])
    p.face(loops[-1][0][::-1], [spot(q, .36) for q in ring[::-1]])


def ears(p, rim, cup, back):
    """Upright ears, solid and cupped. rim: six points from the inner base over the tip to the outer base.
    Painted from the "comb" area: left half is the inside, right half the back."""
    spots = [(.02, 1), (.08, .5), (.34, .06), (.60, .04), (.94, .5), (.98, 1)]
    for d in (1, -1):
        at = lambda q: (q[0] * d, q[1], q[2])
        for a, b, (ua, va), (ub, vb) in zip(rim, rim[1:], spots, spots[1:]):
            p.face([at(a), at(b), at(cup)], [uv("comb", ua * .47, va), uv("comb", ub * .47, vb), uv("comb", .235, .75)])
            p.face([at(b), at(a), at(back)], [uv("comb", .53 + ub * .47, vb), uv("comb", .53 + ua * .47, va), uv("comb", .765, .8)])


def leg(p, area, rings, toe_out=.05):
    """A leg that starts inside the body and swells just past its side, ending in a paw."""
    p.tube(area, rings, sides=8, cap_start=True, cap_end=False)
    y, x = rings[-1][0], rings[-1][4]
    p.tube("foot", [(y - .27, .07, .09, .06, x + toe_out), (y - .14, .10, .145, .10, x + toe_out * .6), (y + .12, .12, .13, .12, x)], sides=6, cap_start=True)
    for v in p.verts:
        v.z = max(v.z, 0)


def part(name, joint, material, *steps):
    """part("neck.corgi", joint, material, lambda p: p.tube(...)) makes one finished piece."""
    p = Part()
    for step in steps:
        step(p)
    return p.finish(name, joint, material)


mix = lambda a, b, t: a + (b - a) * max(0, min(1, t))
rgb = lambda *c: np.array(c) / 255


class Sheet:
    """A blank sheet to fill with short fur strokes: noise smeared the way the fur lies."""
    def __init__(self, seed=7):
        self.rng, self.img = np.random.default_rng(seed), np.zeros((SIZE, SIZE, 4))

    def fill(self, area, fn, length=5, across=False):
        x, y, w, h = SHEET[area]
        n = self.rng.random((h + length, w + length))
        n = sum(n[k:k + h, :w] if across else n[:h, k:k + w] for k in range(length)) / length
        fur = (n - n.mean()) / (n.std() * 2.2)
        for j in range(h):
            for i in range(w):
                c = fn((i + .5) / w, (j + .5) / h, fur[j, i])
                if c is not None:  # None leaves a see-through pixel
                    self.img[y + j, x + i] = [*np.clip(c, 0, 1), 1]
