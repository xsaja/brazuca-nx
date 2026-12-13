#!/usr/bin/env python3
"""wc14-nx (2026-12-13): LZX decoding of XMemCompress native streams, after libmspack lzxd (tools/wc14_datax.py)."""
import struct

MIN_MATCH = 2
NUM_CHARS = 256
PRETREE_NUM = 20
LEN_NUM = 249
ALIGNED_NUM = 8

EXTRA = [0] * 52
BASE = [0] * 52
_j = 0
for _i in range(0, 52, 2):
    EXTRA[_i] = EXTRA[_i + 1] = _j
    if _i != 0 and _j < 17:
        _j += 1
for _i in range(1, 52):
    BASE[_i] = BASE[_i - 1] + (1 << EXTRA[_i - 1])
SLOTS = {15: 30, 16: 32, 17: 34, 18: 36, 19: 38, 20: 42, 21: 50}


class Bits:
    def __init__(self, data, pos=0):
        self.d = data; self.pos = pos; self.buf = 0; self.n = 0

    def ensure(self, k):
        while self.n < k:
            w = self.d[self.pos] | (self.d[self.pos + 1] << 8) if self.pos + 1 < len(self.d) else 0
            self.pos += 2
            self.buf = ((self.buf << 16) | w) & ((1 << 64) - 1)
            self.n += 16

    def peek(self, k):
        self.ensure(k)
        return (self.buf >> (self.n - k)) & ((1 << k) - 1)

    def read(self, k):
        if k == 0:
            return 0
        v = self.peek(k); self.n -= k
        return v


class Huff:
    def __init__(self, lens):
        self.lens = lens
        self.max = max(lens) if any(lens) else 0
        self.table = {}
        code = 0
        for L in range(1, self.max + 1):
            for sym, l in enumerate(lens):
                if l == L:
                    self.table[(L, code)] = sym
                    code += 1
            code <<= 1

    def decode(self, b):
        if self.max == 0:
            raise ValueError('empty tree')
        code = 0
        for L in range(1, self.max + 1):
            code = (code << 1) | b.read(1)
            s = self.table.get((L, code))
            if s is not None:
                return s
        raise ValueError('bad huffman code')


class Lzx:
    def __init__(self, window_bits=17):
        self.wsize = 1 << window_bits
        self.win = bytearray(self.wsize)
        self.wpos = 0
        self.slots = SLOTS[window_bits]
        self.main_lens = [0] * (NUM_CHARS + self.slots * 8)
        self.len_lens = [0] * LEN_NUM
        self.R = [1, 1, 1]
        self.header_read = False
        self.block_remaining = 0
        self.block_type = 0
        self.intel = False

    def _read_lens(self, b, lens, first, last):
        pre = Huff([b.read(4) for _ in range(PRETREE_NUM)])
        x = first
        while x < last:
            z = pre.decode(b)
            if z == 17:
                y = b.read(4) + 4
                for _ in range(y): lens[x] = 0; x += 1
            elif z == 18:
                y = b.read(5) + 20
                for _ in range(y): lens[x] = 0; x += 1
            elif z == 19:
                y = b.read(1) + 4
                z = pre.decode(b)
                z = (lens[x] - z) % 17
                for _ in range(y): lens[x] = z; x += 1
            else:
                lens[x] = (lens[x] - z) % 17; x += 1

    def frame(self, data, out_len):
        """Decodes one frame (out_len bytes) from its own compressed bytes."""
        b = Bits(data)
        out = bytearray()
        if not self.header_read:
            if b.read(1):
                self.intel = True
                b.read(16); b.read(16)
            self.header_read = True
        todo = out_len
        while todo > 0:
            if self.block_remaining == 0:
                if self.block_type == 3:  # the uncompressed block ended: realign
                    if self.block_len & 1:
                        b.pos += 1
                    b.buf = 0; b.n = 0
                self.block_type = b.read(3)
                hi = b.read(16); lo = b.read(8)
                self.block_remaining = self.block_len = (hi << 8) | lo
                if self.block_type == 2:
                    self.aligned = Huff([b.read(3) for _ in range(ALIGNED_NUM)])
                if self.block_type in (1, 2):
                    self._read_lens(b, self.main_lens, 0, NUM_CHARS)
                    self._read_lens(b, self.main_lens, NUM_CHARS, NUM_CHARS + self.slots * 8)
                    self.main = Huff(self.main_lens)
                    self._read_lens(b, self.len_lens, 0, LEN_NUM)
                    self.lent = Huff(self.len_lens) if any(self.len_lens) else None
                elif self.block_type == 3:
                    b.ensure(16)
                    if b.n > 16:
                        b.pos -= 2
                    b.buf = 0; b.n = 0
                    self.R = list(struct.unpack_from('<III', data, b.pos)); b.pos += 12
                else:
                    raise ValueError('bad block type %d' % self.block_type)
            this = min(self.block_remaining, todo)
            self.block_remaining -= this
            todo -= this
            if self.block_type == 3:
                chunk = data[b.pos:b.pos + this]; b.pos += this
                for c in chunk:
                    self.win[self.wpos] = c; self.wpos = (self.wpos + 1) % self.wsize
                out += chunk
                continue
            while this > 0:
                m = self.main.decode(b)
                if m < NUM_CHARS:
                    self.win[self.wpos] = m; self.wpos = (self.wpos + 1) % self.wsize
                    out.append(m); this -= 1
                    continue
                m -= NUM_CHARS
                ml = m & 7
                if ml == 7:
                    ml += self.lent.decode(b)
                ml += MIN_MATCH
                slot = m >> 3
                R = self.R
                if slot == 0:
                    off = R[0]
                elif slot == 1:
                    off = R[1]; R[1] = R[0]; R[0] = off
                elif slot == 2:
                    off = R[2]; R[2] = R[0]; R[0] = off
                else:
                    extra = EXTRA[slot]
                    off = BASE[slot] - 2
                    if self.block_type == 2:
                        if extra > 3:
                            off += b.read(extra - 3) << 3
                            off += self.aligned.decode(b)
                        elif extra == 3:
                            off += self.aligned.decode(b)
                        elif extra > 0:
                            off += b.read(extra)
                    else:
                        off += b.read(extra)
                    R[2] = R[1]; R[1] = R[0]; R[0] = off
                for _ in range(ml):
                    c = self.win[(self.wpos - off) % self.wsize]
                    self.win[self.wpos] = c; self.wpos = (self.wpos + 1) % self.wsize
                    out.append(c)
                this -= ml
                # a match may run past this block's end into the next (libmspack allows it; rare)
                if this < 0:
                    self.block_remaining += this  # the overrun belongs to the next block's count
                    todo += this
                    this = 0
        if self.intel:
            raise NotImplementedError('E8 translation')
        return bytes(out)


def xmem_decompress(data, out_len, window_bits=17):
    """XMemDecompress's native stream: frames of [FF u16 frame_size] u16 block_size, big-endian."""
    lzx = Lzx(window_bits)
    pos = 0; out = bytearray()
    while pos + 2 <= len(data) and len(out) < out_len:
        hi = data[pos]; lo = data[pos + 1]; pos += 2
        block = (hi << 8) | lo; frame = 0x8000
        if hi == 0xFF:
            frame = (lo << 8) | data[pos]; pos += 1
            block = (data[pos] << 8) | data[pos + 1]; pos += 2
        if block == 0 or frame == 0:
            break
        out += lzx.frame(data[pos:pos + block], min(frame, out_len - len(out)))
        pos += block
    return bytes(out)
