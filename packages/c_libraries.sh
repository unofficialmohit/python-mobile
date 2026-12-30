# Compiles C libraries for the phone into $DEPENDENCIES/installed. Each before_build.sh that needs it starts with this file.

installed="$DEPENDENCIES/installed"
case "$CIBUILDWHEEL_BUILD_IDENTIFIER" in
  *ios_arm64_iphoneos) tools=arm64-apple-ios host=arm64-apple-ios ;;
  *ios_arm64_iphonesimulator) tools=arm64-apple-ios-simulator host=arm64-apple-ios ;;
  *ios_x86_64_iphonesimulator) tools=x86_64-apple-ios-simulator host=x86_64-apple-ios ;;
  *android_arm64_v8a) tools= host=aarch64-linux-android ;;
  *android_x86_64) tools= host=x86_64-linux-android ;;
esac
if [ -n "$tools" ]; then
  export CC="$tools-clang" AR="$tools-ar" RANLIB="xcrun ranlib" CFLAGS="-O2"
fi

# install <folder of a library> [configure options]
# Changes the folder, so call it in parentheses.
install() {
  cd "$(dirname "$(find "$1" -maxdepth 2 -name configure)")"
  shift
  ./configure --quiet --host="$host" --build="$(uname -m)-build-machine" --prefix="$installed" \
    --with-pic --disable-dependency-tracking "$@"
  make -s -j4
  make -s install
}

# Lets a package that is built with setuptools find the installed libraries, and those of the system.
use_installed() {
  includes="$installed/include" libraries="$installed/lib"
  if [ -z "$tools" ]; then
    system="$(dirname "$($CC -print-file-name=libz.so)")" # <NDK's sysroot>/usr/lib/<processor>/<API level>
    includes="$includes:$system/../../../include" libraries="$libraries:$system"
  fi
  printf '\n[build_ext]\ninclude_dirs = %s\nlibrary_dirs = %s\n' "$includes" "$libraries" >>setup.cfg
}
