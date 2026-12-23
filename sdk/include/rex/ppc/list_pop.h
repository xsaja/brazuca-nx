// wc14-nx (2026-12-23): the pop of a guest lock-free list as one reservation (tools/list_pop.py).
//
//     lwarx r8,0,r3 ; beq ; lwzx r6,r4,r8 ; stwcx. r6,0,r3 ; bne-
//
// On the 360 the store fails after ANY write to the head since the lwarx. The generator's form compares the head's value: with
// the node popped, written to and pushed back by other threads in between, the value is the same again and the compare passes,
// with a "next" read while the node was somebody's data. The head is then garbage for good (console run 50: head 0x00740800, the
// game ended at its next pop). Here the next is read again between the exclusive load and the exclusive store: the monitor sees
// every write to the head, so a next that is stored was read while the node was on the list.
//
// The node's address takes the exclusive load's value in (cur ^ expected, 0 when it goes on): the next is read after the head,
// as the PowerPC's address dependency has it. Not found the same, or the store refused: false, and the guest's loop turns.
#pragma once

#include <cstdint>

#if defined(__aarch64__) && !defined(REX_GUEST_CAS_LEGACY) && !defined(REX_NX_CENSUS_ON)
#define REX_LIST_POP_EXCLUSIVE 1

namespace rex::ppc {

// `expected` and *next as they lie in memory (big-endian). *next: the word that was stored; 0 with a head that had changed; not to be used after false (no branch here: the PGO data of the callers stays valid).
[[gnu::always_inline]] inline bool ListPop(uint32_t* head, uint32_t expected, const uint32_t* node, uint32_t* next) {
  uint32_t cur, value, failed;
  __asm__ __volatile__(
      "ldaxr %w0, %3\n\t"
      "eor %w0, %w0, %w4\n\t"
      "mov %w2, #1\n\t"
      "mov %w1, wzr\n\t"
      "cbnz %w0, 1f\n\t"
      "ldr %w1, [%5, %w0, uxtw]\n\t"
      "stxr %w2, %w1, %3\n"
      "1:"
      : "=&r"(cur), "=&r"(value), "=&r"(failed), "+Q"(*head)
      : "r"(expected), "r"(node)
      : "memory");
  *next = value;
  return failed == 0;
}

}  // namespace rex::ppc

// EA: the head; E: the head as it was read (raw); NODE: the address of the node's link; X: the register that gets the next.
#define REX_GUEST_LIST_POP(EA, E, NODE, X)                                                                              \
  (REX_CARD(EA), __extension__({                                                                                        \
     uint32_t rex_lp_next_;                                                                                             \
     const bool rex_lp_ok_ = rex::ppc::ListPop(reinterpret_cast<uint32_t*>(REX_RAW_ADDR(EA)), (uint32_t)(E),            \
                                               reinterpret_cast<const uint32_t*>(REX_RAW_ADDR(NODE)), &rex_lp_next_);   \
     (X).u64 = __builtin_bswap32(rex_lp_next_);                                                                         \
     rex_lp_ok_;                                                                                                        \
   }))
#else  // the PC (no reservation there): the compare, as before
#define REX_GUEST_LIST_POP(EA, E, NODE, X)                                                                              \
  REX_GUEST_CAS_C(EA, reinterpret_cast<uint32_t*>(REX_RAW_ADDR(EA)), (E), __builtin_bswap32((X).s32))
#endif
