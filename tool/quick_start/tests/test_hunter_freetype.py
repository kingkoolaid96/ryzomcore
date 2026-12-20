"""Offline regression for NeL's Hunter/FindFreetype adapter.

Run: python3 tool/quick_start/tests/test_hunter_freetype.py -v
Requires CMake >= 3.28 and a C/C++ toolchain; no Hunter download is performed.
The two production CMakeLists are copied unchanged into an isolated tree.
Only unrelated subtrees/helpers and the installed package are fixture stubs.
"""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[3]

PROJECT = r"""
cmake_minimum_required(VERSION 3.28)
project(FreeTypeAdapterFixture VERSION 4.1.0.0 LANGUAGES C CXX)
set(RyzomCore_VERSION ${PROJECT_VERSION})
set(WITH_3D ON)
set(WITH_STATIC ON)
set(WITH_EXTERNAL OFF)
set(HUNTER_ENABLED ON)
set(CMAKE_FIND_USE_PACKAGE_REGISTRY OFF)
set(CMAKE_FIND_USE_SYSTEM_PACKAGE_REGISTRY OFF)

function(HUNTER_ADD_PACKAGE name)
  if(NOT name STREQUAL "freetype")
    message(FATAL_ERROR "Unexpected Hunter dependency: ${name}")
  endif()
endfunction()

# Keep the actual nel3d target configuration, replacing only engine compilation.
function(NL_TARGET_LIB name)
  add_library(${name} STATIC "${CMAKE_SOURCE_DIR}/probe.cpp")
endfunction()
foreach(helper NL_DEFAULT_PROPS NL_ADD_RUNTIME_FLAGS NL_ADD_STATIC_VID_DRIVERS
               NL_ADD_LIB_SUFFIX NL_GEN_PC)
  function(${helper})
  endfunction()
endforeach()
add_library(NeL::misc INTERFACE IMPORTED)
add_subdirectory(nel)
"""

CHECK = r"""
add_subdirectory(3d)
set(errors "")
if(NOT FREETYPE_FOUND)
  list(APPEND errors "missing uppercase FREETYPE_FOUND")
endif()
if(NOT TARGET Freetype::Freetype)
  list(APPEND errors "missing canonical Freetype::Freetype")
endif()
get_target_property(definitions nel3d COMPILE_DEFINITIONS)
if(NOT "HAVE_FREETYPE" IN_LIST definitions)
  list(APPEND errors "nel3d missing HAVE_FREETYPE")
endif()
if("NL_DONT_USE_EXTERNAL_CODE" IN_LIST definitions)
  list(APPEND errors "nel3d selected GDI fallback (NL_DONT_USE_EXTERNAL_CODE)")
endif()
get_target_property(libraries nel3d LINK_LIBRARIES)
if(NOT "Freetype::Freetype" IN_LIST libraries)
  list(APPEND errors "nel3d not linked to canonical FreeType target")
endif()
if(WITH_EXTERNAL)
  list(APPEND errors "unrelated WITH_EXTERNAL was enabled")
endif()
if(errors)
  message(FATAL_ERROR "FreeType adapter regression: ${errors}")
endif()
"""

PACKAGE = r"""
# Hunter's lowercase config contract: a scoped imported target, no uppercase flag.
add_library(freetype::freetype INTERFACE IMPORTED)
set_target_properties(freetype::freetype PROPERTIES
  INTERFACE_INCLUDE_DIRECTORIES "${CMAKE_CURRENT_LIST_DIR}/include"
  INTERFACE_COMPILE_DEFINITIONS FIXTURE_FREETYPE_USAGE_REQUIREMENT)
"""

PROBE = r"""
#ifndef HAVE_FREETYPE
#error nel3d did not enable FreeType
#endif
#ifdef NL_DONT_USE_EXTERNAL_CODE
#error nel3d selected the GDI fallback
#endif
#ifndef FIXTURE_FREETYPE_USAGE_REQUIREMENT
#error imported target compile requirements were lost
#endif
#include <fixture_freetype.h>
int freetype_adapter_probe() { return FIXTURE_FREETYPE_HEADER; }
"""


class HunterFreeTypeTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="nel-freetype-")
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.source = self.directory / "source"
        self.build = self.directory / "build"
        for name in ("nel/CMakeLists.txt", "nel/src/3d/CMakeLists.txt",
                     "cmake/config.cmake.in", "cmake/config-internal.cmake.in"):
            destination = self.source / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, destination)
        for name in ("nel/3rdparty/CMakeLists.txt", "nel/tools/CMakeLists.txt",
                     "nel/src/3d/driver/CMakeLists.txt"):
            self.write(name, "# Unrelated subtree intentionally omitted.\n")
        self.write("CMakeLists.txt", PROJECT)
        self.write("nel/src/CMakeLists.txt", CHECK)
        self.write("probe.cpp", PROBE)
        self.write("package/freetype-config.cmake", PACKAGE)
        self.write("package/include/fixture_freetype.h",
                   "#define FIXTURE_FREETYPE_HEADER 1\n")

    def write(self, name, content):
        path = self.source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def cmake(self, *arguments):
        return subprocess.run(["cmake", *map(str, arguments)],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, timeout=90)

    def run_cmake(self, *arguments):
        result = self.cmake(*arguments)
        self.assertEqual(result.returncode, 0, result.stdout)
        return result.stdout

    def configure(self, *arguments):
        return self.cmake("-S", self.source, "-B", self.build,
                          "-Dfreetype_DIR=" + str(self.source / "package"),
                          *arguments)

    def configure_and_build(self, *arguments):
        result = self.configure(*arguments)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.run_cmake("--build", self.build, "--config", "Release", "--target", "nel3d")

    def test_hunter_lowercase_config_selects_freetype(self):
        self.write("nel/src/CMakeLists.txt", CHECK + r"""
get_target_property(aliased Freetype::Freetype ALIASED_TARGET)
if(NOT aliased STREQUAL "freetype::freetype")
  message(FATAL_ERROR "Canonical target must retain the installed Hunter target")
endif()
""")
        self.configure_and_build()
        config = (self.build / "nel/generated/NeLConfig.cmake").read_text(encoding="utf-8")
        self.assertIn("set(_NeL_3d_dependencies Freetype)", config)

    def test_hunter_overrides_stale_uppercase_not_found(self):
        self.configure_and_build("-DFREETYPE_FOUND=FALSE")

    def test_hunter_preserves_existing_canonical_target(self):
        existing = r"""
add_library(Freetype::Freetype INTERFACE IMPORTED)
set_target_properties(Freetype::Freetype PROPERTIES
  INTERFACE_LINK_LIBRARIES freetype::freetype
  FIXTURE_ORIGINAL_TARGET preserved)
"""
        self.write("package/freetype-config.cmake", PACKAGE + existing)
        self.write("nel/src/CMakeLists.txt", CHECK + r"""
get_target_property(original Freetype::Freetype FIXTURE_ORIGINAL_TARGET)
if(NOT original STREQUAL "preserved")
  message(FATAL_ERROR "Existing canonical FreeType target was replaced")
endif()
""")
        self.configure_and_build()

    def test_hunter_missing_imported_target_fails_closed(self):
        self.write("package/freetype-config.cmake", "# Invalid package: no target.\n")
        result = self.configure()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn('ALIAS target "Freetype::Freetype"', result.stdout)
        self.assertIn('target "freetype::freetype" does not', " ".join(result.stdout.split()))

    def test_hunter_rejected_config_fails_closed(self):
        self.write("package/freetype-config.cmake", PACKAGE + r"""
set(freetype_FOUND FALSE)
set(freetype_NOT_FOUND_MESSAGE "fixture package intentionally rejected")
""")
        result = self.configure()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("fixture package intentionally rejected", result.stdout)

    def test_normal_find_module_selects_freetype(self):
        # Run CMake's real FindFreetype against a tiny offline installed library.
        self.write("dependency/CMakeLists.txt", r"""
cmake_minimum_required(VERSION 3.28)
project(FreeTypeFixture LANGUAGES C)
add_library(freetype STATIC freetype.c)
install(TARGETS freetype ARCHIVE DESTINATION lib)
install(DIRECTORY include/ DESTINATION include/freetype2)
""")
        self.write("dependency/freetype.c", "int fixture_freetype(void) { return 1; }\n")
        self.write("dependency/include/ft2build.h", "/* fixture header */\n")
        self.write("dependency/include/freetype/config/ftheader.h", "/* fixture header */\n")
        self.write("dependency/include/freetype/freetype.h",
                   "#define FREETYPE_MAJOR 2\n#define FREETYPE_MINOR 0\n#define FREETYPE_PATCH 0\n")
        dependency_build = self.directory / "dependency-build"
        prefix = self.directory / "installed"
        self.run_cmake("-S", self.source / "dependency", "-B", dependency_build,
                       "-DCMAKE_INSTALL_PREFIX=" + str(prefix))
        self.run_cmake("--build", dependency_build, "--config", "Release", "--target", "install")
        self.write("CMakeLists.txt", PROJECT.replace("set(HUNTER_ENABLED ON)",
                                                   "set(HUNTER_ENABLED OFF)"))
        self.write("probe.cpp", PROBE.split("#ifndef FIXTURE_FREETYPE_USAGE_REQUIREMENT")[0]
                   + "#include <ft2build.h>\nint freetype_adapter_probe() { return 1; }\n")
        self.configure_and_build("-DCMAKE_PREFIX_PATH=" + str(prefix),
                                 "-DCMAKE_FIND_PACKAGE_PREFER_CONFIG=OFF")
        cache = (self.build / "CMakeCache.txt").read_text(encoding="utf-8")
        self.assertIn(str(prefix.as_posix()) + "/lib/", cache)
        self.assertIn(str(prefix.as_posix()) + "/include/freetype2", cache)

    def test_normal_missing_package_keeps_optional_fallback(self):
        self.write("CMakeLists.txt", PROJECT.replace("set(HUNTER_ENABLED ON)",
                                                   "set(HUNTER_ENABLED OFF)"))
        self.write("nel/src/CMakeLists.txt", r"""
add_subdirectory(3d)
get_target_property(definitions nel3d COMPILE_DEFINITIONS)
if(FREETYPE_FOUND OR TARGET Freetype::Freetype OR
   "HAVE_FREETYPE" IN_LIST definitions OR
   NOT "NL_DONT_USE_EXTERNAL_CODE" IN_LIST definitions)
  message(FATAL_ERROR "Optional FindFreetype fallback changed")
endif()
""")
        self.write("probe.cpp", r"""
#ifndef NL_DONT_USE_EXTERNAL_CODE
#error missing optional fallback
#endif
#ifdef HAVE_FREETYPE
#error unexpectedly enabled FreeType
#endif
int fallback_probe() { return 1; }
""")
        self.configure_and_build("-DCMAKE_DISABLE_FIND_PACKAGE_Freetype=TRUE")

    def test_emscripten_retains_port_options(self):
        self.write("CMakeLists.txt", PROJECT.replace("set(HUNTER_ENABLED ON)",
                       "set(HUNTER_ENABLED OFF)\nset(EMSCRIPTEN TRUE)"))
        self.write("nel/src/CMakeLists.txt", CHECK + r"""
get_target_property(options Freetype::Freetype INTERFACE_COMPILE_OPTIONS)
if(NOT "-sUSE_FREETYPE=1" IN_LIST options)
  message(FATAL_ERROR "Emscripten FreeType port option was lost")
endif()
""")
        # Host compiler cannot compile an Emscripten port; exercise configuration.
        result = self.configure()
        self.assertEqual(result.returncode, 0, result.stdout)


if __name__ == "__main__":
    unittest.main()
