# Development

## Set up

You need [uv](https://docs.astral.sh/uv/), and for the platform you work on:

- **iOS:** a Mac with Xcode 26 or later and an iPhone simulator, and CocoaPods for its example app.
- **Android:** JDK 17 or later, and the Android SDK with an emulator. Gradle installs the NDK and CMake by itself.
- **Compiled packages:** [Rust](https://rustup.rs) 1.85 or later with the targets of the platform:

  ```bash
  rustup target add aarch64-apple-ios aarch64-apple-ios-sim x86_64-apple-ios   # iOS
  rustup target add aarch64-linux-android x86_64-linux-android                 # Android
  ```

```bash
uv sync --all-packages
uv run python-mobile-tools build-ios
uv run python-mobile-tools build-packages ios
uv run python-mobile-tools build-android
uv run python-mobile-tools build-packages android
```

`build-ios` compiles CPython for iPhone and both simulators, then creates `build/ios/artifacts/Python.xcframework`. The
first run compiles everything. Later runs keep the compiled parts and only package again; delete
`build/ios/Python-<version>` to start over.

`build-android` downloads python.org's Android builds, and creates the library and its Gradle plugin in `build/maven`, a
local Maven repository. It also puts the Python tools that the plugin starts into `build/tools`. The example app uses
both. Run it before opening `android/` in Android Studio.

`build-packages` compiles every package that has a recipe for one platform and puts the results into `build/packages`,
with an index that `python-mobile sync` and the Gradle plugin read. The first run compiles every package for each
processor type, which takes a while. Finished ones stay in `build/wheels` until their recipe changes. For Android, the
first run also installs a second NDK (27.3) into your SDK, the one Python itself is built with. That needs "Android SDK
Command-line Tools (latest)" from Android Studio's SDK Manager.

## Test

| Command | What it checks |
| --- | --- |
| `uv run pytest --cov` | The build tools and the Python startup code |
| `uv run python-mobile-tools test-swift` | The Swift API, on a simulator |
| `uv run python-mobile-tools verify-ios spm` | The Swift Package Manager example app, on a simulator |
| `uv run python-mobile-tools verify-ios cocoapods` | The CocoaPods example app, on a simulator |
| `uv run python-mobile-tools test-kotlin` | The Kotlin API and the Gradle plugin, on this computer and on an emulator |
| `uv run python-mobile-tools verify-android` | The Android example app as a release build, on an emulator |

The Android commands need a running emulator. They never use a connected phone.

The Podfile in `examples/ios-cocoapods` runs `python-mobile sync`. To install its pods by hand, use `uv run pod install`
there, so that it finds the command.

Before a pull request also run `uv run ruff check .`, `uv run ruff format .`, `uv run mypy` and
`xcrun swift-format lint --strict -r ios examples/ios-shared`. CI runs all of these.

Build folders inside `/private/tmp` hide a CocoaPods problem: Xcode's script sandbox allows everything there.

### On a phone

Simulators and emulators hide some limits, so check real devices before a release. On an Android phone, open
`examples/android` in Android Studio and run it. On an iPhone:

1. Open `examples/ios-spm/Example.xcodeproj` in Xcode.
2. Under Signing & Capabilities, choose your team. Don't commit that change.
3. Run the app on the phone. Every line in the list must be green.

To test a binary that isn't released yet once a release exists, start Xcode with
`PYTHON_MOBILE_LOCAL=1 open -a Xcode examples/ios-spm/Example.xcodeproj`.

## Where things are

| Folder | Contents |
| --- | --- |
| `versions.toml` | Every version and checksum. After a change, run `uv run python-mobile-tools render` |
| `native/CPythonRuntime` | C code that starts and calls Python, shared by iOS and Android |
| `ios/` | The Swift API and its tests |
| `android/runtime` | The Kotlin API, its JNI code and its tests |
| `android/gradle-plugin` | The plugin that adds the library and an app's packages |
| `python/` | Code that runs inside the interpreter: the startup, and the events that apps can use |
| `packages/` | A recipe for each package that has to be compiled for phones |
| `tools/` | Build tools. Each layer uses only the ones before it: sources, build, package, publish, verify |
| `device-tests/` | Checks that run inside an app, the same ones for every platform |
| `examples/` | Apps that run the device tests |
| `website/` | The website [python-mobile.github.io](https://python-mobile.github.io) |

`Package.swift`, `python-mobile.podspec`, both `gradle.properties` files and the plugin's `versions.properties` are
generated. Edit their templates in `tools/src/python_mobile_tools/publish/templates/` instead. The folder `Specs/`,
which exists from the first release on, holds published files: never change them.

[RELEASING.md](RELEASING.md) explains how a version is published.

## The website

The pages are Markdown files in `website/docs`. With [Node.js](https://nodejs.org) 22 or later:

```bash
cd website
npm ci
npm run dev                               # shows every change at once
npm run build && npm run check-links      # what CI runs
```

`%VERSION%`, `%SERIES%` and `%PYTHON%` in a page become the versions in `versions.toml`, and the page Changelog is
`CHANGELOG.md`. When a change reaches `main`, and after every release, `website.yml` builds the website and publishes it.

The README stays short. What it says about a feature also belongs on the website, in more detail. The pages for React
Native are here too, so a change in python-mobile-react-native that its users notice needs one here.

## How the iOS binary is built

- CPython's own script (`Platforms/Apple`) compiles it, so OpenSSL and the other libraries always match the CPython
  release.
- `MODULE_BUILDTYPE=static` puts all C modules into the one binary. The default would give the app about 70 extra
  frameworks.
- The standard library goes inside `Python.framework`, where Xcode embeds and signs it with the rest.
- It is taken from the installed copy, never from the source folder. Installing removes the text `itms-services`, for
  which Apple rejects apps. The packaging step fails if that text is still there.

## How the Android library is built

- python.org compiles CPython for Android; the tools only arrange its files.
- An APK can load compiled code only from its library folders, so each C module becomes `libpy_<module>.so` there. A
  generated `sitecustomize.py` in Python's zip installs the import hook that finds them. Python runs that file at the
  start of every interpreter, so subinterpreters get the hook too.
- Everything written in Python is one uncompressed zip in the assets. `RuntimeFiles.kt` copies it to the app's storage
  once per version, because Python can't read a file inside an APK.
- `VersionedFolders.kt` makes sure that only complete folders are used, also when Android stops the app in the middle.
  A new folder gets its name after everything is in it. An old one loses its name before it's deleted, which happens
  on a thread of its own after Python has started. A marker in each folder says that it was finished: before version
  0.2.0, an interrupted deletion left folders behind that looked complete.
- The app's packages are unpacked into real files, because many packages open files next to their own code. They are
  split into four zips of about the same work, so that four threads can unpack them. More threads weren't faster. Their
  compiled modules take part in Python's normal search of those folders, so a compiled module wins over a file or folder
  with the same name, as everywhere else.
- `sys.executable` stays empty on Android. That is how Python sees that it runs inside an app and sends `print` to the
  system log.

## How Python learns of the background

`AppEvents.swift` and `AppEvents.kt` call `python_mobile.lifecycle.notify`, which calls the app's functions.

- iOS and Android report the change on the main thread, which must never wait for Python's lock. A second thread calls
  Python, so that a long call on the first one doesn't delay the events either.
- iOS suspends an app within a second after it has left the screen. `performExpiringActivity` makes it wait for the
  functions. Unlike `UIApplication.beginBackgroundTask`, app extensions may use it too.
- Android has no event for the whole app, so `AppEvents.kt` keeps a list of the visible activities. It knows only those
  that became visible after Python's start. `ProcessLifecycleOwner` would know all, but needs another library.
- The Swift tests post iOS's notifications themselves. To see the real ones, and what locking does, use a phone without
  a debugger.

## How parts are left out

A release has each library only once, so an app that leaves something out changes its own copy. `slim_python.py` does
that for Python, and `site_packages.py` for the packages. The Gradle plugin puts the smaller library in place of the one
from Maven Central, with the task `slimPythonLibrary`. An app gets it as a file. Android allows no such file in a
library module, so there the module offers it as a second result besides its AAR, and the app gets both. On iOS, the
frameworks are signed again afterwards, because a signature names every file.

- `.pyc` files move from `__pycache__` to the place of their `.py` file, because Python ignores `__pycache__` if the
  source is missing.
- A package keeps its `.dist-info` as long as anything of it stays. It holds the licence, and other packages ask it for
  the version.
- `pydoc` doesn't count as a developer tool: `xmlrpc.server` imports it, and so does Scrapy.
- On iOS `_remote_debugging` stays, because it's a part of Python's only binary.

## Packages

App developers list packages in `requirements.txt`; the [README](../README.md#add-python-packages) explains how. The code
for both platforms is in `tools/src/python_mobile_tools/sync/`:

- **iOS:** the developer runs `python-mobile sync`. `verify-ios` does it for the example apps.
- **Android:** the Gradle plugin runs `python-mobile android-lock` and `android-package` during the build. It downloads
  [uv](https://docs.astral.sh/uv/) once, in the version that `versions.toml` names, and uv brings Python along. Both
  stay on the computer for all projects.

The plugin is compiled against version 9 of Android's Gradle plugin and also has to work with version 8. Some types
differ between them, so try a change to `PythonMobilePlugin.kt` or to the library's build file with both. Build a
complete APK for that: `preparePythonPackages` alone doesn't notice when an app can't use the library, for example
because the library's `minCompileSdk` is too new.

The plugin refuses Android libraries unless they set `allowLibrary`. python-mobile-react-native needs that: it's a
library that brings Python to the app, so that a React Native developer doesn't have to change any Gradle file.

To try packages on another app before a release, use what you built yourself:

```bash
uv run python-mobile sync ~/path/to/app --wheels "$PWD/build/packages"
```

For an Android app, copy the two `python-mobile.*` lines of `examples/android/gradle.properties` and both
`exclusiveContent` blocks of its `settings.gradle.kts`, with the paths changed.

uv chooses the versions and writes them to `pylock.toml`. For each package the tools then use, in this order:

1. our own build, for the packages in `packages/`;
2. the compiled wheels on PyPI, if they exist for every device type. Only the simulator of Intel Macs may be missing;
3. the wheel without compiled code;
4. a wheel built from the source, if that has no compiled code either.

If nothing fits, they stop and name the package. To add support for one, write a recipe.

A recipe is a `recipe.toml` with the source, the C libraries it needs and settings for
[cibuildwheel](https://cibuildwheel.pypa.io), which does the compiling. Two kinds of files next to it are optional:
`*.patch` changes the source, and `before_build.sh` runs before the package is compiled. Each patch starts with the
reason for it. `packages/c_libraries.sh` has the functions that compile a C library, for every `before_build.sh`.

When PyPI already has a package for one of the two platforms, `platforms = ["android"]` or `["ios"]` at the top of the
recipe makes us compile it only for the other one.

Give a new package a check in `device-tests/package_checks.py` that uses its compiled code, and add it to the
`requirements.txt` of both example apps.

Before anything is packaged, each compiled file is checked: it must be for the right device, run on the oldest
supported system, and need no library that a phone doesn't have. On Android it must also support 16 KB memory pages.

On iOS every compiled module becomes a framework of its own, because the App Store accepts compiled code only as the
main file of one.
