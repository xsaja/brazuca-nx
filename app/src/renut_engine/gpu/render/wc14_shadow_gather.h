#pragma once
// wc14-nx (2026-12-24, for run 58): the soft shadow's sixteen lookups as four gathers (tools/deko3d_glsl_opt.py, pass
// pcfgather; constant 1411), in the draws where they are the same texels: the shadow map's sampler is a point one and its
// texture is not scaled. render/textures.cpp notes each sampler as it is made; the sampler word carries it in bit 0, which
// no shader reads (a handle takes bits 20-31, the signs and gamma are 13-19, the fetch's exponents 5-12), and render/draw.cpp
// keeps a draw's answers by it (kSpecSamplerBits), so a sampler that changes asks again.
//
// Lines: draw.cpp, textures.cpp and pipeline.cpp are changed in place. Their functions' profiles go by line.
#include <cstdint>

namespace wc14 {

extern uint8_t g_point_sampler[4096];  // by slot: 1 for a point sampler without anisotropy

// 8 (PipelineKey::sasrt_words[34] bit 3: constant 1411) when the draw's pixel shader is one with the lookups and every
// shadow map it reads is read by a point sampler at scale code 0; else 0. The draw's words, by fetch constant.
// Pure (it only reads): else the call counts as a way out of the two draw functions it lands in, and GCC drops their profile.
[[gnu::noinline, gnu::pure]] uint32_t ShadowGatherBit(const void* pixel_shader_entry, const uint32_t* textures_2d,
                                           const uint32_t* samplers) noexcept;

}  // namespace wc14
