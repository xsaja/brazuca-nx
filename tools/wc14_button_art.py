#!/usr/bin/env python3
"""wc14-nx (2026-12-27): the game's button pictures with a Switch pad's names on them, as app/src/wc14_button_art.inc.

The game draws every prompt with the textures of data/ui/external/ion_sports07/platform/proxy/art/*.big (one XPR2 texture each, DXT5,
32 to 64 texels). Here each is taken from the user's own copy of the game, its Xbox parts are drawn over and what comes out is written
as the DXT5 blocks that differ from the game's, so no picture of the game goes into the program:
  A B X Y     the same letters on a dark disc, without the Xbox colours
              (and, for input_xbox_layout = true, the letter the Switch has at that place: A <-> B, X <-> Y)
  LB RB LT RT L R ZL ZR in the same yellow shapes; LS RS (the sticks) L R
  start back  + and -;  the guide button: the HOME house;  the d-pad's disc: a cross
  the pads of the side selection and the pictures of the pad: a Pro Controller (Kenney's CC0 one, and the logo-free view of the NX
  Controller Integration Guide, CC0; both in app/nx_prompts)
The program looks for each texture by a hash of its texels when the game makes it (app/src/wc14_button_art.cpp).

  py -3 tools/wc14_button_art.py --game <game folder> [--sheet out/t/ui67/new.png] [--write]
"""
import argparse, os, struct, sys
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import dxt5
from wc14_datax import big_entries, unchunk as unchunk_file
from xmem_lzx import xmem_decompress

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(HERE, 'app/nx_prompts/')
OUT = os.path.join(HERE, 'app/src/wc14_button_art.inc')
P = 'data/ui/external/ion_sports07/platform/xenon/art/'
S = 16  # everything is drawn 16 times larger and averaged down
DARK, OUTLINE = (17, 19, 20), (34, 34, 44)
TOP, BOTTOM = (255, 255, 132), (207, 193, 92)  # the game's own yellow, from the top of a button to its bottom


# ---- letters and shapes, as masks 16 times larger ------------------------------------------------------------------------------
def poly(d, pts, x, y, f): d.polygon([((x + a * f) * S, (y + b * f) * S) for a, b in pts], fill=255)


def letters(size, text, cx, cy, h, t=0.24):
    """`text` (of L R Z + -) centred on (cx, cy), h texels high, strokes of t * h."""
    m = Image.new('L', (size[0] * S, size[1] * S)); d = ImageDraw.Draw(m)
    wide = {'L': 0.56, 'R': 0.66, 'Z': 0.62, '+': 1.0, '-': 0.8}; gap = 0.14
    x = cx - h * (sum(wide[c] for c in text) + gap * (len(text) - 1)) / 2; y = cy - h / 2
    for c in text:
        w = wide[c]
        if c == 'L': poly(d, [(0, 0), (t, 0), (t, 1 - t * .85), (w, 1 - t * .85), (w, 1), (0, 1)], x, y, h)
        if c == 'Z': poly(d, [(0, 0), (w, 0), (w, t * .85), (t * 1.05, 1 - t * .85), (w, 1 - t * .85), (w, 1), (0, 1), (0, 1 - t * .85), (w - t * 1.05, t * .85), (0, t * .85)], x, y, h)
        if c == '+': poly(d, [(.5 - t / 2, 0), (.5 + t / 2, 0), (.5 + t / 2, 1), (.5 - t / 2, 1)], x, y, h); poly(d, [(0, .5 - t / 2), (1, .5 - t / 2), (1, .5 + t / 2), (0, .5 + t / 2)], x, y, h)
        if c == '-': poly(d, [(0, .5 - t / 2), (w, .5 - t / 2), (w, .5 + t / 2), (0, .5 + t / 2)], x, y, h)
        if c == 'R':
            b = .57; r = Image.new('L', m.size); e = ImageDraw.Draw(r)  # its bowl is cut out, so on a sheet of its own
            e.rounded_rectangle([(x - .2 * h) * S, y * S, (x + w * h) * S, (y + b * h) * S], .26 * h * S, fill=255)
            e.rounded_rectangle([(x - .3 * h) * S, (y + t * .8 * h) * S, (x + (w - t) * h) * S, (y + (b - t * .8) * h) * S], .1 * h * S, fill=0)
            e.rectangle([(x - .4 * h) * S, (y - .1 * h) * S, x * S - 1, (y + 1.1 * h) * S], fill=0)
            poly(e, [(0, 0), (t, 0), (t, 1), (0, 1)], x, y, h); poly(e, [(.22, b - .04), (.22 + t * 1.1, b - .04), (w + .03, 1), (w + .03 - t * 1.15, 1)], x, y, h)
            m.paste(255, (0, 0), r)
        x += h * (w + gap)
    return m


