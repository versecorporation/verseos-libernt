# PROJECT:     CompuVerse Recovery CD tools launcher
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     Reads \TOOLS\TOOLS.INI from the disc and runs the tools it lists
# COPYRIGHT:   Copyright 2026 Verse Corporation

list(APPEND SOURCE
    main.c
    resource.h)

add_rc_deps(cvtools.rc
    ${CMAKE_CURRENT_SOURCE_DIR}/res/cvtools.ico
    ${CMAKE_CURRENT_SOURCE_DIR}/resource.h)
add_executable(cvtools ${SOURCE} cvtools.rc)
set_module_type(cvtools win32gui UNICODE)
add_importlibs(cvtools user32 gdi32 comctl32 shell32 shlwapi advapi32 msvcrt kernel32)
add_cd_file(TARGET cvtools DESTINATION reactos/system32 FOR livecd)
