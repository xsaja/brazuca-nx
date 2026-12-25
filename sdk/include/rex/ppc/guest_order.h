// wc14-nx (2026-12-24, console runs 50 and 58): the guest's compare-and-swaps and exchanges with the order the 360's own cores gave them
// (tools/guest_order.py includes this at the end of the generated pch, and marks what the macros here cannot reach by themselves).
//
// The generated lwarx / stwcx. loops are ldxr / stxr: by PowerPC's rules they order nothing else, and a game says lwsync where it
// matters. This game often does not. Its job library (0x823F9000 - 0x823FEFFF) and a few locks live on what the 360 does beyond the
// rules: its cores run in order, so nothing behind such a loop starts before the stwcx. has its answer, and what was written before is
// on its way out first. On the Switch a later access may be done before the store is seen by the other cores, and an earlier one after:
//   - sub_823FA580 puts a job on a list: the node's link to the rest, then the node as the new head. A core that takes the node in
//     between sees the new head and the old link (0: the taker before left it so), and makes that the head: every job behind the node is
//     on no list any more, nobody runs it, and who waits for it waits for good. Run 58 stopped with three workers waiting for jobs that
//     no list held. (Not proved: that run had no watchdog. Run 50's crash was the same list with garbage at its head, rex/ppc/list_pop.h.)
//   - sub_823FD9B0 says that a job is done (sub_823FC110) right after the job's own last stores: a waiter may see it done and read
//     results that are not there yet.
//   - sub_823FD340 queues a job, then looks for sleeping workers; sub_823FC5F8 / sub_823FC578 note a worker as sleeping, then look at the
//     queue once more. Both looks done early, both find nothing: the job lies there until the worker's sleep ends by itself (1 second).
//   - the animation's ring of asset numbers (sub_837B59A0 / sub_837B5A78): the number, then its slot's state.
//   - the motion cache's lock (sub_836CD560): taken by a compare-and-swap, given back by an exchange with 0, and no lwsync at either end.
//
// So here, for the whole game: a compare-and-swap (REX_GUEST_CAS and the forms made of it) and an exchange (REX_INTERLOCKED_SET) are a
// store-release with a dmb ish behind it, swapped or not. Everything before it is seen before it, and nothing after it starts sooner.
// The sums (REX_INTERLOCKED_ADD: reference counts, for the most part) stay as they are, but for the job library's and the ring's, which
// the tool turns into REX_INTERLOCKED_ADD_ORDERED. REX_GUEST_SEEN() goes behind a load that tells a waiter that its job is done.
//
// What it costs: 17,000 compare-and-swaps, at most 18,000 exchanges and 47,000 such sums a second in the PGO session (41 minutes): two
// or three thousandths of one core. No branch, call or line is added: the profile's paths stay. (GCC gives every volatile asm and every
// call an arc of its own in the profile, but none to its own atomic builtins: so the fences here are builtins, and the pairs, which
// were one asm before, are one asm still.) On the PC the instructions are like this already: nothing changes there.
// REX_GUEST_ORDER_OFF, for a measurement: the forms as they were.
#pragma once

#if defined(__aarch64__) && !defined(REX_GUEST_CAS_LEGACY) && !defined(REX_GUEST_CAS_SEQ_CST) && !defined(REX_GUEST_ORDER_OFF)

// The order GCC's old __sync builtins have, here through the builtin the generated code always used: ldxr / stlxr, then dmb ish.
// Its own constant for it (gcc/memmodel.h, MEMMODEL_SYNC_SEQ_CST) is in no manual: tools/tests/guest_order_test.py looks at the
// instructions. A fence of its own behind the builtin would be one statement more, and GCC then unrolls some of these loops another
// way than the profile was recorded with (sub_823FA620 inside nine of the hottest functions).
#define REX_GUEST_ORDER_FULL (__ATOMIC_SEQ_CST | 1 << 15)
template <typename T, typename E, typename D>
[[gnu::always_inline]] static inline bool RexGuestCasOrdered(T* p, E e, D d) noexcept {
  T expected = static_cast<T>(e);
  return __atomic_compare_exchange_n(p, &expected, static_cast<T>(d), false, REX_GUEST_ORDER_FULL, __ATOMIC_RELAXED);
}
#undef REX_GUEST_CAS
#define REX_GUEST_CAS(p, e, d) RexGuestCasOrdered((p), (e), (d))
#define REX_GUEST_SEEN() __atomic_thread_fence(__ATOMIC_ACQUIRE)  // dmb ishld

