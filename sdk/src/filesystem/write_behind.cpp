// wc14-nx (2026-12-28): see write_behind.h.
#include <rex/filesystem/write_behind.h>

#include <algorithm>
#include <chrono>
#include <condition_variable>
#include <cstring>
#include <deque>
#include <map>
#include <mutex>
#include <new>
#include <string>
#include <thread>
#include <vector>

#include <rex/cvar.h>
#include <rex/logging.h>
#include <rex/string.h>
#include <rex/thread.h>

#if REX_PLATFORM_SWITCH
#include "../core/threading_switch.h"
#endif

REXCVAR_DEFINE_INT32(cache_write_behind_mb, 32, "Filesystem",
                     "Memory for the files of the cache: drive (the game's replay recording): the game writes there and "
                     "a thread takes it to the SD, so a card that stops answering does not stop the match. 0: the game "
                     "waits for the card, as before. Read at start")
    .range(0, 128)
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_INT32(cache_write_test_stall_ms, 0, "Filesystem",
                     "Test only: every 20 s a write to the cache: drive takes this long, as a slow SD card would. 0: off")
    .range(0, 20000)
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

namespace rex::filesystem {
namespace {

using Clock = std::chrono::steady_clock;

// One write to the SD. Not larger: the card answers nothing else while it takes one.
constexpr size_t kBlock = 256 * 1024;

struct Block {
  uint64_t at = 0;
  size_t size = 0;
  bool sealed = false;   // nothing more is added to it: the thread may write it
  bool on_disk = false;  // kept only to answer reads
  std::unique_ptr<uint8_t[]> data;
};
using BlockRef = std::shared_ptr<Block>;

struct FileState {
  std::filesystem::path path;
  std::unique_ptr<FileHandle> out;  // the thread's own handle
  std::deque<BlockRef> blocks;      // in the order written; the ones on the SD are always the first
  uint32_t handles = 0;
  bool writing = false;  // the thread is in a write of this file, without the lock
  bool direct = false;   // no more memory for it: an error of the SD, or retired
  size_t dirty() const {
    size_t n = 0;
    for (const auto& b : blocks) n += !b->on_disk;
    return n;
  }
};
using StateRef = std::shared_ptr<FileState>;

struct Shared {
  std::mutex mutex;
  std::condition_variable work;  // for the thread
  std::condition_variable done;  // a block was written
  std::map<std::string, StateRef> files;
  std::string root;
  size_t limit = 0;  // blocks in memory at most
  size_t in_use = 0;
  bool started = false;
  WriteBehindStats stats;
  std::mutex card;  // the test's stall: nothing else reaches the "card" meanwhile
  Clock::time_point last_stall = Clock::now();
};
// Never destroyed: the thread may still be waiting on it at exit.
Shared& S() {
  static Shared* s = new Shared();
  return *s;
}

std::string KeyOf(const std::filesystem::path& path) {
  std::string key = rex::path_to_utf8(path.lexically_normal());
  std::replace(key.begin(), key.end(), '\\', '/');
  return key;
}

bool DiskWrite(FileHandle& file, uint64_t at, const uint8_t* data, size_t size) {
  Shared& s = S();
  static const int stall = REXCVAR_GET(cache_write_test_stall_ms);
  std::unique_lock<std::mutex> card(s.card, std::defer_lock);
  if (stall > 0) {
    card.lock();
    if (Clock::now() - s.last_stall >= std::chrono::seconds(20)) {
      REXFS_WARN("[cache] test: the card stops for {} ms", stall);
      std::this_thread::sleep_for(std::chrono::milliseconds(stall));
      s.last_stall = Clock::now();
    }
  }
  size_t put = 0;
  return file.Write(size_t(at), data, size, &put) && put == size;
}

bool DiskRead(FileHandle& file, size_t at, void* to, size_t size, size_t* got) {
  static const int stall = REXCVAR_GET(cache_write_test_stall_ms);
  std::unique_lock<std::mutex> card(S().card, std::defer_lock);
  if (stall > 0) card.lock();
  return file.Read(at, to, size, got);
}

// Lock held. Drops the blocks for which gone is true.
template <typename F>
void EraseBlocks(FileState& f, F gone) {
  Shared& s = S();
  const size_t before = f.blocks.size();
  std::erase_if(f.blocks, gone);
  s.in_use -= before - f.blocks.size();
}

// Lock held. A file nobody has open and with nothing left to write: out of the list, for the caller to destroy after
// the lock is let go (closing it is a request to the SD).
StateRef TakeIfDone(const StateRef& f) {
  Shared& s = S();
  if (f->handles || f->writing || f->dirty()) return nullptr;
  EraseBlocks(*f, [](const BlockRef&) { return true; });
  const auto it = s.files.find(KeyOf(f->path));
  if (it == s.files.end() || it->second != f) return nullptr;
  s.files.erase(it);
  return f;
}

void Writer() {
  rex::thread::set_current_thread_name("Cache writer");
#if REX_PLATFORM_SWITCH
  // As the log's: never above the game's own threads.
  RexSwitchSetCurrentThreadPriority(REX_SWITCH_PRIO_GUEST);
#endif
  Shared& s = S();
  uint32_t warned = 0;
  Clock::time_point last_report{};
  std::unique_lock lock(s.mutex);
  for (;;) {
    StateRef file;
    BlockRef block;
    for (auto& [key, f] : s.files) {
      for (auto& b : f->blocks) {
        if (b->on_disk) continue;
        if (b->sealed) {
          file = f;
          block = b;
        }
        break;  // in order: a block still being filled is the last one
      }
      if (block) break;
    }
    if (!block) {
      s.work.wait(lock);
      continue;
    }
    file->writing = true;
    lock.unlock();
    const auto t0 = Clock::now();
    const bool ok = file->out && DiskWrite(*file->out, block->at, block->data.get(), block->size);
    const uint64_t us =
        uint64_t(std::chrono::duration_cast<std::chrono::microseconds>(Clock::now() - t0).count());
    lock.lock();
    file->writing = false;
    s.stats.worst_block_us = std::max(s.stats.worst_block_us, us);
    if (ok) {
      block->on_disk = true;
      s.stats.bytes_out += block->size;
      ++s.stats.blocks_out;
    } else {
      // The card is full or failed: from here the game's own writes meet the error, as they did before.
      ++s.stats.errors;
      file->direct = true;
      EraseBlocks(*file, [](const BlockRef&) { return true; });
    }
    const uint64_t waits = s.stats.waits;
    const WriteBehindStats now = s.stats;
    const size_t in_use = s.in_use;
    StateRef finished = TakeIfDone(file);
    s.done.notify_all();
    lock.unlock();
    if (!ok)
      REXFS_WARN("[cache] writing '{}' to the SD failed (is the card full?): its writes go straight to the card now",
                 rex::path_to_utf8(file->path));
    else if (us >= 250000 && warned++ < 100)
      REXFS_WARN("[cache] SLOW: the SD took {:.0f} ms to write {} KB of '{}'; the game went on (it has waited {} times)",
                 us / 1000.0, block->size / 1024, rex::path_to_utf8(file->path), waits);
    if (Clock::now() - last_report >= std::chrono::seconds(60)) {
      last_report = Clock::now();
      REXFS_INFO("[cache] {} KB from the game, {} KB to the SD in {} writes (slowest {:.0f} ms), {} KB in memory; reads: {} "
                 "from memory, {} from the SD; the game waited {} times; {} errors",
                 now.bytes_in / 1024, now.bytes_out / 1024, now.blocks_out, now.worst_block_us / 1000.0,
                 in_use * kBlock / 1024, now.reads_memory, now.reads_disk, now.waits, now.errors);
    }
    finished.reset();
    file.reset();
    block.reset();
    lock.lock();
  }
}

class WriteBehindFile : public FileHandle {
 public:
  WriteBehindFile(const std::filesystem::path& path, std::unique_ptr<FileHandle> inner, StateRef state)
      : FileHandle(path), inner_(std::move(inner)), state_(std::move(state)) {}

