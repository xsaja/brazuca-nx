// wc14-nx (2026-12-06): the cache: drive (wc14_cache_drive.cpp).
#pragma once

namespace rex {
class Runtime;
}

namespace wc14 {

// Mounts cache: on a writable folder when wc14_cache_drive is on (the default). Before the game starts.
void MountCacheDrive(rex::Runtime* runtime);

}  // namespace wc14
