# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). A new CPython patch release raises the
minor version, a new CPython series (3.16) the major version.

## [Unreleased]

## [0.3.0] - 2027-01-02

### Added

- Python code learns when the app goes to the background and when it comes back, on iOS and Android: `on_pause` and
  `on_resume` in the new module `python_mobile.lifecycle` call any function then. The functions run on a thread of their
  own, so they don't block the interface. On an iPhone, a server needs this: iOS closes its port when the phone is
  locked. See [Run a server](https://python-mobile.github.io/guide/server).

### Fixed

- With `sources = false` or `developerTools = false` in a library module, as in React Native apps, Gradle built no AAR
  of that module: "Direct local .aar file dependencies are not supported when building an AAR".
  `./gradlew assembleRelease` for a whole project failed because of it. Building only the app worked.

## [0.2.0] - 2027-01-01

### Added

- Three settings make an app smaller. Without them, everything stays in as before. With Scrapy, an app takes about 40 %
  less on a phone.
  - `exclude` leaves out files and folders of the packages by patterns such as `**/tests`, their compiled modules
    included. A pattern that matches nothing gives a warning.
  - `sources = false` leaves out the `.py` files and keeps the compiled ones, which are all that Python needs.
  - `developerTools = false` leaves out the parts of Python's library for developers, such as `pdb` and `unittest`.
- `python-mobile sync` has the options `--exclude` and `--no-sources` for the packages of an iOS app.
- `python-mobile slim-python` leaves the sources and the developer tools out of `Python.xcframework` and out of the
  Android library.

### Changed

- The first start after an install or update is about twice as fast on Android. With Scrapy it took 0.25 seconds
  instead of 0.5 on a Galaxy S24, because several threads unpack the packages at the same time.

### Fixed

- On Android, an app could fail with `ModuleNotFoundError` at every start, until it was updated or its data was
  deleted. It happened when Android stopped the app while it deleted the files of an older version, and a later update
  came with exactly these files again. Now a folder gets another name before it's deleted, every start removes what an
  interrupted one left behind, and only folders that were finished are used.

## [0.1.1] - 2027-01-01

### Added

- The release on GitHub also has the Android library and its Gradle plugin, for React Native apps that can't get them
  from Maven Central.
- The Gradle plugin has settings for the lock file (`lockFile`), the processor types (`abis`) and folders with Python
  modules outside of `src/main/assets/python` (`modules`). With `allowLibrary`, an Android library can use it.
- `python-mobile sync` has the options `--output` and `--lock-file`, to keep `PythonPackages` and the exact versions in
  other folders.
- `release.json` on the page of each release describes it for programs: its versions, addresses and hashes.

### Fixed

- The Gradle plugin works with JDK 17, which Android and React Native apps build with. Its file on Maven Central said
  it needed Java 21, so Gradle on JDK 17 refused it.

## [0.1.0] - 2026-12-30

### Added

- iOS library with CPython 3.15.3, for Swift Package Manager and CocoaPods. Needs iOS 15 and no build scripts.
- Swift API: `Python.shared.start`, `call` and `run`.
- Android library with CPython 3.15.3. Needs Android 7 (API 24).
- Kotlin API: `Python.start`, `call` and `run`.
- `python-mobile sync`, which adds the packages of a `requirements.txt` to an iOS app, for SPM and CocoaPods.
  It does nothing if the packages are up to date, so a line in a Podfile can run it at every `pod install`.
- Gradle plugin that adds the packages of a `requirements.txt` to an Android app during its build.
- Our own iOS and Android builds of bcrypt, brotli, cffi, cryptography, frostwork, greenlet, lxml, msgpack, orjson,
  pycares, pydantic-core, PyNaCl, PyYAML, regex and zope.interface, of Pillow for Android, and of rpds-py for iOS.