  ~WriteBehindFile() override {
    Shared& s = S();
    StateRef finished;
    {
      std::lock_guard lock(s.mutex);
      --state_->handles;
      if (!state_->handles) {
        if (!state_->blocks.empty()) state_->blocks.back()->sealed = true;
        finished = TakeIfDone(state_);
        s.work.notify_one();
      }
    }
  }

  bool Read(size_t at, void* buffer, size_t length, size_t* out_read) override {
    Shared& s = S();
    struct Piece {
      BlockRef block;
      size_t size;
    };
    std::vector<Piece> pieces;
    uint64_t covered = at;  // the end of what memory holds from 'at' on without a hole
    const uint64_t end = uint64_t(at) + length;
    uint64_t known_end = 0;  // the file is at least this long, whatever the SD says yet
    {
      std::lock_guard lock(s.mutex);
      for (const auto& b : state_->blocks) known_end = std::max(known_end, b->at + b->size);
      for (const auto& b : state_->blocks)
        if (b->at < end && b->at + b->size > at) pieces.push_back({b, b->size});
      for (bool grew = true; grew && covered < end;) {
        grew = false;
        for (const auto& p : pieces)
          if (p.block->at <= covered && p.block->at + p.size > covered) {
            covered = p.block->at + p.size;
            grew = true;
          }
      }
      ++(covered >= end ? s.stats.reads_memory : s.stats.reads_disk);
    }
    size_t got = length;
    if (covered < end) {
      got = 0;
      if (!DiskRead(*inner_, at, buffer, length, &got)) {
        *out_read = 0;
        return false;
      }
      // Past the end of the file on the SD, memory may hold more: what lies between reads as zeros.
      const uint64_t last = std::min(end, known_end);
      if (last > at + got) {
        std::memset(static_cast<uint8_t*>(buffer) + got, 0, size_t(last - at - got));
        got = size_t(last - at);
      }
    }
    // In the order written: a later write covers an earlier one. The bytes below 'size' never change.
    for (const auto& p : pieces) {
      const uint64_t from = std::max<uint64_t>(at, p.block->at);
      const uint64_t to = std::min<uint64_t>(end, p.block->at + p.size);
      std::memcpy(static_cast<uint8_t*>(buffer) + (from - at), p.block->data.get() + (from - p.block->at),
                  size_t(to - from));
    }
    *out_read = got;
    return true;
  }

