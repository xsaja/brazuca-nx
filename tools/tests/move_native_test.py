#!/usr/bin/env python3
"""wc14-nx (2026-12-26): the native of app/src/cpu/hot/wc14_move_natives.h (Moves) against the generated sub_82F63E40, on the PC, bit
for bit (guest_pair.py).

The searches of a real match (out/capt67: four pictures of the memory and the calls made in them; git-ignored: without them only the
invented ones), those searches with some of their bytes changed, and invented ones: any groups, ends out of order, rows of any bytes,
addresses out of line or on top of each other. Compared: all guest memory but the dead stack, r1, that a declined call wrote nothing,
the pages marked.
Run: py -E tools/tests/move_native_test.py [seed]
"""
import mmap, os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guest_pair as gp

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 20261226
WHICH = 5  # its number in the pictures (out/t/n67/paths.py)
R3, R4 = 0, 4  # places in the register block: r3 r0 r1 r2 r4 r5 ..


def real():
    out = []
    for k in range(4):
        at = gp.ROOT + '/out/capt67/%s%d.' 
        if not os.path.exists(at % ('calls', k) + 'bin'):
            continue
        index = {int(x.split()[0], 16): i for i, x in enumerate(open(at % ('mem', k) + 'txt')) if x.strip()}
        with open(at % ('mem', k) + 'bin', 'rb') as f:
            photo = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        b, o = open(at % ('calls', k) + 'bin', 'rb').read(), 0
        while o + 16 <= len(b) and b[o:o + 4] == b'REC3':
            which, _, n = struct.unpack_from('<III', b, o + 4)
            regs = [struct.unpack_from('<Q', b, o + 16 + 8 * i)[0] & 0xFFFFFFFF for i in range(9)]
            o, own = o + 16 + 0x1200, []
            for _ in range(n):
                a, size = struct.unpack_from('<II', b, o)
                own.append((a, b[o + 8:o + 8 + size]))
                o += 8 + size
            if which != WHICH:
                continue

            def read(a, size):
                got = bytearray()
                for p in range(a & ~0xFFFF, a + size, 0x10000):
                    lo, hi = max(a, p), min(a + size, p + 0x10000)
                    got += photo[index[p] * 0x10000 + lo - p:index[p] * 0x10000 + hi - p]
                for at_, data in own:
                    lo, hi = max(a, at_), min(a + size, at_ + len(data))
                    if lo < hi:
                        got[lo - a:hi - a] = data[lo - at_:hi - at_]
                return bytes(got)
            search = read(regs[0], 144)
            word = lambda i: struct.unpack_from('>I', search, i)[0]
            first, last = regs[5] // 16, (regs[6] + 15) // 16
            wish, rows = read(regs[4], 16 * (word(112) + 4)), word(52)
            table = read(word(128) + 16 * rows * first, 16 * rows * (last - first))
            seven = read(0x83CD9B70, 16)
            out.append(struct.pack('<6I', regs[5], regs[6], len(wish), len(table), 0, 0) + seven + search + wish + table)
    return {'moves.bin': b''.join(out)}, len(out)