#if defined(REX_INTERLOCKED)  // rex/ppc/interlocked.h: the same results as its own forms
namespace rex::ppc {

template <bool kSub>
[[gnu::always_inline]] inline InterlockedPair InterlockedAddOrdered(uint32_t* p, uint64_t k) {
  InterlockedPair out;
  uint32_t stored, failed;
#define REX_IL_ASM_(OP)                                                                                                             \
  __asm__ __volatile__("prfm pstl1keep, %4\n1:\tldxr %w0, %4\n\trev %w0, %w0\n\t" OP " %x1, %x0, %x5\n\trev %w2, %w1\n\t"               \
                       "stlxr %w3, %w2, %4\n\tcbnz %w3, 1b\n\tdmb ish"                                                              \
                       : "=&r"(out.before), "=&r"(out.sum), "=&r"(stored), "=&r"(failed), "+Q"(*p)                                  \
                       : "rI"(k)                                                                                                    \
                       : "memory")
  if constexpr (kSub) REX_IL_ASM_("sub");
  else REX_IL_ASM_("add");
#undef REX_IL_ASM_
  return out;
}

[[gnu::always_inline]] inline uint32_t InterlockedSetOrdered(uint32_t* p, uint32_t to) {
  uint32_t old, failed;
  __asm__ __volatile__("prfm pstl1keep, %2\n1:\tldxr %w0, %2\n\tstlxr %w1, %w3, %2\n\tcbnz %w1, 1b\n\tdmb ish"
                       : "=&r"(old), "=&r"(failed), "+Q"(*p)
                       : "r"(to)
                       : "memory");
  return old;
}

}  // namespace rex::ppc

#define REX_INTERLOCKED_ADD_ORDERED(T, S, RES, EA, K, CARD)                                                             \
  do {                                                                                                                  \
    const uint32_t rex_il_ea_ = (EA);                                                                                   \
    const int64_t rex_il_k_ = (int64_t)(K);                                                                             \
    uint32_t* const rex_il_p_ = reinterpret_cast<uint32_t*>(REX_RAW_ADDR(rex_il_ea_));                                  \
    CARD(rex_il_ea_);                                                                                                   \
    const rex::ppc::InterlockedPair rex_il_o_ =                                                                         \
        __builtin_constant_p(rex_il_k_) && rex_il_k_ < 0                                                                \
            ? rex::ppc::InterlockedAddOrdered<true>(rex_il_p_, (uint64_t)-rex_il_k_)                                    \
            : rex::ppc::InterlockedAddOrdered<false>(rex_il_p_, (uint64_t)rex_il_k_);                                   \
    (RES).u32 = __builtin_bswap32((uint32_t)rex_il_o_.before);                                                          \
    (T).u64 = rex_il_o_.before;                                                                                         \
    (S).u64 = rex_il_o_.sum;                                                                                            \
    (void)(RES);                                                                                                        \
  } while (0)
#undef REX_INTERLOCKED_SET
#define REX_INTERLOCKED_SET(T, RES, EA, V, CARD)                                                                        \
  do {                                                                                                                  \
    const uint32_t rex_il_ea_ = (EA);                                                                                   \
    uint32_t* const rex_il_p_ = reinterpret_cast<uint32_t*>(REX_RAW_ADDR(rex_il_ea_));                                  \
    CARD(rex_il_ea_);                                                                                                   \
    (RES).u32 = rex::ppc::InterlockedSetOrdered(rex_il_p_, __builtin_bswap32((uint32_t)(V)));                           \
    (T).u64 = __builtin_bswap32((RES).u32);                                                                             \
  } while (0)
#endif

#else

#define REX_GUEST_SEEN() ((void)0)
#if defined(REX_INTERLOCKED)
#define REX_INTERLOCKED_ADD_ORDERED REX_INTERLOCKED_ADD
#endif

#endif
