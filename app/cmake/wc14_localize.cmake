# wc14-nx (2026-12-06): one module's merged object (ld -r) to the object the NRO links, run by
# wc14_switch_modules.cmake as `cmake -DREADELF= -DOBJCOPY= -DINPUT= -DOUTPUT= -DSHORT= -P wc14_localize.cmake`.
#
# Every hidden definition outside a COMDAT group becomes local: the generated functions and helpers (__restgprlr_14 ...,
# WEAK, each tree's at its own addresses: left global the linker would keep one for all three trees), PPCImageConfig
# and every other definition each tree has of its own. objcopy's --localize-hidden would also take the ones in COMDAT
# groups (inline functions, their static locals such as
# rex::log::cpu()::id, template instances): the final link keeps one group copy and discards this one, and a
# reference from this object's code to the now-local symbol then names a discarded section ("defined in discarded
# section"). Those stay global and the linker folds them into the one copy, as it does for any two objects.
# The two entry points get the module's own names.
foreach(_var READELF OBJCOPY INPUT OUTPUT SHORT)
    if(NOT DEFINED ${_var})
        message(FATAL_ERROR "wc14_localize.cmake: ${_var} not set")
    endif()
endforeach()

execute_process(COMMAND "${READELF}" -sW "${INPUT}" OUTPUT_VARIABLE _symtab RESULT_VARIABLE _rc)
if(NOT _rc EQUAL 0)
    message(FATAL_ERROR "readelf failed on ${INPUT}")
endif()

# The sections of a COMDAT group (flag G in readelf -SW): "[ N] name TYPE addr off size es FLAGS ...".
execute_process(COMMAND "${READELF}" -SW "${INPUT}" OUTPUT_VARIABLE _sections RESULT_VARIABLE _rc)
if(NOT _rc EQUAL 0)
    message(FATAL_ERROR "readelf -S failed on ${INPUT}")
endif()
string(REGEX MATCHALL "[^\n]+" _lines "${_sections}")
set(_group_sections)
foreach(_line IN LISTS _lines)
    if(_line MATCHES "^ *\\[ *([0-9]+)\\] +[^ ]+ +[A-Z_]+ +[0-9a-f]+ +[0-9a-f]+ +[0-9a-f]+ +[0-9a-f]+ +([A-Za-z]*G[A-Za-z]*) ")
        list(APPEND _group_sections "${CMAKE_MATCH_1}")
    endif()
endforeach()

# Num: Value Size Type Bind Vis Ndx Name. Every hidden definition outside a group: GLOBAL ones and the generated
# functions, which are WEAK so that hooks can replace them (none of these modules' functions is hooked by the app).
string(REGEX MATCHALL "[^\n]+" _lines "${_symtab}")
set(_local)
foreach(_line IN LISTS _lines)
    if(_line MATCHES "^ *[0-9]+: +[0-9a-fA-F]+ +[0-9]+ +[A-Z_]+ +(GLOBAL|WEAK) +HIDDEN +([0-9]+) +([^ ]+)$")
        set(_name "${CMAKE_MATCH_3}")
        set(_ndx "${CMAKE_MATCH_2}")
        list(FIND _group_sections "${_ndx}" _in_group)
        if(_in_group EQUAL -1)
            list(APPEND _local "${_name}")
        endif()
    endif()
endforeach()
list(REMOVE_DUPLICATES _local)
list(LENGTH _local _count)
list(JOIN _local "\n" _text)
file(WRITE "${OUTPUT}.localize.txt" "${_text}\n")

execute_process(
    COMMAND "${OBJCOPY}" "--localize-symbols=${OUTPUT}.localize.txt"
            --redefine-sym "ReXModule_Register=wc14_module_${SHORT}_Register"
            --redefine-sym "ReXModule_GetImageInfo=wc14_module_${SHORT}_GetImageInfo"
            "${INPUT}" "${OUTPUT}"
    RESULT_VARIABLE _rc)
if(NOT _rc EQUAL 0)
    message(FATAL_ERROR "objcopy failed on ${INPUT}")
endif()
list(LENGTH _group_sections _groups)
message(STATUS "wc14: ${SHORT}: ${_count} hidden symbols made local (${_groups} group sections kept)")
