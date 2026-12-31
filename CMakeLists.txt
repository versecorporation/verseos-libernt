cmake_minimum_required(VERSION 3.16)
project(CompuVerseLauncher C)

file(READ "${CMAKE_CURRENT_SOURCE_DIR}/VERSION" LAUNCHER_VERSION)
string(STRIP "${LAUNCHER_VERSION}" LAUNCHER_VERSION)

add_executable(CompuVerseLauncher WIN32 src/main.c res/launcher.rc)
set_source_files_properties(res/launcher.rc PROPERTIES COMPILE_FLAGS "-I${CMAKE_CURRENT_SOURCE_DIR}/res")
target_compile_definitions(CompuVerseLauncher PRIVATE
    UNICODE _UNICODE WIN32_LEAN_AND_MEAN
    LAUNCHER_VERSION=L"${LAUNCHER_VERSION}")
target_compile_options(CompuVerseLauncher PRIVATE -municode -O2 -Wall)
target_link_options(CompuVerseLauncher PRIVATE -municode -mwindows)
target_link_libraries(CompuVerseLauncher PRIVATE comctl32 shell32 shlwapi ole32 uuid)
