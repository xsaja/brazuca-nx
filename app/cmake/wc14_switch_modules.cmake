# wc14-nx (2026-12-06): the game's two DLL modules (powdllzf.xex.dll, FootballCompEngzf.xex.dll) inside the NRO.
#
# On the PC each is a shared library next to renut.exe (generated/dll_targets.cmake). The Switch has no dynamic
# loading: devkitPro's platform builds those SHARED targets as static archives, and the SDK finds a module the app
# registered by its library name (RexSwitchRegisterStaticModule, sdk/src/core/dynlib_switch.cpp; dmc_devil-nx's).
# Linked as they are, the three trees would clash: each defines the same 37 register save/restore helpers
# (__restgprlr_14 and the rest, at its own addresses), PPCImageConfig, ReXModule_Register and
# ReXModule_GetImageInfo. So each module's objects become one relocatable object (ld -r) whose hidden symbols (the
# targets are built with hidden visibility: everything but the two entry points) with GLOBAL binding are made local
# (cmake/wc14_localize.cmake: the WEAK and UNIQUE ones of COMDAT groups stay global for the linker to fold), and whose
# two entry points get names of their own: wc14_module_<short>_Register and wc14_module_<short>_GetImageInfo, which
# src/wc14_static_modules.cpp registers under the library name generated/module_registry.cpp gives the runtime.
if(NOT REXGLUE_PLATFORM_SWITCH)
    return()
endif()

get_property(_wc14_modules GLOBAL PROPERTY REXGLUE_DLL_MODULE_TARGETS)
set(_wc14_module_objects)
foreach(_wc14_module IN LISTS _wc14_modules)
    if(NOT TARGET ${_wc14_module})
        continue()
    endif()
    string(REGEX REPLACE "^renut_" "" _wc14_short "${_wc14_module}")
    string(REGEX REPLACE "_xex$" "" _wc14_short "${_wc14_short}")
    set(_wc14_dir "${CMAKE_CURRENT_BINARY_DIR}/wc14_modules")
    set(_wc14_merged "${_wc14_dir}/${_wc14_module}.merged.o")
    set(_wc14_object "${_wc14_dir}/${_wc14_module}.o")
    add_custom_command(
        OUTPUT "${_wc14_object}"
        COMMAND ${CMAKE_COMMAND} -E make_directory "${_wc14_dir}"
        COMMAND "${CMAKE_LINKER}" -r -o "${_wc14_merged}" "$<FILTER:$<TARGET_OBJECTS:${_wc14_module}>,EXCLUDE,\\.gch$>"
        COMMAND ${CMAKE_COMMAND} "-DREADELF=${CMAKE_READELF}" "-DOBJCOPY=${CMAKE_OBJCOPY}"
                "-DINPUT=${_wc14_merged}" "-DOUTPUT=${_wc14_object}" "-DSHORT=${_wc14_short}"
                -P "${CMAKE_CURRENT_LIST_DIR}/wc14_localize.cmake"
        DEPENDS ${_wc14_module} "${CMAKE_CURRENT_LIST_DIR}/wc14_localize.cmake"
        COMMAND_EXPAND_LISTS
        VERBATIM
        COMMENT "wc14: ${_wc14_module} as one object with local names, for the NRO")
    add_custom_target(${_wc14_module}_nro_object DEPENDS "${_wc14_object}")
    add_dependencies(${REXGLUE_HOST_TARGET} ${_wc14_module}_nro_object)
    list(APPEND _wc14_module_objects "${_wc14_object}")
    message(STATUS "wc14: ${_wc14_module} goes into the NRO as wc14_module_${_wc14_short}_*")
endforeach()

if(_wc14_module_objects)
    set_source_files_properties(${_wc14_module_objects} PROPERTIES EXTERNAL_OBJECT TRUE GENERATED TRUE)
    target_sources(${REXGLUE_HOST_TARGET} PRIVATE ${_wc14_module_objects}
        "${CMAKE_CURRENT_SOURCE_DIR}/src/wc14_static_modules.cpp")
    target_compile_definitions(${REXGLUE_HOST_TARGET} PRIVATE WC14_STATIC_MODULES=1)
endif()
