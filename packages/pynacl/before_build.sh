#!/bin/sh
# Compiles PyNaCl's copy of libsodium into $DEPENDENCIES/installed. Runs in PyNaCl's source folder.
set -eu
. "$(dirname "$0")/../c_libraries.sh"

(install src/libsodium --enable-static --disable-shared)
use_installed
