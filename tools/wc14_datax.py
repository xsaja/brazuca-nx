#!/usr/bin/env python3
"""wc14-nx (2026-12-13): reads the game's encrypted archive datax.big (and any EASF entry) on the host.

datax.big is an EA BIG4 archive whose entries are each wrapped in "EASF" (found in default.xex; docs/wc14-notes.md,
"datax.big and EASF"):
  - a 48-byte header: "EASF", u32 plaintext size (big-endian), an 8-byte key id ("datax   "), then the SHA-256 of
    the first 32 plaintext bytes (the game checks it);
  - then AES-128-CBC from byte 48, the IV being the key itself, PKCS#7 padding. The key is the game's, so it is not in
    this repository: put it, as 32 hexadecimal digits, in out/datax.key (never committed), or give --key-file. Without
    it --list still works. The port does not need this tool to be built: a run of the PC build collects the shaders
    (docs/building.md).
The plaintext is usually an EA chunked stream: "chunkzip" (raw deflate chunks, type 1) or "chunklzx" (XMemCompress
LZX chunks, type 3, window 2^17; tools/xmem_lzx.py). Its header is 0x28 bytes {magic, u32 version, u32 total, u32 chunk
size, u32 count, u32 alignment}; each chunk's 8 bytes {u32 size, u32 type} sit right before its 16-aligned data.

  python -I tools/wc14_datax.py <game>/datax.big --out out/datax     (every entry; a nested .big into <name>.d/)
  python -I tools/wc14_datax.py <game>/datax.big --list
"""
import argparse
import hashlib
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmem_lzx import xmem_decompress  # noqa: E402


# --- AES-128 (FIPS-197) --------------------------------------------------------------------------------------------
def _xt(a):
    return ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else a << 1


def _mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _xt(a)
        b >>= 1
    return r


SBOX = [0] * 256
INV_SBOX = [0] * 256
_p = _q = 1
while True:
    _p = _p ^ ((_p << 1) & 0xFF) ^ (0x1B if _p & 0x80 else 0)
    _q ^= _q << 1
    _q ^= _q << 2
    _q ^= _q << 4
    _q &= 0xFF
    if _q & 0x80:
        _q ^= 0x09
    SBOX[_p] = _q ^ ((_q << 1 | _q >> 7) & 0xFF) ^ ((_q << 2 | _q >> 6) & 0xFF) ^ ((_q << 3 | _q >> 5) & 0xFF) ^ \
        ((_q << 4 | _q >> 4) & 0xFF) ^ 0x63
    if _p == 1:
        break
SBOX[0] = 0x63
for _i, _v in enumerate(SBOX):
    INV_SBOX[_v] = _i
_M9 = [_mul(x, 9) for x in range(256)]
_M11 = [_mul(x, 11) for x in range(256)]
_M13 = [_mul(x, 13) for x in range(256)]
_M14 = [_mul(x, 14) for x in range(256)]


def expand(key):
    w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    rc = 1
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = t[1:] + t[:1]
            t = [SBOX[b] for b in t]
            t[0] ^= rc
            rc = _xt(rc)
        w.append([a ^ b for a, b in zip(w[i - 4], t)])
    return [sum(w[r * 4:r * 4 + 4], []) for r in range(11)]


def decrypt_block(rk, block):
    s = [a ^ b for a, b in zip(block, rk[10])]
    for r in range(9, -1, -1):
        s = [INV_SBOX[s[(i - 4 * (i % 4)) % 16]] for i in range(16)]
        s = [a ^ b for a, b in zip(s, rk[r])]
        if r:
            n = []
            for c in range(0, 16, 4):
                a0, a1, a2, a3 = s[c:c + 4]
                n += [_M14[a0] ^ _M11[a1] ^ _M13[a2] ^ _M9[a3], _M9[a0] ^ _M14[a1] ^ _M11[a2] ^ _M13[a3],
                      _M13[a0] ^ _M9[a1] ^ _M14[a2] ^ _M11[a3], _M11[a0] ^ _M13[a1] ^ _M9[a2] ^ _M14[a3]]
            s = n
    return bytes(s)


