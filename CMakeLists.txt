cmake_minimum_required(VERSION 3.20)

project(TERIS_Traffic_Enforcement_and_Road_Intelligence_System VERSION 1.1.1 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_executable(teris-edge main.cpp)
target_compile_options(teris-edge PRIVATE
    $<$<CXX_COMPILER_ID:GNU,Clang>:-Wall;-Wextra;-Wpedantic;-Wconversion;-Wshadow>
)

include(CTest)
if(BUILD_TESTING)
    add_test(NAME teris-edge-self-test COMMAND teris-edge --self-test)
    add_test(NAME teris-edge-speed-screen COMMAND teris-edge --screen-speed 75 60)
    add_test(NAME teris-edge-rejects-invalid-speed COMMAND teris-edge --screen-speed nan 60)
    set_tests_properties(teris-edge-rejects-invalid-speed PROPERTIES WILL_FAIL TRUE)
endif()