def shape(size, box, radii):
    """A rectangle (texels) with its own radius at each corner: top left, top right, bottom right, bottom left."""
    m = Image.new('L', (size[0] * S, size[1] * S)); d = ImageDraw.Draw(m); x0, y0, x1, y1 = [v * S for v in box]
    d.rectangle([x0, y0, x1, y1], fill=255)
    for (x, y, sx, sy), r in zip(((x0, y0, 1, 1), (x1, y0, -1, 1), (x1, y1, -1, -1), (x0, y1, 1, -1)), radii):
        r *= S; d.rectangle(sorted_box(x, y, x + sx * r, y + sy * r), fill=0); cx, cy = x + sx * r, y + sy * r
        d.pieslice([cx - r, cy - r, cx + r, cy + r], {(1, 1): 180, (-1, 1): 270, (-1, -1): 0, (1, -1): 90}[(sx, sy)], {(1, 1): 270, (-1, 1): 360, (-1, -1): 90, (1, -1): 180}[(sx, sy)], fill=255)
    return m


def sorted_box(a, b, c, d): return [min(a, c), min(b, d), max(a, c), max(b, d)]


def cross(size, cx, cy, r, arm):
    a = shape(size, (cx - arm, cy - r, cx + arm, cy + r), [arm * .45] * 4); return ImageChops.lighter(a, shape(size, (cx - r, cy - arm, cx + r, cy + arm), [arm * .45] * 4))


def grow(m, texels):  # wider by `texels` all round
    k = int(texels * S); a = np.asarray(m.filter(ImageFilter.GaussianBlur(k * .62))); return Image.fromarray(((a > 14) * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(S * .3))


def yellow(size, m):
    y0, y1 = m.getbbox()[1::2]; g = np.zeros((size[1] * S, size[0] * S, 3), 'float32'); t = np.clip((np.arange(size[1] * S) - y0) / max(1, y1 - y0), 0, 1)[:, None, None] ** 1.5
    g[:] = np.array(TOP) * (1 - t) + np.array(BOTTOM) * t; return Image.fromarray(g.astype('uint8'))


def lay(im, big, m):  # a colour (or a picture) through a 16x mask over the small picture, in premultiplied alpha
    w, h = im.size; a = np.asarray(m, 'float32').reshape(h, S, w, S) / 255; c = np.asarray(big if isinstance(big, Image.Image) else Image.new('RGB', m.size, big), 'float32').reshape(h, S, w, S, 3)
    pa, pc = a.mean((1, 3)), (c * a[..., None]).mean((1, 3)); o = np.asarray(im, 'float32'); oa = o[..., 3] / 255
    na = pa + oa * (1 - pa); nc = (pc + o[..., :3] * (oa * (1 - pa))[..., None]) / np.maximum(na, 1e-4)[..., None]
    nc = np.where((na < 1e-3)[..., None], o[..., :3], nc); return Image.fromarray(np.dstack([nc, na * 255]).round().clip(0, 255).astype('uint8'), 'RGBA')


def wipe(im, m):  # nothing where the mask is
    w, h = im.size; a = np.asarray(m, 'float32').reshape(h, S, w, S).mean((1, 3)) / 255; o = np.asarray(im).copy(); o[..., 3] = (o[..., 3] * (1 - a)).round(); return Image.fromarray(o, 'RGBA')


def button(im, m, text=None, h=0, at=None):
    im = lay(wipe(im, grow(m, 2.2)), OUTLINE, grow(m, 1.0)); im = lay(im, yellow(im.size, m), m)
    if text: x0, y0, x1, y1 = m.getbbox(); cx, cy = at or ((x0 + x1) / 2 / S, (y0 + y1) / 2 / S); im = lay(im, DARK, letters(im.size, text, cx, cy, h))
    return im


# ---- the game's own letters away -----------------------------------------------------------------------------------------------
def solid(a, least=200): return a[..., 3] >= least


def ink(a):
    """The dark letters inside the yellow: dark, opaque and not beside the outline."""
    out = ~solid(a, 215); near = out.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): near |= np.roll(np.roll(out, dy, 0), dx, 1)
    return (a[..., :3].max(-1) < 175) & ~near


