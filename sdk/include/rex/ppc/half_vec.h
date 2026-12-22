// wc14-nx (2026-12-22): vupkd3d128 / vpkd3d128 of four 16-bit floats (FLOAT16_4) in the vector unit, all four lanes at once.
// The generator writes them lane by lane, with a test and a branch per lane (umov, ands, b.ne ... on the Switch); the game's
// animation code (sub_825A5040, 2.4 % of the match's busy samples on the console, and its siblings) unpacks a quaternion and a
// position per bone with them. tools/half4_neon.py puts the calls in. The same bits for every input
// (tools/tests/half4_neon_test.py: every half, every float): the 360's halves have no infinity or NaN (exponent 31 is a
// number), denormal halves unpack to a signed zero, the pack truncates, makes denormals, and gives 7FFF from a NaN or
// anything over 65504.
#pragma once

#include <cstdint>

#if defined(__aarch64__) || defined(REX_HALF4_NEON_TEST)
#if defined(__aarch64__)
#include <arm_neon.h>
#endif

namespace rex::ppc {

// dst[i] = the float of the half src[i], i = 0..3.
[[gnu::always_inline]] inline uint32x4_t UnpackHalf4Neon(uint16x4_t h) {
  const uint32x4_t mag = vshll_n_u16(vand_u16(h, vdup_n_u16(0x7FFF)), 13);
  const uint32x4_t sign = vandq_u32(vshll_n_u16(h, 16), vdupq_n_u32(0x80000000u));
  const uint32x4_t normal = vcgeq_u32(mag, vdupq_n_u32(0x00800000u));
  return vorrq_u32(vandq_u32(vaddq_u32(mag, vdupq_n_u32(0x38000000u)), normal), sign);
}
[[gnu::always_inline]] inline uint16x4_t PackHalf4Neon(uint32x4_t a) {
  const uint32x4_t mag = vandq_u32(a, vdupq_n_u32(0x7FFFFFFFu));
  const uint32x4_t exponent = vshrq_n_u32(mag, 23);
  const uint32x4_t normal = vshrq_n_u32(vsubq_u32(mag, vdupq_n_u32(0x38000000u)), 13);
  const uint32x4_t mantissa = vorrq_u32(vandq_u32(vshrq_n_u32(mag, 13), vdupq_n_u32(0x3FFu)), vdupq_n_u32(0x400u));
  // A shift to the right by 0x71 - exponent (over 31: 0).
  const uint32x4_t denormal =
      vshlq_u32(mantissa, vsubq_s32(vreinterpretq_s32_u32(exponent), vdupq_n_s32(0x71)));
  uint32x4_t r = vbslq_u32(vcgtq_u32(exponent, vdupq_n_u32(0x70u)), normal, denormal);
  r = vbslq_u32(vcgtq_u32(mag, vdupq_n_u32(0x477FE000u)), vdupq_n_u32(0x7FFFu), r);
  return vorr_u16(vmovn_u32(r), vand_u16(vshrn_n_u32(a, 16), vdup_n_u16(0x8000)));
}

}  // namespace rex::ppc

// The generated code's registers (PPCVRegister): dst.u32[0..3] from src.u16[0..3]; dst.u16[4..7] from src.u32[0..3], the
// rest of dst as it was.
#define REX_UNPACK_HALF4(dst, src) vst1q_u32((dst).u32, ::rex::ppc::UnpackHalf4Neon(vld1_u16((src).u16)))
#define REX_PACK_HALF4_HIGH(dst, src) vst1_u16((dst).u16 + 4, ::rex::ppc::PackHalf4Neon(vld1q_u32((src).u32)))
#endif
