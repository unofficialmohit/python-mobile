#!/bin/sh
# Compiles the C libraries that lxml needs into $DEPENDENCIES/installed. Runs in lxml's source folder.
set -eu
. "$(dirname "$0")/../c_libraries.sh"

if [ -d "$DEPENDENCIES/libiconv" ]; then
  # shared, because its licence (LGPL) asks that users can replace it
  (install "$DEPENDENCIES/libiconv" --enable-shared --disable-static)
  iconv="--with-iconv=$installed"
fi
(install "$DEPENDENCIES/libxml2" --disable-shared --with-zlib "${iconv:---with-iconv}" --without-lzma --without-python)
patch -s -p1 -d "$DEPENDENCIES"/libxslt/* <libxslt-1.1.43-backport1.patch # lxml ships these fixes
(install "$DEPENDENCIES/libxslt" --disable-shared --with-libxml-prefix="$installed" --without-crypto --without-python)
