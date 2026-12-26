"""wc14-nx (2026-12-24): what the tests of the match's hand natives share (curve_natives_test.py, pose_natives_test.py): the generated
functions and everything they call, taken from app/generated as they are, in one PC program with the natives (clang, the generated
pch), and the pieces of that program every test needs. (audio_natives_test.py, the first of its kind, has its own.)
"""
import concurrent.futures as cf, glob, os, re, struct, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))).replace('\\', '/')
ROOT = re.sub(r'^/([a-z])/', lambda m: m[1].upper() + ':/', ROOT)  # MSYS2's Python: the test program is a Windows one
CLANG = os.environ.get('CLANGXX') or 'C:/Program Files/LLVM/bin/clang++.exe'


def originals(want, cut=()):
    """The functions of `want` (hex names) and all they call: (name -> text of the definition, names without one). `cut`: functions
    left out with all they call, for a stub that only counts (g_cut): what they do matters to nobody."""
    with cf.ThreadPoolExecutor(8) as ex:
        texts = list(ex.map(lambda f: open(f, 'rb').read(), glob.glob(ROOT + '/app/generated/renut_recomp.*.cpp')))
    where = {m[1].decode(): (i, m.start()) for i, t in enumerate(texts) for m in re.finditer(rb'^DEFINE_REX_FUNC\((\w+)\) \{', t, re.M)}
    todo, have, lost = ['sub_' + w for w in want], {'sub_' + c: 'extern "C" REX_FUNC(__imp__sub_%s) { ++g_cut; }\n' % c for c in cut}, set()
    while todo:
        n = todo.pop()
        if n in have or n in lost:
            continue
        if n not in where:
            lost.add(n)
            continue
        i, at = where[n]
        end = re.compile(rb'^\}\r?\n', re.M).search(texts[i], at).end()
        have[n] = texts[i][at:end].decode('utf-8', 'replace').replace('\r\n', '\n')
        code = re.sub(r'//.*', '', have[n])
        todo += [c.removeprefix('__imp__') for c in re.findall(r'\b(\w+)\(ctx, base\)', code)]
        todo += re.findall(r'\bREX_INL\((\w+)\)', code)
    return have, lost


def captured(name, folders=('out/capt', 'out/capt2')):
    """Calls saved from a match on the PC (out/t/capt.py; git-ignored): (register block, [(address, bytes)]) of each."""
    for d in folders:
        path = '%s/%s/%s.bin' % (ROOT, d, name)
        if not os.path.exists(path):
            continue
        b, o = open(path, 'rb').read(), 0
        while o + 16 + 0x300 <= len(b) and b[o:o + 4] == b'REC1':
            n = struct.unpack_from('<I', b, o + 12)[0]
            regs, o, blocks = b[o + 16:o + 16 + 0x300], o + 16 + 0x300, []
            for _ in range(n):
                if o + 8 > len(b):
                    return
                a, size = struct.unpack_from('<II', b, o)
                blocks.append((a, b[o + 8:o + 8 + size]))
                o += 8 + size
            if o > len(b):
                return
            yield regs, blocks


