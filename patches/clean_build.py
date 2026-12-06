#!/usr/bin/env python3
"""Fix the *causes* of the build-log warnings in the upstream GFXBench scripts and CMake files.

Run from the root of the upstream checkout (after `git apply tools/patches/source-warnings.patch`).
Every replacement asserts that its anchor exists, so an upstream change fails loudly instead of silently.
"""
import glob
import os
import re
import sys

def rd(p):
    with open(p, "rb") as f:
        return f.read().decode("utf-8", "surrogateescape")

def wr(p, s):
    with open(p, "wb") as f:
        f.write(s.encode("utf-8", "surrogateescape"))

def sub(path, old, new, count=1):
    s = rd(path)
    assert s.count(old) >= 1, "anchor not found in %s: %r" % (path, old[:70])
    wr(path, s.replace(old, new, count))
    print("patched", path)

# ---------------------------------------------------------------------------------------------
# 1. cmake_minimum_required: raise ancient minimums (CMake warns "compatibility < 3.10 will be removed")
#    and call it before project() (CMake warns otherwise).
# ---------------------------------------------------------------------------------------------
MIN_RE = re.compile(r"(?im)^([ \t]*cmake_minimum_required[ \t]*\([ \t]*VERSION[ \t]+)([0-9][0-9.]*)(\.\.\.[0-9.]+)?")
PRJ_RE = re.compile(r"(?im)^[ \t]*project[ \t]*\(")
LINE_MIN_RE = re.compile(r"(?im)^[ \t]*cmake_minimum_required[ \t]*\(.*\)[ \t]*\r?\n")

def ver(v):
    return tuple(int(x) for x in v.split(".") if x != "")

n_min = n_order = 0
for root, dirs, files in os.walk("."):
    dirs[:] = [d for d in dirs if d not in (".git", "out", "tools")]
    for fn in files:
        if not (fn == "CMakeLists.txt" or fn.endswith(".cmake")):
            continue
        p = os.path.join(root, fn)
        s = rd(p)
        o = s
        def bump(m):
            global n_min
            if m.group(3) is None and ver(m.group(2)) < (3, 10):
                n_min += 1
                return m.group(1) + "3.10"
            return m.group(0)
        s = MIN_RE.sub(bump, s)
        mp, mm = PRJ_RE.search(s), LINE_MIN_RE.search(s)
        if mp and mm and mp.start() < mm.start():
            line = mm.group(0)
            s = s[:mm.start()] + s[mm.end():]
            s = s[:mp.start()] + line + s[mp.start():]
            n_order += 1
        if s != o:
            wr(p, s)
print("cmake_minimum_required raised: %d, moved before project(): %d" % (n_min, n_order))

# ---------------------------------------------------------------------------------------------
# 2. Poco: do not search for MySQL when the Data module is disabled
# ---------------------------------------------------------------------------------------------
sub("3rdparty/poco/CMakeLists.txt", "include(FindMySQL)\n", "if(NOT DISABLE_DATA)\n  include(FindMySQL)\nendif()\n")

# ---------------------------------------------------------------------------------------------
# 3. systeminfo: say it plainly instead of "!!!" on a normal, expected configuration
# ---------------------------------------------------------------------------------------------
sub("frameworks/systeminfo/CMakeLists.txt",
    'message("Vulkan not found, uses nullvulkaninfocollector!!!")',
    'message(STATUS "Vulkan is not used on this platform: using nullvulkaninfocollector")')

# ---------------------------------------------------------------------------------------------
# 4. app_ios: the version-specific images folder is optional -> copy it only if it exists
# ---------------------------------------------------------------------------------------------
old = ("execute_process(COMMAND ${CMAKE_COMMAND} -E copy_directory ${CMAKE_CURRENT_LIST_DIR}/res/${PRODUCT_ID}-${BENCHMARK_VERSION_MAJOR}.${BENCHMARK_VERSION_MINOR}/images/ ${CMAKE_BINARY_DIR}/${PRODUCT_ID}_images/)")
new = ("if(EXISTS ${CMAKE_CURRENT_LIST_DIR}/res/${PRODUCT_ID}-${BENCHMARK_VERSION_MAJOR}.${BENCHMARK_VERSION_MINOR}/images/)\n"
       "    execute_process(COMMAND ${CMAKE_COMMAND} -E copy_directory ${CMAKE_CURRENT_LIST_DIR}/res/${PRODUCT_ID}-${BENCHMARK_VERSION_MAJOR}.${BENCHMARK_VERSION_MINOR}/images/ ${CMAKE_BINARY_DIR}/${PRODUCT_ID}_images/)\n"
       "endif()")
sub("app_ios/CMakeLists.txt", old, new)

# ---------------------------------------------------------------------------------------------
# 5. build-3rdparty.sh: AgilitySDK (Direct3D 12 SDK) was built twice and is useless on iOS;
#    X11 does not exist on iOS
# ---------------------------------------------------------------------------------------------
sub("scripts/build-3rdparty.sh",
    "\t3rdparty/poco\n\t3rdparty/AgilitySDK\n\"\n\nif [[ $PRODUCT_ID != *_dx* ]]; then\n\tPROJECTS+=\" 3rdparty/AgilitySDK\"\nfi\n",
    "\t3rdparty/poco\n\"\n\n# AgilitySDK is the Direct3D 12 SDK: not needed on iOS\nif [[ $PLATFORM != ios* ]]; then\n\tPROJECTS+=\" 3rdparty/AgilitySDK\"\nfi\n")