  bool Write(size_t at, const void* buffer, size_t length, size_t* out_written) override {
    Shared& s = S();
    *out_written = 0;
    std::unique_lock lock(s.mutex);
    if (!state_->direct && !state_->out) {
      state_->out = FileHandle::OpenExisting(path_, FileAccess::kGenericRead | FileAccess::kGenericWrite);
      if (!state_->out) state_->direct = true;
    }
    const auto* from = static_cast<const uint8_t*>(buffer);
    size_t left = length;
    uint64_t to = at;
    while (left && !state_->direct) {
      BlockRef b = state_->blocks.empty() ? nullptr : state_->blocks.back();
      if (!b || b->sealed || b->at + b->size != to) {
        if (b) b->sealed = true;
        b = NewBlock(lock);
        if (!b) break;  // no memory, or no longer allowed
        b->at = to;
        state_->blocks.push_back(b);
      }
      const size_t n = std::min(left, kBlock - b->size);
      std::memcpy(b->data.get() + b->size, from, n);
      b->size += n;
      if (b->size == kBlock) b->sealed = true;
      from += n;
      to += n;
      left -= n;
    }
    s.stats.bytes_in += length - left;
    if (!state_->blocks.empty()) s.work.notify_one();
    if (left) {
      // Straight to the SD, after everything that came before it.
      if (!state_->blocks.empty()) state_->blocks.back()->sealed = true;
      s.work.notify_one();
      s.done.wait(lock, [&] { return !state_->writing && !state_->dirty(); });
      EraseBlocks(*state_, [](const BlockRef&) { return true; });
      lock.unlock();
      if (!DiskWrite(*inner_, to, from, left)) return false;
    }
    *out_written = length;
    return true;
  }

  bool SetLength(size_t length) override {
    Shared& s = S();
    {
      std::unique_lock lock(s.mutex);
      s.done.wait(lock, [&] { return !state_->writing; });
      EraseBlocks(*state_, [&](const BlockRef& b) { return b->at >= length; });
      for (auto& b : state_->blocks)
        if (b->at + b->size > length) {
          b->size = size_t(length - b->at);
          b->sealed = true;
        }
      s.done.notify_all();
      s.work.notify_one();
    }
    return inner_->SetLength(length);
  }

  // A cache drive's file may be lost at power off: nothing waits for the SD.
  void Flush() override {}

  bool deferred() const override { return true; }

