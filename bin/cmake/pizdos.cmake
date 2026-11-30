# pizdos: a Unix whose programs are WebAssembly modules, linked with lib/c
# into executables of its kernel. A library is an archive: it has no shared
# ones. What is installed is the realm's.
include(Platform/UnixPaths)
set(UNIX 1)
set(CMAKE_EXECUTABLE_SUFFIX "")
set(CMAKE_STATIC_LIBRARY_PREFIX "lib")
set(CMAKE_STATIC_LIBRARY_SUFFIX ".a")
set(CMAKE_DL_LIBS "")
set_property(GLOBAL PROPERTY TARGET_SUPPORTS_SHARED_LIBS FALSE)
list(APPEND CMAKE_SYSTEM_PREFIX_PATH /pzd/realm/system)
