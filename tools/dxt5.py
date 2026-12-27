# SPDX-License-Identifier: BSD-3-Clause
"""DXT5 (BC3) encoder, decoder and DDS writer, for texture-replacement candidates (Pillow + NumPy only).

Writes the same container layout as Street12-NX's replacement textures: `DDS ` header, flags 0x81007 (caps, height,
width, pixel format, linear size), FourCC `DXT5`, one mip level, caps 0x1000.

Encoder, per 4x4 block:
* colour: endpoints from the alpha-weighted principal axis and from the bounding box. Each candidate is quantised
  to RGB565 and the indices are assigned. Then two least-squares endpoint refinements run, and the candidate with
  the lowest alpha-weighted error is kept. BC3 colour blocks always decode in four-colour mode, so c0 > c1 is
  enforced by swapping endpoints and remapping indices. Saturated details on dark surfaces (callout leaders, for
  example) are block extremes on the principal axis, so they keep their hue;
* alpha: 8-value mode (a0 > a1) and 6-value mode (with explicit 0 and 255) are both tried, and the lower error kept.

Usage: python tools/dxt5.py in.png out.dds [--check]   (--check decodes and prints PSNR)
"""
import argparse
import struct

import numpy as np
from PIL import Image


def _blocks(a):
    h, w = a.shape[:2]
    H, W = (h + 3) // 4 * 4, (w + 3) // 4 * 4
    p = np.zeros((H, W, 4), np.float32)
    p[:h, :w] = a
    p[h:, :w] = p[h - 1:h, :w]
    p[:, w:] = p[:, w - 1:w]
    return p.reshape(H // 4, 4, W // 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 4), (H // 4, W // 4)


def _q565(c):
    c = np.clip(np.round(c), 0, 255)
    r, g, b = (np.round(c[..., 0] * 31 / 255)).astype(np.int32), (np.round(c[..., 1] * 63 / 255)).astype(np.int32), \
        (np.round(c[..., 2] * 31 / 255)).astype(np.int32)
    code = (r << 11) | (g << 5) | b
    return code, _d565(code)


def _d565(code):
    r, g, b = (code >> 11) & 31, (code >> 5) & 63, code & 31
    return np.stack([(r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)], -1).astype(np.float32)


def _assign(rgb, w, e0, e1):
    pal = np.stack([e0, e1, (2 * e0 + e1) / 3, (e0 + 2 * e1) / 3], 1)  # (N,4,3) in index order 0..3
    d = ((rgb[:, :, None, :] - pal[:, None, :, :]) ** 2).sum(-1)  # (N,16,4)
    idx = d.argmin(-1)
    err = (np.take_along_axis(d, idx[..., None], -1)[..., 0] * w).sum(1)
    return idx, err


T = np.array([0.0, 1.0, 1 / 3, 2 / 3], np.float32)  # weight of e1 for indices 0..3


def _refine(rgb, w, idx):
    t = T[idx]
    a, b = (1 - t), t
    ww = w + 1e-6
    A11, A12, A22 = (ww * a * a).sum(1), (ww * a * b).sum(1), (ww * b * b).sum(1)
    B1, B2 = (ww[..., None] * a[..., None] * rgb).sum(1), (ww[..., None] * b[..., None] * rgb).sum(1)
    det = A11 * A22 - A12 * A12
    ok = np.abs(det) > 1e-6
    det = np.where(ok, det, 1)
    e0 = (A22[:, None] * B1 - A12[:, None] * B2) / det[:, None]
    e1 = (A11[:, None] * B2 - A12[:, None] * B1) / det[:, None]
    return np.where(ok[:, None], e0, np.nan), np.where(ok[:, None], e1, np.nan)


def _colour(blk):
    rgb, w = blk[..., :3], np.maximum(blk[..., 3] / 255, 0.02)
    mean = (rgb * w[..., None]).sum(1) / w.sum(1)[:, None]
    x = rgb - mean[:, None]
    cov = np.einsum('nki,nkj,nk->nij', x, x, w)
    v = np.ones((len(blk), 3), np.float32)
    for _ in range(8):
        v = np.einsum('nij,nj->ni', cov, v)
        v /= np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
    proj = np.einsum('nki,ni->nk', x, v)
    cands = [(mean + proj.min(1)[:, None] * v, mean + proj.max(1)[:, None] * v), (rgb.min(1), rgb.max(1))]
    best = None
    for e0, e1 in cands:
        for _ in range(3):
            c0, d0 = _q565(e0)
            c1, d1 = _q565(e1)
            idx, err = _assign(rgb, w, d0, d1)
            if best is None:
                best = [c0, c1, idx, err]
            else:
                better = err < best[3]
                for k, val in enumerate((c0, c1, idx, err)):
                    best[k] = np.where(better[:, None] if val.ndim == 2 else better, val, best[k])
            r0, r1 = _refine(rgb, w, idx)
            e0 = np.where(np.isnan(r0), e0, r0)
            e1 = np.where(np.isnan(r1), e1, r1)
    c0, c1, idx, _ = best
    swap = c0 < c1
    c0, c1 = np.where(swap, c1, c0), np.where(swap, c0, c1)
    remap = np.array([1, 0, 3, 2])
    idx = np.where(swap[:, None], remap[idx], idx)
    idx = np.where((c0 == c1)[:, None], 0, idx)
    return c0, c1, idx


def _alpha_palette(a0, a1):
    """The decoder's palette (N, 8) for endpoints a0, a1 (integer arithmetic as in decode())."""
    a0, a1 = a0.astype(np.int64)[:, None], a1.astype(np.int64)[:, None]
    k6, k4 = np.arange(1, 7)[None], np.arange(1, 5)[None]
    p8 = np.concatenate([a0, a1, ((7 - k6) * a0 + k6 * a1 + 3) // 7], 1)
    p6 = np.concatenate([a0, a1, ((5 - k4) * a0 + k4 * a1 + 2) // 5, 0 * a0, 0 * a0 + 255], 1)
    return np.where(a0 > a1, p8, p6).astype(np.float32)


def _alpha(blk):
    a = blk[..., 3]
    hi, lo = a.max(1), a.min(1)
    inner = (a > 0) & (a < 255)
    ilo = np.where(inner.any(1), np.where(inner, a, 255).min(1), 0)
    ihi = np.where(inner.any(1), np.where(inner, a, 0).max(1), 255)
    cands = [(hi, lo), (ilo, ihi)]  # 8-value mode when hi > lo; 6-value mode with explicit 0 and 255
    best = None
    for e0, e1 in cands:
        e0, e1 = np.round(e0).astype(np.int64), np.round(e1).astype(np.int64)
        pal = _alpha_palette(e0, e1)
        d = np.abs(a[:, :, None] - pal[:, None, :])
        idx = d.argmin(-1)
        err = (np.take_along_axis(d, idx[..., None], -1)[..., 0] ** 2).sum(1)
        if best is None:
            best = [e0, e1, idx, err]
        else:
            b = err < best[3]
            best = [np.where(b, e0, best[0]), np.where(b, e1, best[1]), np.where(b[:, None], idx, best[2]),
                    np.where(b, err, best[3])]
    return best[0], best[1], best[2]


def encode(im):
    """RGBA image -> DXT5 block bytes (row-major blocks)."""
    a = np.asarray(im.convert('RGBA')).astype(np.float32)
    blk, (bh, bw) = _blocks(a)
    a0, a1, ai = _alpha(blk)
    c0, c1, ci = _colour(blk)
    abits = (ai.astype(np.uint64) << (3 * np.arange(16, dtype=np.uint64))).sum(1)
    cbits = (ci.astype(np.uint64) << (2 * np.arange(16, dtype=np.uint64))).sum(1)
    out = bytearray()
    for i in range(len(blk)):
        out += struct.pack('<BB', int(a0[i]), int(a1[i])) + int(abits[i]).to_bytes(6, 'little')
        out += struct.pack('<HHI', int(c0[i]), int(c1[i]), int(cbits[i]))
    return bytes(out)


def decode(data, size):
    """DXT5 block bytes -> RGBA image (reference decoder, used to verify the encoder)."""
    w, h = size
    bw, bh = (w + 3) // 4, (h + 3) // 4
    out = np.zeros((bh * 4, bw * 4, 4), np.uint8)
    for i in range(bw * bh):
        b = data[16 * i:16 * i + 16]
        a0, a1 = b[0], b[1]
        if a0 > a1:
            pal = [a0, a1] + [((7 - k) * a0 + k * a1 + 3) // 7 for k in range(1, 7)]
        else:
            pal = [a0, a1] + [((5 - k) * a0 + k * a1 + 2) // 5 for k in range(1, 5)] + [0, 255]
        abits = int.from_bytes(b[2:8], 'little')
        c0, c1, cb = struct.unpack('<HHI', b[8:16])
        p0, p1 = _d565(np.array(c0)), _d565(np.array(c1))
        cpal = [p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3]
        by, bx = divmod(i, bw)
        for k in range(16):
            y, x = divmod(k, 4)
            out[by * 4 + y, bx * 4 + x, :3] = np.round(cpal[(cb >> (2 * k)) & 3])
            out[by * 4 + y, bx * 4 + x, 3] = pal[(abits >> (3 * k)) & 7]
    return Image.fromarray(out[:h, :w], 'RGBA')


def dds_header(w, h):
    linear = max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * 16
    hdr = struct.pack('<4s7I', b'DDS ', 124, 0x81007, h, w, linear, 0, 1) + b'\0' * 44
    hdr += struct.pack('<2I4s5I', 32, 0x4, b'DXT5', 0, 0, 0, 0, 0)
    hdr += struct.pack('<5I', 0x1000, 0, 0, 0, 0)
    return hdr


def write_dds_dxt5(path, im):
    im = im.convert('RGBA')
    data = encode(im)
    with open(path, 'wb') as f:
        f.write(dds_header(*im.size) + data)
    return data


def psnr(a, b, mask=None):
    x, y = np.asarray(a, np.float64), np.asarray(b, np.float64)
    d = (x - y) ** 2
    if mask is not None:
        d = d[mask]
    mse = d.mean() if d.size else 0.0
    return float('inf') if mse == 0 else 10 * np.log10(255 ** 2 / mse)


def check(src, data):
    """PSNR of the decoded texture: colour where visible (alpha >= 128) and alpha everywhere."""
    dec = np.asarray(decode(data, src.size)).astype(np.float64)
    s = np.asarray(src.convert('RGBA')).astype(np.float64)
    vis = s[..., 3] >= 128
    return {'rgb_psnr_visible': round(float(psnr(s[..., :3], dec[..., :3], vis)), 2),
            'alpha_psnr': round(float(psnr(s[..., 3], dec[..., 3])), 2)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('src')
    ap.add_argument('dst')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    im = Image.open(a.src).convert('RGBA')
    data = write_dds_dxt5(a.dst, im)
    print(a.dst, im.size, check(im, data) if a.check else '')


if __name__ == '__main__':
    main()