 private:
  // Lock held (let go while it waits). Null: there is no memory, or the file went direct meanwhile.
  BlockRef NewBlock(std::unique_lock<std::mutex>& lock) {
    Shared& s = S();
    BlockRef spare;
    bool counted = false;
    while (s.in_use >= s.limit) {
      // The oldest one on the SD gives its place.
      if (!state_->blocks.empty() && state_->blocks.front()->on_disk) {
        spare = std::move(state_->blocks.front());
        state_->blocks.pop_front();
        --s.in_use;
        break;
      }
      if (state_->direct || !(state_->writing || state_->dirty())) return nullptr;
      if (!counted) {
        counted = true;
        ++s.stats.waits;
      }
      s.work.notify_one();
      s.done.wait(lock);
    }
    if (state_->direct) return nullptr;
    if (!spare || spare.use_count() != 1) {  // a read may still be copying from it
      spare = std::make_shared<Block>();
      spare->data.reset(new (std::nothrow) uint8_t[kBlock]);
      if (!spare->data) return nullptr;
    }
    spare->size = 0;
    spare->sealed = spare->on_disk = false;
    ++s.in_use;
    return spare;
  }

  std::unique_ptr<FileHandle> inner_;
  StateRef state_;
};

StateRef Find(const std::filesystem::path& path) {
  Shared& s = S();
  if (s.root.empty()) return nullptr;
  const auto it = s.files.find(KeyOf(path));
  return it == s.files.end() ? nullptr : it->second;
}

}  // namespace

void SetWriteBehindRoot(const std::filesystem::path& root) {
  Shared& s = S();
  const int mb = REXCVAR_GET(cache_write_behind_mb);
  std::lock_guard lock(s.mutex);
  // The test's stall without the memory: every file direct (limit 0).
  if (mb <= 0 && REXCVAR_GET(cache_write_test_stall_ms) <= 0) return;
  s.limit = mb > 0 ? size_t(mb) * 1024 * 1024 / kBlock : 0;
  s.root = KeyOf(root);
  if (!s.root.empty() && s.root.back() != '/') s.root += '/';
  REXFS_INFO("[cache] files under {} are written from memory ({} MB)", s.root, std::max(mb, 0));
}

std::unique_ptr<FileHandle> WrapWriteBehind(const std::filesystem::path& path, std::unique_ptr<FileHandle> handle) {
  Shared& s = S();
  if (!handle || s.root.empty()) return handle;
  const std::string key = KeyOf(path);
  if (!key.starts_with(s.root)) return handle;
  std::lock_guard lock(s.mutex);
  StateRef& f = s.files[key];
  if (!f) {
    f = std::make_shared<FileState>();
    f->path = path;
    f->direct = s.limit == 0;
  }
  ++f->handles;
  if (!s.started && s.limit) {
    s.started = true;
    new std::thread(Writer);  // never joined or destroyed (a joinable std::thread destroyed at exit would terminate)
  }
  return std::make_unique<WriteBehindFile>(path, std::move(handle), f);
}

void DiscardWriteBehind(const std::filesystem::path& path) {
  Shared& s = S();
  std::unique_lock lock(s.mutex);
  const StateRef f = Find(path);
  if (!f) return;
  EraseBlocks(*f, [](const BlockRef&) { return true; });
  s.done.notify_all();
  // The one the thread is writing, if any, must be on the SD before the file is emptied.
  s.done.wait(lock, [&] { return !f->writing; });
}

void RetireWriteBehind(const std::filesystem::path& path, bool keep) {
  Shared& s = S();
  if (!keep) DiscardWriteBehind(path);
  StateRef f;
  std::unique_ptr<FileHandle> out;  // closed after the lock is let go
  std::unique_lock lock(s.mutex);
  f = Find(path);
  if (!f) return;
  if (!f->blocks.empty()) f->blocks.back()->sealed = true;
  s.work.notify_one();
  s.done.wait(lock, [&] { return !f->writing && !f->dirty(); });
  f->direct = true;
  EraseBlocks(*f, [](const BlockRef&) { return true; });
  out = std::move(f->out);
  s.files.erase(KeyOf(path));  // a later open starts afresh; open handles keep this state, direct
  lock.unlock();
}

WriteBehindStats ReadWriteBehindStats() {
  Shared& s = S();
  std::lock_guard lock(s.mutex);
  WriteBehindStats stats = s.stats;
  for (const auto& [key, f] : s.files)
    for (const auto& b : f->blocks)
      if (!b->on_disk) stats.waiting += b->size;
  return stats;
}

}  // namespace rex::filesystem
