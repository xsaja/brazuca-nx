#pragma once
#include <cstdio>
#define REXFS_WARN(f,...) (++g_warns)
#define REXFS_INFO(f,...) ((void)0)
inline int g_warns=0;
