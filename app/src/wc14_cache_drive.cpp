// wc14-nx (2026-12-06): the cache: drive. On the console the game's XAPI mounts the hard disk's utility partition as
// cache: (XMountUtilityDrive); the SDK leaves cache: without a device on purpose (runtime.cpp: games handle "not
// found", not other device errors). 2014 FIFA World Cup Brazil opens cache:\replay0.bin (read/write, overwrite-if)
// and, on the emulated GPU, faults soon after it fails (docs/wc14-notes.md, run vk3emu). wc14_cache_drive (on): cache:
// is a writable folder, <user_data_root>/cache_drive, at a device path of its own (\Device\Harddisk0's Cache0 and
// Cache1 stay the SDK's NullDevice). Done in the app (renut_app.h OnPostSetup, before the game starts) rather than in
// the SDK's runtime.cpp, whose change would relink the code generator and so re-run codegen and post_codegen.
#include "wc14_cache_drive.h"

#include <filesystem>
#include <memory>
#include <system_error>

#include <rex/cvar.h>
#include <rex/filesystem/devices/host_path_device.h>
#include <rex/filesystem/vfs.h>
#include <rex/filesystem/write_behind.h>
#include <rex/logging.h>
#include <rex/runtime.h>

REXCVAR_DEFINE_BOOL(wc14_cache_drive, true, "WC14",
                    "cache: as a writable folder (<user_data_root>/cache_drive), as the console's utility drive. "
                    "Off: cache: does not resolve (the SDK's default)")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

namespace wc14 {

void MountCacheDrive(rex::Runtime* runtime) {
  if (!REXCVAR_GET(wc14_cache_drive) || !runtime || !runtime->file_system()) return;
  const auto host = std::filesystem::absolute(runtime->user_data_root()) / "cache_drive";
  std::error_code ec;
  std::filesystem::create_directories(host, ec);
  if (ec) {
    REXLOG_WARN("wc14_cache_drive: cannot create {} ({}); cache: stays without a device", host.string(),
                ec.message());
    return;
  }
  constexpr const char* kMount = "\\Device\\Wc14CacheDrive";
  auto device = std::make_unique<rex::filesystem::HostPathDevice>(kMount, host, /*read_only=*/false);
  if (!device->Initialize() || !runtime->file_system()->RegisterDevice(std::move(device))) {
    REXLOG_WARN("wc14_cache_drive: cannot mount {}; cache: stays without a device", host.string());
    return;
  }
  // wc14-nx (2026-12-28, issue #1): the replay recording must not wait for the SD (cache_write_behind_mb).
  rex::filesystem::SetWriteBehindRoot(host);
  runtime->file_system()->RegisterSymbolicLink("cache:", kMount);
  REXLOG_INFO("wc14_cache_drive: cache: is {}", host.string());
}

}  // namespace wc14
