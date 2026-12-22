cmake_minimum_required(VERSION 3.16)
project(filter_example LANGUAGES CXX)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

# Two targets compile the same file with different settings.
add_library(regular STATIC filter.cpp offset.cpp)
add_library(wide STATIC filter.cpp)
target_compile_definitions(regular PRIVATE FILTER_SCALE=2)
target_compile_definitions(wide PRIVATE FILTER_SCALE=8)