# --- BIG4 ------------------------------------------------------------------------------------------------------------
def big_entries(data):
    """(name, offset, size) of the entries of an EA BIG4 archive held in bytes."""
    if data[:4] != b'BIG4':
        raise ValueError('not BIG4')
    count = struct.unpack_from('>I', data, 8)[0]
    p = 16
    out = []
    for _ in range(count):
        off, size = struct.unpack_from('>II', data, p)
        p += 8
        e = data.index(b'\0', p)
        out.append((data[p:e].decode('latin1'), off, size))
        p = e + 1
    return out


# --- EASF ------------------------------------------------------------------------------------------------------------
KEY_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'out', 'datax.key')
KEYS = {}
_round_keys = {}


def load_key(path):
    with open(path, encoding='ascii') as f:
        key = bytes.fromhex(f.read().strip())
    if len(key) != 16:
        raise ValueError('%s: 32 hexadecimal digits expected' % path)
    KEYS[b'datax   '] = key


def easf_decrypt(e):
    if e[:4] != b'EASF':
        raise ValueError('not EASF')
    size = struct.unpack_from('>I', e, 4)[0]
    kid = bytes(e[8:16])
    if kid not in KEYS:
        raise ValueError('EASF: no key for id %r' % kid)
    key = KEYS[kid]
    rk = _round_keys.setdefault(kid, expand(key))
    body = e[48:]
    prev = key
    out = bytearray()
    for i in range(0, len(body) // 16 * 16, 16):
        blk = body[i:i + 16]
        out += bytes(a ^ b for a, b in zip(decrypt_block(rk, blk), prev))
        prev = blk
    if hashlib.sha256(bytes(out[:32])).digest() != bytes(e[16:48]):
        raise ValueError('EASF: the SHA-256 of the first 32 bytes does not match')
    return bytes(out[:size])


# --- EA chunked streams ----------------------------------------------------------------------------------------------
def unchunk(p):
    if p[:8] not in (b'chunkzip', b'chunklzx'):
        return p  # stored as is (or a kind not handled here: chunkref)
    _ver, total, csize, count, align = struct.unpack_from('>IIIII', p, 8)
    pos = 0x28
    out = bytearray()
    for _ in range(count):
        pos = (pos + 8 + align - 1) // align * align - 8
        sz, typ = struct.unpack_from('>II', p, pos)
        pos += 8
        blk = p[pos:pos + sz]
        want = min(csize, total - len(out))
        if typ == 1:
            out += zlib.decompress(blk, -15)
        elif typ == 3:
            out += xmem_decompress(blk, want, 17)
        else:
            out += blk
        pos += sz
    if len(out) != total:
        raise ValueError('chunked stream: %d bytes of %d' % (len(out), total))
    return bytes(out)


def entry_bytes(raw):
    return unchunk(easf_decrypt(raw)) if raw[:4] == b'EASF' else bytes(raw)


def extract(data, out, prefix, log):
    n = 0
    for name, off, size in big_entries(data):
        try:
            content = entry_bytes(data[off:off + size])
        except Exception as ex:  # noqa: BLE001 (reported, the rest goes on)
            log.append('%s: %s' % (prefix + name, ex))
            continue
        path = os.path.join(out, *(prefix + name).split('/'))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(content)
        n += 1
        if content[:4] == b'BIG4':
            n += extract(content, out, prefix + name + '.d/', log)
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('archive')
    ap.add_argument('--out')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--key-file', default=KEY_FILE)
    a = ap.parse_args()
    data = open(a.archive, 'rb').read()
    if a.list or not a.out:
        for name, off, size in big_entries(data):
            raw = data[off:off + size]
            print('%9d %s %s' % (size, 'EASF' if raw[:4] == b'EASF' else 'raw ', name))
        return
    if not os.path.exists(a.key_file):
        sys.exit('no key: %s is missing (see the top of this file)' % a.key_file)
    load_key(a.key_file)
    log = []
    n = extract(data, a.out, '', log)
    for line in log:
        print('failed:', line)
    print('%d files extracted to %s, %d failed' % (n, a.out, len(log)))


if __name__ == '__main__':
    main()
