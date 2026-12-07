// wc14-nx (2026-12-06): registers the game's two DLL modules, linked into the NRO (cmake/wc14_switch_modules.cmake),
// under the library names generated/module_registry.cpp gives the runtime. Called from OnPreSetup, before the runtime
// loads modules; KernelState::LoadUserModule then finds them through DynamicLibrary::Load (dynlib_switch.cpp).
#include <rex/platform.h>

#if REX_PLATFORM_SWITCH && WC14_STATIC_MODULES
#include <rex/platform/dynlib.h>

namespace rex {
struct PPCImageInfo;
namespace runtime {
class IModuleRegistrar;
}
}  // namespace rex

extern "C" {
void wc14_module_powdllzf_Register(rex::runtime::IModuleRegistrar* registrar);
const rex::PPCImageInfo* wc14_module_powdllzf_GetImageInfo();
void wc14_module_FootballCompEngzf_Register(rex::runtime::IModuleRegistrar* registrar);
const rex::PPCImageInfo* wc14_module_FootballCompEngzf_GetImageInfo();
}

void Wc14RegisterStaticModules() {
  RexSwitchRegisterStaticModule("renut_powdllzf_xex", reinterpret_cast<void*>(&wc14_module_powdllzf_Register),
                                reinterpret_cast<void*>(&wc14_module_powdllzf_GetImageInfo));
  RexSwitchRegisterStaticModule("renut_FootballCompEngzf_xex",
                                reinterpret_cast<void*>(&wc14_module_FootballCompEngzf_Register),
                                reinterpret_cast<void*>(&wc14_module_FootballCompEngzf_GetImageInfo));
}
#else
void Wc14RegisterStaticModules() {}
#endif