sub("scripts/build-3rdparty.sh",
    '                COMMON_OPTS="-DCMAKE_OSX_DEPLOYMENT_TARGET=14"\n',
    '                COMMON_OPTS="-DCMAKE_OSX_DEPLOYMENT_TARGET=14 -DCMAKE_DISABLE_FIND_PACKAGE_X11=YES"\n')

# ---------------------------------------------------------------------------------------------
# 6. build.sh (iOS): build the .app directly (no signed xcarchive that is bound to fail without a
#    development team) and do not look for desktop-only packages
# ---------------------------------------------------------------------------------------------
sub("scripts/build.sh", 'app_ios_TARGET="-t xcarchive"', 'app_ios_TARGET="-t app_ios"')
sub("scripts/build.sh",
    '        COMMON_OPTS+=" -DRENDER_API=Metal -DCMAKE_OSX_DEPLOYMENT_TARGET=14"\n',
    '        COMMON_OPTS+=" -DRENDER_API=Metal -DCMAKE_OSX_DEPLOYMENT_TARGET=14"\n'
    '        # desktop-only packages that do not exist on iOS (same approach the macOS branch uses)\n'
    '        COMMON_OPTS+=" -DCMAKE_DISABLE_FIND_PACKAGE_glfw3=YES -DCMAKE_DISABLE_FIND_PACKAGE_GLFW3=YES"\n'
    '        COMMON_OPTS+=" -DCMAKE_DISABLE_FIND_PACKAGE_clew=YES -DCMAKE_DISABLE_FIND_PACKAGE_cudaw=YES -DCMAKE_DISABLE_FIND_PACKAGE_Vulkan=YES"\n')

# ---------------------------------------------------------------------------------------------
# 7. run_cmake: pass a -D option only to projects that actually read the variable
#    (cmake warns "Manually-specified variables were not used" for each one that is not)
# ---------------------------------------------------------------------------------------------
anchor = "\tset -e\n\n\tif [[ -n $NG_CMAKE_TOOLCHAIN_FILE ]]\n"
block = r'''	set -e

	# pass a -D option only to projects that read the variable (otherwise cmake warns about every unused one)
	if [[ -d $listdir ]]
	then
		scan_dirs=("$listdir")
		case $listdir in
			*/3rdparty/*) ;;	# a third-party library only knows its own variables
			*) [[ -n $WORKSPACE && -d $WORKSPACE ]] && scan_dirs+=("$WORKSPACE") ;;
		esac
		used_args=()
		for arg in "$@"
		do
			if [[ $arg == -D* && $arg != -DCMAKE_* ]]
			then
				var=${arg#-D}
				var=${var%%[=:]*}
				if ! grep -rqw --include=CMakeLists.txt --include='*.cmake' --include='*.in' \
					--exclude-dir=out --exclude-dir=.git --exclude-dir=3rdparty --exclude-dir=tools \
					-e "$var" "${scan_dirs[@]}" 2>/dev/null
				then
					echo "[INFO] not passing -D$var: the project does not use it"
					continue
				fi
			fi
			used_args+=("$arg")
		done
		set -- "${used_args[@]}"
	fi

	if [[ -n $NG_CMAKE_TOOLCHAIN_FILE ]]
'''
sub("frameworks/cmake-utils/scripts/run_cmake", anchor, block)
# ---------------------------------------------------------------------------------------------
# 8. compiler_flags.cmake: "-s" (strip symbols) is a GCC/linker flag. It was added to the *compile*
#    flags of every non-Clang-looking build, and Apple clang rejects it under -Werror
#    ("argument unused during compilation: '-s'"). Strip only with GCC.
# ---------------------------------------------------------------------------------------------
sub("frameworks/cmake-utils/cmake/compiler_flags.cmake",
    'elseif (UNIX)\n    set(CMAKE_CXX_FLAGS_RELEASE "${CMAKE_CXX_FLAGS_RELEASE} -s")\n    set(CMAKE_CXX_FLAGS_MINSIZEREL "${CMAKE_CXX_FLAGS_MINSIZEREL} -s")\n',
    'elseif (UNIX)\n    if(CMAKE_CXX_COMPILER_ID STREQUAL "GNU")\n        set(CMAKE_CXX_FLAGS_RELEASE "${CMAKE_CXX_FLAGS_RELEASE} -s")\n        set(CMAKE_CXX_FLAGS_MINSIZEREL "${CMAKE_CXX_FLAGS_MINSIZEREL} -s")\n    endif()\n')
# ---------------------------------------------------------------------------------------------
# 9. compiler_flags.cmake picked the GCC branch (-Wno-class-memaccess, -Wno-maybe-uninitialized, -Werror)
#    for Apple clang, because AppleClang's id is "APPLECLANG", not "CLANG". Select the Clang branch
#    by the real compiler / platform instead.
# ---------------------------------------------------------------------------------------------
sub("frameworks/cmake-utils/cmake/compiler_flags.cmake",
    "if ( (CXX_COMPILER_ID_UPPER STREQUAL CLANG) OR APPLE)",
    'if ( (CXX_COMPILER_ID_UPPER MATCHES "CLANG") OR APPLE OR IOS OR CMAKE_SYSTEM_NAME MATCHES "Darwin|iOS")')
print("clean_build: done")
