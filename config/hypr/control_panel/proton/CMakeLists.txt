find_package(CURL 7.85 REQUIRED)
find_package(LibArchive REQUIRED)
find_package(OpenSSL REQUIRED COMPONENTS Crypto)
find_package(Threads REQUIRED)
find_package(Qt${QT_VERSION_MAJOR} REQUIRED COMPONENTS Concurrent)

add_library(xetal_proton_core STATIC
    src/config.cpp src/dependencies.cpp src/download.cpp src/icons.cpp
    src/launcher.cpp src/steam.cpp src/tools.cpp src/util.cpp)
set_target_properties(xetal_proton_core PROPERTIES CXX_STANDARD 20)
target_include_directories(xetal_proton_core PUBLIC src third_party)
target_compile_definitions(xetal_proton_core PRIVATE XETAL_PROTON_CURSOR_PATH="${CMAKE_CURRENT_SOURCE_DIR}/software_cursor.py")
target_link_libraries(xetal_proton_core PUBLIC CURL::libcurl LibArchive::LibArchive
    OpenSSL::Crypto Threads::Threads)

add_library(xetal_proton_page STATIC controller.cpp controller.h desktop.cpp desktop.h page.cpp page.h
    library.cpp library_board.cpp library_board.h shortcut_packages.cpp shortcut_packages.h shortcut_presets.cpp
    tools_page.cpp dependencies_page.cpp prefix_manager.cpp)
set_target_properties(xetal_proton_page PROPERTIES CXX_STANDARD 20)
target_link_libraries(xetal_proton_page PUBLIC xetal_proton_core Qt${QT_VERSION_MAJOR}::Widgets Qt${QT_VERSION_MAJOR}::Concurrent)
target_include_directories(xetal_proton_page PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}")
target_compile_definitions(xetal_proton_page PRIVATE XETAL_PROTON_BRIDGE_PATH="${CMAKE_CURRENT_SOURCE_DIR}/desktop_bridge.py"
    XETAL_PROTON_LINKS_PATH="${CMAKE_CURRENT_SOURCE_DIR}/shortcut_links.py"
    XETAL_PROTON_PACKAGES_PATH="${CMAKE_CURRENT_SOURCE_DIR}/shortcut_packages.py")

option(BUILD_PROTON_TESTS "Build isolated Proton backend and page tests" OFF)
if(BUILD_PROTON_TESTS)
    enable_testing()
    find_package(Qt${QT_VERSION_MAJOR} REQUIRED COMPONENTS Test)
    add_executable(proton_core_tests tests/core_tests.cpp)
    set_target_properties(proton_core_tests PROPERTIES CXX_STANDARD 20)
    target_link_libraries(proton_core_tests PRIVATE xetal_proton_core)
    add_test(NAME proton_core COMMAND proton_core_tests)
    find_package(Python3 REQUIRED COMPONENTS Interpreter)
    add_test(NAME proton_software_cursor COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_CURRENT_SOURCE_DIR}/tests/test_software_cursor.py")
    set_tests_properties(proton_software_cursor PROPERTIES TIMEOUT 60)
    add_test(NAME proton_shortcut_packages COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_CURRENT_SOURCE_DIR}/tests/test_shortcut_packages.py")
    add_test(NAME proton_desktop_handlers COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_CURRENT_SOURCE_DIR}/tests/test_desktop_bridge.py")
    add_test(NAME proton_shortcut_links COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_CURRENT_SOURCE_DIR}/tests/test_shortcut_links.py")
    find_program(PROTON_OPENSSL openssl REQUIRED)
    add_test(NAME proton_download_recovery COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_CURRENT_SOURCE_DIR}/tests/download_server.py"
        $<TARGET_FILE:proton_core_tests> "${PROTON_OPENSSL}")
    set_tests_properties(proton_download_recovery PROPERTIES TIMEOUT 100)
    add_executable(proton_page_tests tests/page_tests.cpp)
    set_target_properties(proton_page_tests PROPERTIES CXX_STANDARD 20)
    target_link_libraries(proton_page_tests PRIVATE xetal_proton_page Qt${QT_VERSION_MAJOR}::Test)
    add_test(NAME proton_page COMMAND proton_page_tests)
    set_tests_properties(proton_page PROPERTIES
        ENVIRONMENT "QT_QPA_PLATFORM=offscreen;QT_QPA_PLATFORMTHEME=;QT_PLUGIN_PATH=")
endif()
