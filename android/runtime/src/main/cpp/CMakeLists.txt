cmake_minimum_required(VERSION 3.22)
project(python_mobile C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_EXTENSIONS OFF)

set(prefix "${PYTHON_FOLDER}/${ANDROID_ABI}/prefix")
set(shared "${CMAKE_CURRENT_SOURCE_DIR}/../../../../../native/CPythonRuntime")

add_library(python_mobile SHARED jni.c "${shared}/runtime.c")
target_include_directories(python_mobile PRIVATE "${shared}/include" "${prefix}/include/python${PYTHON_SERIES}")
target_link_directories(python_mobile PRIVATE "${prefix}/lib")
target_link_libraries(python_mobile PRIVATE "python${PYTHON_SERIES}")
target_compile_options(python_mobile PRIVATE -Wall -Wextra -Werror -fvisibility=hidden)
# newer Android devices use 16 KB memory pages and refuse libraries that are aligned for less
target_link_options(python_mobile PRIVATE -Wl,-z,max-page-size=16384)