# The program's first part: the pch, one flavour of vmaddfp, the natives, the guest's memory and a random source.
PRELUDE = r'''
#include "renut_pch.h"
#if defined(WC14_POSE_NEON_TEST)
#define SIMDE_ARM_NEON_A32V7_ENABLE_NATIVE_ALIASES
#define SIMDE_ARM_NEON_A64V8_ENABLE_NATIVE_ALIASES
#include <simde/arm/neon.h>
#endif
#include <cmath>
#include <cstdio>
#include <random>
#include <vector>
#include <windows.h>
#undef REX_RO_U32
#undef REX_RO_V128
#define REX_RO_U32(a, v) uint32_t(v)
#define REX_RO_V128(a, hi, lo) simde_mm_set_epi64x((int64_t)(hi), (int64_t)(lo))
#if defined(TEST_FUSED) || defined(TEST_SWITCH)
#undef REX_VMADDFP
#undef REX_VNMSUBFP
#define REX_VMADDFP(a, b, c) _mm_fmadd_ps(a, b, c)
#define REX_VNMSUBFP(a, b, c) _mm_xor_ps(_mm_fmsub_ps(a, b, c), _mm_set1_ps(-0.0f))
#endif
#if defined(TEST_SWITCH)  // the Switch's vrefp: Arm's estimate (its table is architectural) and two steps (tools/tests/newton_once_test.cpp)
static __m128 SwitchVrefp(__m128 x) {
  static const struct Table { int v[256]; Table() { for (unsigned k = 0; k < 256; ++k) { const unsigned b = (1u << 19) / ((256 + k) * 2 + 1); v[k] = int((((b + 1) / 2) & 255) << 15); } } } table;
  const __m128i u = _mm_castps_si128(x), e = _mm_and_si128(_mm_srli_epi32(u, 23), _mm_set1_epi32(255));
  __m128i r = _mm_i32gather_epi32(table.v, _mm_and_si128(_mm_srli_epi32(u, 15), _mm_set1_epi32(255)), 4);
  r = _mm_or_si128(r, _mm_slli_epi32(_mm_sub_epi32(_mm_set1_epi32(253), e), 23));
  r = _mm_andnot_si128(_mm_cmpgt_epi32(e, _mm_set1_epi32(252)), r);
  r = _mm_blendv_epi8(r, _mm_set1_epi32(0x7F800000), _mm_cmpeq_epi32(e, _mm_setzero_si128()));
  const __m128 nan = _mm_cmpunord_ps(x, x), zero = _mm_setzero_ps(), top = _mm_set1_ps(__builtin_inff()), sign = _mm_set1_ps(-0.0f), two = _mm_set1_ps(2);
  __m128 est = _mm_or_ps(_mm_castsi128_ps(r), _mm_and_ps(x, sign));
  const auto odd = [&](__m128 a, __m128 b) { a = _mm_andnot_ps(sign, a), b = _mm_andnot_ps(sign, b);
    return _mm_or_ps(_mm_and_ps(_mm_cmpeq_ps(a, zero), _mm_cmpeq_ps(b, top)), _mm_and_ps(_mm_cmpeq_ps(b, zero), _mm_cmpeq_ps(a, top))); };
  for (int i = 0; i < 2; ++i) {
    const __m128 s = _mm_blendv_ps(_mm_fnmadd_ps(x, est, two), two, odd(x, est));
    est = _mm_blendv_ps(_mm_mul_ps(est, s), _mm_or_ps(two, _mm_and_ps(_mm_xor_ps(est, s), sign)), odd(est, s));
  }
  return _mm_blendv_ps(est, _mm_add_ps(x, x), nan);
}
#undef REX_VREFP
#define REX_VREFP(x) SwitchVrefp(x)
// The rounds that tools/newton_once.py leaves out there: done here, and each must have changed nothing.
static uint64_t g_rounds, g_rounds_bad;
static __m128 NewtonLast(__m128 r, __m128 e) {
  const __m128 n = REX_VMADDFP(r, e, r);
  const __m128i same = _mm_or_si128(_mm_cmpeq_epi32(_mm_castps_si128(n), _mm_castps_si128(r)), _mm_castps_si128(_mm_and_ps(_mm_cmpunord_ps(n, n), _mm_cmpunord_ps(r, r))));
  ++g_rounds; g_rounds_bad += _mm_movemask_epi8(same) != 0xFFFF;
  return r;
}
static struct SayRounds { ~SayRounds() { std::printf("last rounds of 1 / x: %llu left out, %llu would have changed something\n", (unsigned long long)g_rounds, (unsigned long long)g_rounds_bad); } } g_say_rounds;
#undef REX_NEWTON_LAST
#define REX_NEWTON_LAST(r, e) NewtonLast(r, e)
#endif
#include "cpu/hot/banjo_hand_natives.h"
namespace banjo::hand { uint8_t g_state[kNatives]; uint8_t Init(uint32_t which) { return g_state[which] = 2; } }
namespace wc14::match { uint8_t g_on[kCount] = {2, 2, 2, 2, 2, 2}; bool Read(uint32_t) { return true; } TallyOf g_tally[kCount][kSlots]; void ReportTally(uint32_t, uint32_t) {} }
namespace rex::syscount { void CensusSite(unsigned) {} void Census(unsigned, unsigned long long) {} }
extern "C" { volatile unsigned long long g_rex_flush_flow_checked, g_rex_ro_checked; }
#undef REX_INL
#define REX_INL(name) __imp__##name
static uint64_t g_flow_wrong, g_cut;
extern "C" void RexFlushFlowMismatch(int) noexcept { ++g_flow_wrong; }
extern "C" void RexRoMismatch(unsigned) noexcept {}
extern "C" unsigned long long Wc14RepeatCall(unsigned, const PPCContext&, const unsigned char*) noexcept { return 0; }
template <class... A> static void wc14_before_gpu_read(A...) {}
extern "C" { unsigned char g_rex_indirect_census; void RexIndirectCensus(unsigned, unsigned, unsigned) noexcept {} }
namespace rex::runtime { void (*ResolveIndirectFunction(unsigned int to))(PPCContext&, unsigned char*) { std::printf("an indirect call to %08X\n", to); std::exit(5); } }
namespace rex { spdlog::logger* GetLoggerRaw(LogCategoryId) { return nullptr; } LogCategoryId RegisterLogCategory(const char*) { return LogCategoryId(0); } }
@DECLS@
@LOST@
@FUNCS@
static uint8_t* g_base;
static std::mt19937_64 rng(@SEED@);
static uint32_t R(uint32_t n) { return uint32_t(rng() % n); }
static float Un() { return float(double(rng() >> 11) * 0x1p-53); }
static uint8_t* M(uint32_t a) { return g_base + a; }
static void W(uint32_t a, uint32_t v) { v = __builtin_bswap32(v); std::memcpy(M(a), &v, 4); }
static void F(uint32_t a, float f) { uint32_t u; std::memcpy(&u, &f, 4); W(a, u); }
static uint32_t L(uint32_t a) { uint32_t u; std::memcpy(&u, M(a), 4); return __builtin_bswap32(u); }
static float G(uint32_t a) { const uint32_t u = L(a); float f; std::memcpy(&f, &u, 4); return f; }
static uint32_t BE(const uint8_t* p) { uint32_t u; std::memcpy(&u, p, 4); return __builtin_bswap32(u); }
static const char* g_who = "";
static LONG WINAPI Fault(EXCEPTION_POINTERS* e) {
  if (e->ExceptionRecord->ExceptionCode != EXCEPTION_ACCESS_VIOLATION) return EXCEPTION_CONTINUE_SEARCH;
  std::printf("%s: bad access at guest %llX\n", g_who, (unsigned long long)(e->ExceptionRecord->ExceptionInformation[1] - (uint64_t)g_base));
  std::fflush(stdout); std::_Exit(4);
}
constexpr uint32_t kImage = 0x82000000u, kImageSize = 0x4000000u;
static bool Memory(uint32_t at, uint32_t size) {
  AddVectoredExceptionHandler(1, Fault);
  g_base = (uint8_t*)VirtualAlloc(nullptr, 1ull << 32, MEM_RESERVE, PAGE_READWRITE);
  if (!g_base || !VirtualAlloc(g_base, 0x100000, MEM_COMMIT, PAGE_READWRITE) || !VirtualAlloc(g_base + at, size, MEM_COMMIT, PAGE_READWRITE) ||
      !VirtualAlloc(g_base + kImage, kImageSize, MEM_COMMIT, PAGE_READWRITE)) { std::printf("no memory\n"); return false; }
  FILE* f = std::fopen("@ROOT@/out/tu1_analysis/tu1_image.bin", "rb");
  if (!f) { std::printf("no image: @ROOT@/out/tu1_analysis/tu1_image.bin\n"); return false; }
  std::fread(g_base + kImage, 1, kImageSize, f); std::fclose(f);
  for (auto& b : ::banjo::hand::g_state) b = 2;
  return true;
}
static std::vector<uint8_t> File(const char* path) {
  std::vector<uint8_t> v; FILE* f = std::fopen(path, "rb"); if (!f) return v;
  std::fseek(f, 0, SEEK_END); v.resize(std::ftell(f)); std::fseek(f, 0, SEEK_SET); std::fread(v.data(), 1, v.size(), f); std::fclose(f); return v;
}
'''
INCLUDES = ['app', 'app/src', 'app/generated', 'sdk/include', 'app/out/pc/rexglue-sdk/include', 'sdk/thirdparty/simde', 'sdk/thirdparty/simde/simde',
            'sdk/thirdparty/fmt/include', 'sdk/thirdparty/spdlog/include', 'sdk/thirdparty/tomlplusplus/include']