MAIN = r'''
constexpr uint32_t kAt = 0xA1000000u, kSize = 0x40000u, kSp = kAt + 0x3F000u, kDead = kAt + 0x3E000u;
constexpr uint32_t kSearch = kAt + 0x400, kWish = kAt + 0x1000, kPlace = kAt + 0x4000, kTab = kAt + 0x8000, kRoom = 0x34000;
static std::vector<uint8_t> before(kSize), want(kSize), marks(kSize >> 12);
int main(int argc, char** argv) {
  if (!Memory(kAt, kSize) || argc < 2) return 1;
  static const auto file = File(argv[1]);
  static std::vector<const uint8_t*> at;
  for (size_t o = 0; o + 184 <= file.size();) { const uint32_t* h = (const uint32_t*)&file[o]; at.push_back(&file[o]); o += 184 + h[2] + h[3]; }
  static PPCContext c0, c1;
  static uint8_t* const m = M(kAt);
  static uint64_t ran[3] = {}, left[3] = {}, bad = 0, wrote = 0, cards = 0, t0 = 0, t1 = 0, n_time = 0, zeros = 0, blocks = 0;
  const DWORD t = GetTickCount();
  for (uint64_t it = 0; it < at.size() * 8 || GetTickCount() - t < @MS@ / 2; ++it) {
    const uint32_t kind = it < at.size() * 8 ? 0 : at.empty() ? 2 : 1 + R(2);
    for (uint32_t i = 0; i < 0x6000; i += 4) W(kAt + i, uint32_t(rng()));
    uint32_t from, to, first;
    std::memset(M(0x83CD9B70), 0x7F, 16);
    if (kind < 2) {
      const uint8_t* p = at[kind ? rng() % at.size() : it % at.size()]; const uint32_t* h = (const uint32_t*)p;
      from = h[0], to = h[1], first = from / 16;
      if (h[2] > 0x2000 || h[3] > kRoom) { std::printf("too big\n"); return 6; }
      std::memcpy(M(0x83CD9B70), p + 24, 16); std::memcpy(M(kSearch), p + 40, 144); std::memcpy(M(kWish), p + 184, h[2]); std::memcpy(M(kTab), p + 184 + h[2], h[3]);
      if (kind) {
        for (uint32_t i = R(30); i--;) M(kWish + rng() % h[2])[0] = uint8_t(rng());
        for (uint32_t i = R(300); i-- && h[3];) M(kTab + rng() % h[3])[0] = uint8_t(rng());
        if (!R(6)) W(kSearch + 60 + 4 * R(14), R(60));
      }
    } else {
      from = R(3) ? 16 * R(40) : R(640), to = from + (R(20) ? R(80) : 0), first = from / 16;
      uint32_t k = 0, deep;
      for (uint32_t i = 0; i < 12; ++i) { static const uint32_t each[12] = {1, 2, 3, 4, 2, 2, 2, 2, 2, 2, 2, 2};
        const uint32_t n = R(3) ? 0 : each[i] * (1 + R(3)); k += n; W(kSearch + 60 + 4 * i, k); }
      const uint32_t ones = R(3) ? 0 : 1 + R(4); W(kSearch + 108, k + ones); deep = k + 2 * ones; W(kSearch + 112, k + ones);
      if (!R(8)) W(kSearch + 60 + 4 * R(13), R(30));  // an end out of order
      if (!R(200)) W(kSearch + 60 + 4 * R(14), uint32_t(rng()));
      W(kSearch + 52, deep + R(3));
      const uint32_t like = R(4);  // the rows' bytes: any, few bits, near the wish's
      for (uint32_t i = 0; i < 0x400; i += 16) { const uint8_t v = uint8_t(rng() >> 7); for (uint32_t j = 0; j < 16; ++j) M(kWish + i + j)[0] = R(40) ? v : uint8_t(rng()); }
      for (uint32_t i = 0; i < 0x4000; i += 4) W(kTab + i, like ? uint32_t(rng() | rng()) : uint32_t(rng() & rng()));
      if (like == 3) for (uint32_t i = 0; i < 0x4000; ++i) M(kTab + i)[0] = uint8_t(M(kWish + (i / 16 % (deep + 1)) * 16)[0] + R(9) - 4);
    }
    W(kSearch + 128, kTab - 16 * BE(M(kSearch + 52)) * first);
    std::memset(&c0, 0, sizeof(c0)); c0.fpscr.InitHost(); c0.fpscr.enableFlushModeUnconditional();
    c0.r1.u64 = kSp; c0.r13.u64 = kAt; c0.r3.u64 = kSearch; c0.r4.u64 = kWish; c0.r5.u64 = from; c0.r6.u64 = to; c0.r7.u64 = kPlace - 16 * first; c0.r8.u64 = kAt + 0x800;
    if (kind && !R(30)) { const uint32_t w = R(4);  // on top of each other or out of line
      if (w == 0) c0.r7.u64 = (R(2) ? kWish : kTab) + 16 * R(20) - 16 * first; else if (w == 1) c0.r7.u64 += R(16); else if (w == 2) c0.r4.u64 += R(16); else c0.r7.u64 = kSearch - 16 * first; }
    if (kind && !R(300)) M(0x83CD9B70)[R(16)] = uint8_t(rng());
    c1 = c0;
    std::memcpy(before.data(), m, kSize); std::memset(g_base + (kAt >> 12), 1, kSize >> 12);
    g_who = "native"; uint64_t q = __rdtsc(); const bool ok = ::wc14::match::Moves(c1, g_base); const uint64_t q1 = __rdtsc() - q;
    if (!ok) { ++left[kind]; if (std::memcmp(m, before.data(), kSize)) ++wrote; continue; }
    std::memcpy(want.data(), m, kSize); std::memcpy(marks.data(), g_base + (kAt >> 12), kSize >> 12);
    std::memcpy(m, before.data(), kSize); std::memset(g_base + (kAt >> 12), 1, kSize >> 12);
    g_who = "original"; q = __rdtsc(); __imp__sub_82F63E40(c0, g_base); const uint64_t q0 = __rdtsc() - q;
    ++ran[kind]; if (!kind && it >= at.size()) t0 += q0, t1 += q1, ++n_time;
    for (uint32_t b = first; b < (to + 15) / 16; ++b) { ++blocks; uint64_t v[2]; std::memcpy(v, M(kPlace + 16 * (b - first)), 16); zeros += !(v[0] | v[1]); }
    bool diff = c1.r1.u64 != kSp;
    if (std::memcmp(m, want.data(), kDead - kAt)) { diff = true; if (bad < 6) for (uint32_t i = 0; i < kDead - kAt; ++i) if (m[i] != want[i]) {
      std::printf("call %llu kind %u: +%05X original %02X native %02X, from %u to %u, ends", it, kind, i, m[i], want[i], from, to); for (int k = 0; k < 14; ++k) std::printf(" %u", BE(M(kSearch + 60 + 4 * k))); std::printf("\n"); break; } }
    bad += diff;
    for (uint32_t p = kAt >> 12; p < kDead >> 12; ++p) if (marks[p - (kAt >> 12)] && !g_base[p]) { ++cards; break; }
  }
  if (n_time) std::printf("real calls: original %llu cycles, native %llu\n", t0 / n_time, t1 / n_time);
  std::printf("compared: real %llu (left %llu), real changed %llu (left %llu), invented %llu (left %llu); blocks %llu, all 0 in %llu\n", ran[0], left[0], ran[1], left[1], ran[2], left[2], blocks, zeros);
  std::printf("different %llu; declined and wrote %llu; pages not marked %llu\nleft for:", bad, wrote, cards);
  static const char* const why[] = {"off", "address", "shape", "space", "table", "overlap"};
  for (uint32_t k = 0; k < 6; ++k) { uint64_t n = 0; for (auto& s : ::wc14::match::g_tally[::wc14::match::kMoves]) n += s.why[k]; std::printf(" %s %llu", why[k], n); }
  const bool fail = bad || wrote || cards || ran[2] < 50000 || (!at.empty() && (left[0] || ran[1] < 50000));
  std::printf("\n%s\n", fail ? "FAILED" : "OK");
  return fail;
}
'''

if __name__ == '__main__':
    files, n = real()
    print(n, 'searches of a real match')
    sys.exit(gp.both(MAIN, ['82F63E40'], SEED, files))
