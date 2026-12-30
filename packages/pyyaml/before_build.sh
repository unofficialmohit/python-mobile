#!/bin/sh
# Compiles libyaml into $DEPENDENCIES/installed. Runs in PyYAML's source folder.
set -eu
. "$(dirname "$0")/../c_libraries.sh"

(install "$DEPENDENCIES/libyaml" --enable-static --disable-shared)
use_installed