LOST_DOES = 'std::printf("called NAME\\n"); std::exit(3);'  # what a function without a definition does


def run(main, have, lost, seed, extra, files=None, timeout=300):
    """Builds PRELUDE + main and runs it with the files (name -> bytes) as arguments: (exit code, output)."""
    with tempfile.TemporaryDirectory() as tmp:
        text = PRELUDE + main
        ours = ''.join('#define %s guest_%s\n' % (n, n) for n in lost if not n.startswith(('sub_', '__')))  # Windows has some of the names
        text = text.replace('@DECLS@', ours + ''.join('REX_EXTERN(__imp__%s);\nREX_EXTERN(%s);\n' % (n, n) for n in [*have, *lost]))
        text = text.replace('@LOST@', ''.join('extern "C" REX_FUNC(__imp__%s) { %s }\n' % (n, LOST_DOES.replace('NAME', n)) for n in lost))
        text = text.replace('@FUNCS@', '\n'.join(have.values())).replace('@SEED@', str(seed)).replace('@ROOT@', ROOT)
        text = text.replace('@MS@', os.environ.get('TEST_MS', '40000'))
        src, exe = os.path.join(tmp, 't.cpp'), os.path.join(tmp, 't.exe')
        open(src, 'w', encoding='utf-8').write(text)
        r = subprocess.run([CLANG, '-std=c++23', '-O2', '-w', '-march=haswell', '-ffp-contract=off', '-fno-strict-aliasing', '-DREX_GUEST_TU=1',
                            '-DFMT_HEADER_ONLY', '-DNOMINMAX', '-DWIN32_LEAN_AND_MEAN', *extra, *(['-I' + os.environ['TEST_INC']] if 'TEST_INC' in os.environ else []),
                            *['-I' + ROOT + '/' + i for i in INCLUDES], src, '-o', exe],
                           capture_output=True, text=True, errors='replace')
        if r.returncode:
            return 1, r.stderr[:3500] + '\n...\n' + r.stderr[-1500:]
        args = []
        for name, data in (files or {}).items():
            args.append(os.path.join(tmp, name))
            open(args[-1], 'wb').write(data)
        r = subprocess.run([exe, *args], capture_output=True, text=True, errors='replace', timeout=timeout)
        return r.returncode, r.stdout + r.stderr


def both(main, want, seed, files=None, cut=(), extra=()):
    """The test three times, side by side: vmaddfp in two steps (the PC's), fused, and with the Switch's vrefp too (what runs there);
    the process' exit code."""
    have, lost = originals(want, cut)
    print(len(have), 'functions; without a definition:', sorted(lost))
    with cf.ThreadPoolExecutor(3) as ex:
        res = list(ex.map(lambda e: (e, *run(main, have, lost, seed, [*e, *extra], files)), ([], ['-DTEST_FUSED'], ['-DTEST_SWITCH'])))
    for e, rc, t in res:
        print('==', {'': 'unfused', '-DTEST_FUSED': 'fused', '-DTEST_SWITCH': "the Switch's floats"}[''.join(e)], 'exit', rc)
        print(t)
    return int(any(rc for _, rc, _ in res))
