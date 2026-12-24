// wc14-nx (2026-12-24): see wc14_shadow_gather.h.
#include "renut_engine/gpu/render/wc14_shadow_gather.h"

#include <bit>
#include <iterator>

#include <rex/cvar.h>

#include "renut_engine/gpu/shaders/shader_cache.h"

REXCVAR_DEFINE_BOOL(wc14_shadow_gather, true, "Renut",
                    "deko3d: the soft shadow's sixteen lookups of the shadow map as four gathers in the 30 pixel shaders "
                    "that have them (players, fans, pitch), where the sampler is a point one: the same texels, so the "
                    "same pixels; 12 fewer texture reads a pixel of 16 to 32. false: the sixteen, as before")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

namespace wc14 {

uint8_t g_point_sampler[4096] = {};

namespace {
struct Listed {
  uint64_t hash;
  uint32_t fetches;  // the shadow maps' fetch constants
};
constexpr Listed kListed[] = {  // sorted (tools/tests/shadow_gather_test.py checks it)
    {0x0A041203B0208129ull, 0x40u}, {0x0FE2408E49F8BDE2ull, 0x1000u}, {0x21B61B227233486Bull, 0x800u},
    {0x228596D85D72B7AEull, 0x40u}, {0x29416F3914858F69ull, 0x40u}, {0x2BAA5C3920E213D7ull, 0x20u},
    {0x303311AFB6E9C600ull, 0x200u}, {0x33FC4BB8150C7890ull, 0x100u}, {0x472E517F1F27AFF0ull, 0x100u},
    {0x4E4072E437C287C4ull, 0x80u}, {0x565F86E127C33DAAull, 0x20u}, {0x5A61F41D144F0948ull, 0x40u},
    {0x617741821D8B9CCAull, 0x10u}, {0x62C26990C8D09C0Eull, 0x40u}, {0x67F562204169D748ull, 0x40u},
    {0x74ACADAFF43139C6ull, 0x80u}, {0x831285E347902D52ull, 0x1u}, {0x90A5B7913037E7F2ull, 0x100u},
    {0x93BEE1F0CFFEDA5Dull, 0x200u}, {0xA33B66A5246EFB63ull, 0x40u}, {0xA940A3490B3C9F35ull, 0x20u},
    {0xB2F6225AE17BF6D4ull, 0x800u}, {0xBD85870616C44F4Aull, 0x1000u}, {0xC1F3981474E82744ull, 0x40u},
    {0xCB32672DF7546BA9ull, 0x100u}, {0xD0FAFF863DD4CDBFull, 0x40u}, {0xD4782035EC545786ull, 0x100u},
    {0xD67A5BFD4444E619ull, 0x10u}, {0xE5D57F3057A64116ull, 0x1u}, {0xF7EB74889427E5D1ull, 0x100u},
};
}  // namespace

uint32_t ShadowGatherBit(const void* pixel_shader_entry, const uint32_t* textures_2d, const uint32_t* samplers) noexcept {
#if defined(PLUME_DEKO3D)
  if (!pixel_shader_entry)
    return 0;
  static const bool on = REXCVAR_GET(wc14_shadow_gather);
  const uint64_t hash = static_cast<const ShaderCacheEntry*>(pixel_shader_entry)->hash;
  const Listed* p = kListed;
  for (uint32_t n = uint32_t(std::size(kListed)); n > 1;) {  // the last entry not above the hash
    const uint32_t half = n / 2;
    p += p[half].hash <= hash ? half : 0;
    n -= half;
  }
  if (p->hash != hash || !on)
    return 0;
  uint32_t good = 1;
  for (uint32_t bits = p->fetches; bits; bits &= bits - 1) {
    const uint32_t r = uint32_t(std::countr_zero(bits));
    good &= samplers[r] & uint32_t((textures_2d[r] & 0x1C000000u) == 0);
  }
  return good << 3;
#else
  (void)pixel_shader_entry, (void)textures_2d, (void)samplers;
  return 0;
#endif
}

}  // namespace wc14