def rename(im, text, h, boxes=None):
    """Each word of dark letters inside `boxes` (all the picture when None) becomes `text`, over the button's own yellow."""
    a = np.asarray(im).astype(int).copy(); m = ink(a)
    ys, xs = np.nonzero(m); x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max(); wide = m.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): wide |= np.roll(np.roll(m, dy, 0), dx, 1)
    last = np.array(TOP)
    for y in range(y0 - 1, y1 + 2):
        r = np.arange(max(0, x0 - 4), min(a.shape[1], x1 + 5)); good = r[solid(a)[y, r] & ~wide[y, r] & (a[y, r, :3].max(-1) > 190)]
        if len(good) >= 2: last = np.median(a[y, good, :3], 0)
        a[y, r[wide[y, r]], :3] = last; a[y, r[wide[y, r]], 3] = np.maximum(a[y, r[wide[y, r]], 3], 255)
    im = Image.fromarray(a.astype('uint8'), 'RGBA'); return lay(im, DARK, letters(im.size, text, (x0 + x1 + 1) / 2, (y0 + y1 + 1) / 2, h))


# ---- one drawing for each kind ---------------------------------------------------------------------------------------------------
def face(im):  # the Xbox colour of the disc goes; the letter and the glow stay
    a = np.asarray(im).astype('float32').copy(); c = a[..., :3]; hi, lo = c.max(-1), c.min(-1); k = np.clip((hi - lo - 45) / 40, 0, 1)[..., None]
    base = np.percentile(lo[(k[..., 0] > .9) & (a[..., 3] > 250)], 30); grey = 46 + (255 - 46) * np.clip((lo - base) / (250 - base), 0, 1); a[..., :3] = c * (1 - k) + grey[..., None] * np.array([1, 1.01, 1.04]) * k; return Image.fromarray(a.clip(0, 255).astype('uint8'), 'RGBA')


def boxes_of(im):  # the solid parts of a picture, left to right
    a = solid(np.asarray(im), 230); cols = a.any(0); R = []; x = 0
    while x < len(cols):
        if cols[x]:
            e = x
            while e < len(cols) and cols[e]: e += 1
            ys = np.nonzero(a[:, x:e].any(1))[0]
            if e - x > 6: R.append((x, ys[0], e, ys[-1] + 1))
            x = e
        x += 1
    return R


def shoulder(im, names, small=False):
    for b, n in zip(boxes_of(im), names):
        left = n.endswith('L'); r = min(b[2] - b[0], b[3] - b[1]); big, lit = r * (.5 if len(n) > 1 else .46), r * .13
        rad = [big, lit, lit, lit] if left else [lit, big, lit, lit]; b = (b[0] + .3, b[1] + .3, b[2] - .3, b[3] - .3)
        m = shape(im.size, b, rad); h = (b[3] - b[1]) * (.62 if len(n) == 1 else .5); w = (b[2] - b[0]); h = min(h, w * .84 / (1.32 if len(n) > 1 else .66))
        im = button(im, m, n, h, ((b[0] + b[2]) / 2 + (.35 if left else -.35), (b[1] + b[3]) / 2 + .4))
    return im


