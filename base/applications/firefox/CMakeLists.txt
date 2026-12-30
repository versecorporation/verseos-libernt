# CompuVerse: Firefox ships with this image instead of the Simple Web Browser.
#
# Firefox is redistributed unmodified under the Mozilla Public License, so nothing here
# rebuilds or rebrands it: the build downloads Mozilla's own win32 release, unpacks it,
# and this file installs the unpacked directory into Program Files\Firefox. The archive
# is never part of this repository. Point FIREFOX_DIR at the unpacked directory (the one
# holding firefox.exe) and the whole tree is installed; leave it unset and the image is
# built without a browser, which is what a plain fork of upstream gets.
#
# The version is chosen by whoever runs the build: it has to be one that actually starts
# on this kernel, and that is recorded in tools/branding/FIREFOX.md.

if(DEFINED ENV{FIREFOX_DIR} AND EXISTS "$ENV{FIREFOX_DIR}/firefox.exe")
    file(GLOB_RECURSE _firefox_files RELATIVE "$ENV{FIREFOX_DIR}" "$ENV{FIREFOX_DIR}/*")
    foreach(_f ${_firefox_files})
        get_filename_component(_dir "${_f}" DIRECTORY)
        if(_dir)
            add_cd_file(FILE "$ENV{FIREFOX_DIR}/${_f}"
                        DESTINATION "Program Files/Firefox/${_dir}" FOR all)
        else()
            add_cd_file(FILE "$ENV{FIREFOX_DIR}/${_f}"
                        DESTINATION "Program Files/Firefox" FOR all)
        endif()
    endforeach()
    list(LENGTH _firefox_files _firefox_count)
    message(STATUS "CompuVerse: shipping Firefox, ${_firefox_count} files from $ENV{FIREFOX_DIR}")
else()
    message(WARNING "CompuVerse: FIREFOX_DIR is not set, the image ships without a browser")
endif()
