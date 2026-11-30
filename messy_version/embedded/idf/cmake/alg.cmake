# Shared build logic for one AEAD algorithm component.
#
# Each components/alg_<name>/CMakeLists.txt sets
#   ALG_NAME   short label, also the prefix that makes its symbols unique
#   ALG_DIR    source directory relative to the repository root
#   ALG_SRCS   its .c files (same list software/bench/build.sh compiles)
#   ALG_API    ON  -> force-include the algorithm's own api.h and rename its
#                     crypto_aead_encrypt/decrypt (every finalist exports the
#                     same names, which collide in one static image)
#              OFF -> pass sizes and function names explicitly (sipcon64)
#   ALG_DEFS   any extra -D renames for colliding internal symbols
# and then include()s this file. Sources are used in place: nothing in
# algorithms/lwc-finalists/ or the other vendored directories is copied or edited.

get_filename_component(REPO "${CMAKE_CURRENT_LIST_DIR}/../../.." ABSOLUTE)
set(ALG_SRCDIR "${REPO}/${ALG_DIR}")

set(_abs "")
foreach(f ${ALG_SRCS})
  list(APPEND _abs "${ALG_SRCDIR}/${f}")
endforeach()
# the same 51-line wrapper the x86 study uses, so both studies share one ABI
list(APPEND _abs "${REPO}/software/bench/wrap/wrapper.c")

idf_component_register(SRCS ${_abs})

target_include_directories(${COMPONENT_LIB} PRIVATE
  "${ALG_SRCDIR}" "${REPO}/algorithms/lwc-finalists")

# Vendored reference code: old C. GCC 15 defaults to C23, where empty
# parameter lists and implicit declarations are errors, so pin C11, and silence
# warnings from code we do not own.
target_compile_options(${COMPONENT_LIB} PRIVATE -std=gnu11 -w)

# one unique name per wrapper entry point
target_compile_definitions(${COMPONENT_LIB} PRIVATE
  bench_key_bytes=${ALG_NAME}_bench_key_bytes
  bench_npub_bytes=${ALG_NAME}_bench_npub_bytes
  bench_abytes=${ALG_NAME}_bench_abytes
  bench_encrypt=${ALG_NAME}_bench_encrypt
  bench_decrypt=${ALG_NAME}_bench_decrypt)

if(ALG_API)
  target_compile_options(${COMPONENT_LIB} PRIVATE "SHELL:-include api.h")
  target_compile_definitions(${COMPONENT_LIB} PRIVATE
    crypto_aead_encrypt=${ALG_NAME}_aead_encrypt
    crypto_aead_decrypt=${ALG_NAME}_aead_decrypt)
endif()

if(ALG_DEFS)
  target_compile_definitions(${COMPONENT_LIB} PRIVATE ${ALG_DEFS})
endif()
