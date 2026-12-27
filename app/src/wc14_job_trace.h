// wc14-nx (2026-12-27): wc14_job_trace.cpp's word, nothing on the Switch. Kinds: 1 a job starts (its code), 2 it ends, 3 a wait for a job
// starts (where from), 4 it ends, 5 a step of the match starts, 6 it ends.
#pragma once
#include <cstdint>
#if defined(__SWITCH__)
inline void Wc14JobTrace(uint32_t, uint32_t) {}
#else
extern "C" void Wc14JobTrace(uint32_t kind, uint32_t what);
#endif
