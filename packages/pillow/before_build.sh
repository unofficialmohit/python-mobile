#!/bin/sh
# Compiles the C libraries that Pillow needs into $DEPENDENCIES/installed. Runs in Pillow's source folder.
set -eu
. "$(dirname "$0")/../c_libraries.sh"

# Shared libraries, because Pillow links only the ones it uses itself, not those that they need in turn
install_with_cmake() {
  source="$(dirname "$(find "$DEPENDENCIES/$1" -maxdepth 2 -name CMakeLists.txt)")"
  shift
  cmake -S "$source" -B "$source/build-phone" -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$installed" \
    -DCMAKE_INSTALL_LIBDIR=lib "$@"
  cmake --build "$source/build-phone" --parallel 4
  cmake --install "$source/build-phone"
}

install_with_cmake libjpeg-turbo -DENABLE_STATIC=OFF -DWITH_TURBOJPEG=OFF -DWITH_TOOLS=OFF -DWITH_TESTS=OFF
install_with_cmake openjpeg -DBUILD_STATIC_LIBS=OFF -DBUILD_CODEC=OFF

# libaom writes and reads AVIF pictures. Pillow's own builds read them with dav1d, so they can leave out colours with
# more than 8 bits here; ours can't. On Intel processors, mostly those of emulators, libaom's faster code would need an
# assembler that isn't part of the NDK.
case "$host" in x86_64-*) cpu=generic ;; *) cpu=arm64 ;; esac
install_with_cmake libaom -DAOM_TARGET_CPU=$cpu -DBUILD_SHARED_LIBS=OFF -DCONFIG_PIC=1 -DENABLE_DOCS=OFF \
  -DENABLE_EXAMPLES=OFF -DENABLE_TESTDATA=OFF -DENABLE_TESTS=OFF -DENABLE_TOOLS=OFF
install_with_cmake libavif -DAVIF_CODEC_AOM=SYSTEM -DAOM_LIBRARY="$installed/lib/libaom.a" \
  -DAOM_INCLUDE_DIR="$installed/include" -DAVIF_LIBYUV=OFF -DAVIF_LIBSHARPYUV=OFF

export CPPFLAGS="-I$installed/include" LDFLAGS="$LDFLAGS -L$installed/lib"
(install "$DEPENDENCIES/libtiff" --disable-static --disable-tools --disable-tests --disable-contrib --disable-docs \
  --disable-cxx --disable-lzma --disable-zstd --disable-webp --disable-jbig --disable-lerc --disable-libdeflate)
(install "$DEPENDENCIES/libwebp" --disable-static --enable-libwebpmux --enable-libwebpdemux --disable-gl --disable-sdl \
  --disable-png --disable-jpeg --disable-tiff --disable-gif)
(install "$DEPENDENCIES/freetype" --disable-static --with-zlib --without-harfbuzz --without-png --without-bzip2 \
  --without-brotli)
(install "$DEPENDENCIES/lcms2" --disable-static --without-jpeg --without-tiff)
use_installed
