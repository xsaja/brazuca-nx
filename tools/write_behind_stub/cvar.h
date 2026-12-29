#pragma once
namespace rex::cvar{ enum class Lifecycle{kInitOnly}; struct R{ R range(double,double){return *this;} R lifecycle(Lifecycle){return *this;} }; }
#define REXCVAR_DEFINE_INT32(n,d,c,t) int g_##n=d; static rex::cvar::R r_##n=rex::cvar::R()
#define REXCVAR_GET(n) g_##n