def dpad_centre(im, lone):
    a = np.asarray(im); f = (a[..., :3].max(-1) > 150) & solid(a, 215)
    if lone: x0, y0, x1, y1 = boxes_of(im)[0]; return (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2
    best = None  # the ring: yellow at a radius of 11 texels, open inside 7
    yy, xx = np.mgrid[:a.shape[0], :a.shape[1]]
    for cy in np.arange(11, min(a.shape[0], 34) - 7, .5):
        for cx in np.arange(11, min(a.shape[1], 34), .5):
            r = np.hypot(xx + .5 - cx, yy + .5 - cy); s = f[(r > 10.2) & (r < 12)].mean() - f[r < 6.5].mean() - f[(r > 13.4) & (r < 14.4)].mean()
            if best is None or s > best[0]: best = (s, cx, cy)
    return best[1], best[2], 12.4


def dpad(im, lone):
    cx, cy, r = dpad_centre(im, lone); d = Image.new('L', (im.width * S, im.height * S)); k = r + (2.5 if lone else 1.1)
    ImageDraw.Draw(d).ellipse([(cx - k) * S, (cy - k) * S, (cx + k) * S, (cy + k) * S], fill=255); im = wipe(im, d); m = cross(im.size, cx, cy, r * (.96 if lone else .92), r * .33)
    im = lay(lay(im, OUTLINE, grow(m, 1.0 if lone else .8)), yellow(im.size, m), m); return im


def pill(im, sign):
    a = np.asarray(im); ys, xs = np.nonzero(solid(a, 215)); b = (xs.min() + 1.2, ys.min() + 1.2, xs.max() - .2, ys.max() - .2); r = (b[3] - b[1]) / 2
    return button(im, shape(im.size, b, [r] * 4), sign, r * (1.2 if sign == '+' else 1.3))


def home(im):
    a = np.asarray(im); ys, xs = np.nonzero(solid(a, 215)); cx, cy = (xs.min() + xs.max() + 1) / 2, (ys.min() + ys.max() + 1) / 2; r = (xs.max() - xs.min()) / 2 - .6
    im = button(im, shape(im.size, (cx - r, cy - r, cx + r, cy + r), [r] * 4)); m = Image.new('L', (im.width * S, im.height * S)); d = ImageDraw.Draw(m); h = r * 1.24
    poly(d, [(0, -.5), (.56, .03), (.56, .1), (.38, .1), (.38, .46), (.12, .46), (.12, .14), (-.12, .14), (-.12, .46), (-.38, .46), (-.38, .1), (-.56, .1), (-.56, .03)], cx, cy, h); return lay(im, DARK, m)


def pads(size, box):
    """Kenney's Pro Controller over `box` (texels), as two 16x masks: the whole outline and the outline without its holes."""
    k = Image.open(ART + 'kenney_controller_switch_pro.png').convert('RGBA').getchannel('A'); k = k.crop(k.getbbox()); x0, y0, x1, y1 = box; f = min((x1 - x0) / k.width, (y1 - y0) / k.height)
    k = k.resize((int(k.width * f * S), int(k.height * f * S)), Image.LANCZOS); m = Image.new('L', (size[0] * S, size[1] * S)); m.paste(k, (int((x0 + x1) / 2 * S - k.width / 2), int((y0 + y1) / 2 * S - k.height / 2)))
    full = m.copy(); f = ImageChops.invert(m).point(lambda v: 255 if v > 90 else 0); ImageDraw.floodfill(f, (0, 0), 0); return ImageChops.lighter(full, f), m


def pad_icon(im):
    b = boxes_of(im)[0]; full, holed = pads(im.size, (b[0] + .5, b[1] + .5, b[2] - .5, b[3] - .5)); m = full
    return lay(button(im, full), DARK, ImageChops.subtract(full, holed))


def pad_shadow(im, box):  # the silhouette behind the chosen pad: one flat colour, the shape a little larger
    a = np.asarray(im).astype(int); x0, y0, x1, y1 = box; inner = a[(y0 + y1) // 2 - 3:(y0 + y1) // 2 + 3, (x0 + x1) // 2 - 6:(x0 + x1) // 2 + 6].reshape(-1, 4); col = np.median(inner, 0).astype(int)
    edge = a[y0:y1, x0:x1].reshape(-1, 4); lit = edge[edge[:, 3] > 200]; full, _ = pads(im.size, (x0 + 1, y0 + 1, x1 - 1, y1 - 1)); d = Image.new('L', full.size); ImageDraw.Draw(d).rectangle([0, 0, d.width, (y1 + 2) * S], fill=255); im = wipe(im, d)
    fill = Image.fromarray((np.asarray(full, 'float32') * col[3] / 255).astype('uint8'))
    if len(lit) and col[3] < 200: im = lay(im, tuple(int(v) for v in np.median(lit, 0)[:3]), ImageChops.subtract(grow(full, .9), full))
    return lay(im, tuple(int(v) for v in col[:3]), fill)


def photo(im, box, clear):
    """The Pro Controller's picture fitted into `box`, not stretched, after clearing `clear`."""
    k = Image.open(ART + 'pro_controller_angled.png').convert('RGBA'); k = k.crop(k.getbbox()); x0, y0, x1, y1 = box; f = min((x1 - x0) / k.width, (y1 - y0) / k.height); k = k.resize((round(k.width * f), round(k.height * f)), Image.LANCZOS)
    im = im.copy(); im.paste((0, 0, 0, 0), clear); at = (round((x0 + x1 - k.width) / 2), round((y0 + y1 - k.height) / 2)); im.alpha_composite(k, at); return im


def above(im, box, clear):
    """The pad seen from above (the game shows it for the shoulder buttons): drawn here, with the four names."""
    im = im.copy(); im.paste((0, 0, 0, 0), clear); x0, y0, x1, y1 = box; W, H = x1 - x0, y1 - y0; q = 4; b = Image.new('RGBA', (W * q, H * q)); d = ImageDraw.Draw(b)
    def R(u0, v0, u1, v1, r, fill, edge=None): d.rounded_rectangle([u0 * W * q, v0 * H * q, u1 * W * q, v1 * H * q], r * H * q, fill=fill, outline=edge, width=q if edge else 0)
    for s in (0, 1):
        u = (lambda a, c: (a, c)) if not s else (lambda a, c: (1 - c, 1 - a))
        a, c = u(.015, .30); R(a, .30, c, .97, .32, (38, 39, 42, 255), (16, 16, 18, 255))      # the grip
        a, c = u(.06, .33); R(a, .50, c, .90, .12, (62, 64, 68, 255), (18, 18, 20, 255)); zc = (a + c) / 2   # ZL / ZR
        a, c = u(.07, .36); R(a, .20, c, .43, .09, (76, 78, 83, 255), (18, 18, 20, 255)); lc = (a + c) / 2   # L / R
        for n, cx, cy, h in (('RL'[1 - s] if False else ('R' if s else 'L'), lc, .315, .15), ('ZR' if s else 'ZL', zc, .70, .2)):
            m = letters((W, H), n, cx * W, cy * H, h * H, .2).resize((W * q, H * q), Image.LANCZOS); b.paste((236, 236, 238, 255), (0, 0), m)
    R(.28, .12, .72, .62, .12, (47, 48, 52, 255), (16, 16, 18, 255)); R(.44, .28, .56, .42, .05, (12, 12, 13, 255), (90, 92, 96, 255)); R(.385, .32, .405, .38, .03, (150, 152, 156, 255))
    for s in (.2, .8): R(s - .045, .02, s + .045, .13, .05, (58, 60, 64, 255), (18, 18, 20, 255)); R(s - .02, .12, s + .02, .21, .02, (40, 41, 44, 255))
    im.alpha_composite(b.resize((W, H), Image.LANCZOS), (x0, y0)); return im


def drawings():
    """(archive, entry) -> what to do with its texture."""
    R = {}
    for n in 'abxy': R[P + n + '.big', '2'] = face
    for n, t in (('lb', ['L']), ('rb', ['R']), ('lt', ['ZL']), ('rt', ['ZR']), ('ltrt', ['ZL', 'ZR'])): R[P + n + '.big', '2'] = lambda im, t=t: shoulder(im, t)
    R[P + 'lbrb.big', '2'] = lambda im: shoulder(im, ['L']); R[P + 'lbrb.big', '5'] = lambda im: shoulder(im, ['R'])
    for s, t in (('l', 'L'), ('r', 'R')):
        for k in ('', '_all', '_d', '_l', '_lr', '_none', '_r', '_u', '_ud'): R[P + s + 'as' + k + '.big', '2'] = lambda im, t=t, h=(16 if k == '_none' else 11.5 if k else 11): rename(im, t, h)
        R[P + s + '3.big', '2'] = lambda im, t=t: rename(im, t, 11)
    for k in ('', '_all', '_d', '_l', '_lr', '_lrd', '_r', '_u', '_ud'): R[P + 'dpad' + k + '.big', '2'] = lambda im, k=k: dpad(im, not k)
    R[P + 'start.big', '2'] = lambda im: pill(im, '+'); R[P + 'select.big', '2'] = lambda im: pill(im, '-'); R[P + 'hud.big', '2'] = home
    for e in ('5', '10', '15'): R[P + 'controllers.big', e] = pad_icon
    R[P + 'controllers.big', '17'] = lambda im: pad_shadow(im, (0, 0, 31, 23))
    R['data/ui/game/components/fifacontrollerdisplay.big', '2'] = pad_icon; R['data/ui/external/ion_sports07/components/stdcontroller.big', '26'] = pad_icon
    R['data/ui/game/components/fifacontroller.big', '4'] = lambda im: pad_shadow(im, (0, 0, 60, 44))
    C = 'data/ui/artassets/controllerimage/'
    R[C + 'controller_xbox360.big', '6'] = lambda im: above(photo(im, (24, 6, 328, 214), (0, 0, 512, 218)), (40, 226, 312, 344), (0, 218, 512, 512))
    R[C + 'controller_xbox360_h.big', '4'] = lambda im: above(photo(im, (302, 4, 600, 204), (299, 0, 1024, 256)), (14, 34, 286, 152), (0, 0, 299, 256))
    R[C + 'singlecontroller_x360.big', '6'] = lambda im: photo(im, (12, 4, 130, 86), (0, 0, 256, 128))
    return R


# ---- the game's archives and textures ------------------------------------------------------------------------------------------
class Game:
    def __init__(self, folder):
        self.where = {}
        for r, _, fs in os.walk(folder):
            for f in fs:
                if not (f.lower().startswith('data') and f.lower().endswith('.big')): continue
                h = open(os.path.join(r, f), 'rb'); m, _, n, size = struct.unpack('>4sIII', h.read(16))
                if m != b'BIG4' and m != b'BIGF': continue
                h.seek(0); t = h.read(size + 16); o = 16
                for _ in range(n):
                    a, s = struct.unpack_from('>II', t, o); e = t.index(b'\0', o + 8); self.where.setdefault(t[o + 8:e].decode('latin1').lower(), (h.name, a, s)); o = e + 1

    def get(self, name):
        f, a, s = self.where[name.lower()]; h = open(f, 'rb'); h.seek(a); return h.read(s)


def tiled(x, y, width):  # block -> its place, for blocks of 16 bytes
    p = (width + 31) & ~31; macro = ((x >> 5) + (y >> 5) * (p >> 5)) << 11; micro = ((x & 7) + ((y & 0xE) << 2)) << 4; o = macro + ((micro & ~0xF) << 1) + (micro & 0xF) + ((y & 1) << 4)
    return (((o & ~0x1FF) << 3) + ((y & 16) << 7) + ((o & 0x1C0) << 2) + (((((y & 8) >> 2) + (x >> 3)) & 3) << 6) + (o & 0x3F)) >> 4


class Texture:
    """The one DXT5 texture of an XPR2 file, tiled and with its 16-bit halves swapped, as the game keeps it."""
    def __init__(self, d):
        head, self.size = struct.unpack('>II', d[4:12]); assert d[:4] == b'XPR2' and struct.unpack('>I', d[12:16])[0] == 1
        o = struct.unpack('>I', d[20:24])[0]; f = struct.unpack('>6I', d[12 + o + 28:12 + o + 52]); assert f[1] & 0x3F == 0x14 and f[0] >> 31 and (f[1] >> 6) & 3 == 1
        self.w, self.h, pitch = (f[2] & 0x1FFF) + 1, ((f[2] >> 13) & 0x1FFF) + 1, ((f[0] >> 22) & 0x1FF) * 32; self.raw = d[12 + head:12 + head + self.size]
        self.place = [tiled(x, y, pitch // 4) for y in range(self.h // 4) for x in range(self.w // 4)]
        b = np.frombuffer(self.raw, '>u2').reshape(-1, 8)[self.place]; self.blocks = [r.astype('<u2').tobytes() for r in b]; self.image = dxt5.decode(b''.join(self.blocks), (self.w, self.h))


def fnv(raw):  # the program makes the same one over the texture's 64-bit words
    h = 0xCBF29CE484222325
    for v in struct.unpack('>%dQ' % (len(raw) // 8), raw): h = ((h ^ v) * 0x100000001B3) & (1 << 64) - 1; h ^= h >> 29
    return h


def texture(g, big, entry):
    d = unchunk_file(g.get(big)); return Texture(unchunk_file({n.strip('/'): d[a:a + s] for n, a, s in big_entries(b'BIG4' + d[4:])}[entry]))


def changes(t, new):  # the blocks to write over the texture so that it shows `new`
    before, after = np.asarray(t.image).astype(int), np.asarray(new).astype(int); enc = dxt5.encode(new); ch = []
    for i, p in enumerate(t.place):
        y, x = divmod(i, t.w // 4); a, b = before[y * 4:y * 4 + 4, x * 4:x * 4 + 4], after[y * 4:y * 4 + 4, x * 4:x * 4 + 4]
        if np.abs(a - b).max() > 6 and enc[16 * i:16 * i + 16] != t.blocks[i]: ch.append((p, struct.unpack('>2Q', np.frombuffer(enc[16 * i:16 * i + 16], '<u2').astype('>u2').tobytes())))
    return ch


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--game', required=True); ap.add_argument('--sheet'); ap.add_argument('--write', action='store_true'); o = ap.parse_args(); g = Game(o.game); seen = {}; swapped = {}; pairs = []
    for (big, entry), draw in drawings().items():
        t = texture(g, big, entry); h = fnv(t.raw); new = draw(t.image); pairs.append((big.split('/')[-1][:-4] + '/' + entry, t.image, new))
        if h not in seen: seen[h] = (big.split('/')[-1] + ' ' + entry, t.size, changes(t, new))
    for n, other in zip('abxy', 'bayx'):  # by position: the letter the Switch has where the Xbox has `n`
        t = texture(g, P + n + '.big', '2'); new = face(texture(g, P + other + '.big', '2').image); pairs.append((n + ' by position', t.image, new)); swapped[fnv(t.raw)] = (n + '.big 2, by position', t.size, changes(t, new))
    if o.sheet:
        S_ = Image.new('RGBA', (8 * 172, 90 * 90), (90, 90, 110, 255)); d = ImageDraw.Draw(S_); x = y = 0
        for n, a, b in pairs:
            if a.width > 130: continue
            a, b = [i.crop((0, 0, min(i.width, 64), min(i.height, 64))) for i in (a, b)]; k = 80 / max(a.size); s = (int(a.width * k), int(a.height * k)); S_.alpha_composite(a.resize(s, 0), (x, y)); S_.alpha_composite(b.resize(s, 0), (x + 84, y)); d.text((x, y + 80), n, fill='white'); x += 172
            if x >= S_.width: x = 0; y += 92
        y += 92; S_.crop((0, 0, S_.width, y)).save(o.sheet); B = [p for p in pairs if p[1].width > 130]; T = Image.new('RGBA', (max(p[1].width for p in B) * 2 + 8, sum(p[1].height for p in B)), (150, 150, 170, 255)); y = 0
        for n, a, b in B: T.alpha_composite(a, (0, y)); T.alpha_composite(b, (a.width + 8, y)); y += a.height
        T.save(o.sheet.replace('.png', '_big.png'))
    print(len(pairs), 'pictures,', len(seen), 'different,', sum(len(c[2]) for c in seen.values()) * 16, 'bytes of blocks')
    if o.write:
        with open(OUT, 'w', encoding='utf8', newline='\n') as f:
            f.write('// Made by tools/wc14_button_art.py: the blocks (DXT5, as the game keeps them) that turn its Xbox button pictures into a Switch\'s.\n// Credits and licences: app/nx_prompts/README.md.\n')
            for table, name, few in ((seen, 'kArt', 'kPictures'), (swapped, 'kPlace', 'kByPosition')):
                for k, (h, (n, size, ch)) in enumerate(sorted(table.items())):
                    f.write('static constexpr Block %s%d[] = {  // %s\n' % (name, k, n))
                    for i in range(0, len(ch), 3): f.write(' '.join('{%d,0x%X,0x%X},' % (p, a, b) for p, (a, b) in ch[i:i + 3]) + '\n')
                    f.write('};\n')
                f.write('static constexpr Picture %s[] = {\n' % few)
                for k, (h, (n, size, ch)) in enumerate(sorted(table.items())): f.write('    {0x%016XULL, %d, %s%d, %d},\n' % (h, size, name, k, len(ch)))
                f.write('};\n')
            f.write('static constexpr uint64_t kSidesPad = 0x%016XULL;  // the chosen pad of the side selection\n' % next(h for h, v in seen.items() if v[0] == 'fifacontroller.big 4'))


if __name__ == '__main__':
    main()
