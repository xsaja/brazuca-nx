// wc14-nx (2026-12-28, brazuca-nx issue #1): writes that do not wait for the SD.
//
// 2014 FIFA World Cup Brazil records every frame of a match for its replays in cache:\replay0.bin, through a ring of 8
// asynchronous writes, made for the console's hard disk. NtWriteFile completes on the calling thread, so an SD card
// that stops answering for some tenths of a second fills the ring and the match waits for the card (2 to 8 s on a
// nearly full U1 card). A file under the root given here is written in memory; a thread of its own takes it to the SD
// in blocks. Reads see what is still in memory, and the last blocks written stay there, so that the replay of what has
// just happened does not read the card.
//
// Only for data that may be lost when the console is switched off (a cache drive): never for saves.
#pragma once

#include <cstdint>
#include <filesystem>
#include <memory>

#include <rex/filesystem.h>

namespace rex::filesystem {

// Every file opened under this folder from now on goes through it (cache_write_behind_mb; 0: none does).
void SetWriteBehindRoot(const std::filesystem::path& root);

// The handle to use for a file just opened: handle itself when the file is not under the root.
std::unique_ptr<FileHandle> WrapWriteBehind(const std::filesystem::path& path, std::unique_ptr<FileHandle> handle);

// The file is about to be emptied: what waits for the SD is dropped.
void DiscardWriteBehind(const std::filesystem::path& path);

// The file is about to be renamed (keep: what waits is written first) or deleted (dropped): its own handle on the file
// is closed, and handles still open on it write straight to the SD from then on.
void RetireWriteBehind(const std::filesystem::path& path, bool keep);

struct WriteBehindStats {
  uint64_t bytes_in = 0;        // written by the game
  uint64_t bytes_out = 0;       // taken to the SD
  uint64_t blocks_out = 0;      // in how many writes
  uint64_t reads_memory = 0;    // reads answered without the SD
  uint64_t reads_disk = 0;      // reads that needed it
  uint64_t waits = 0;           // times the game had to wait: the memory was full of blocks not written yet
  uint64_t worst_block_us = 0;  // the slowest write of a block
  uint64_t errors = 0;
  uint64_t waiting = 0;         // bytes not on the SD now
};
WriteBehindStats ReadWriteBehindStats();

}  // namespace rex::filesystem
