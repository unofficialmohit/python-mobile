# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). A new CPython patch release raises the
minor version, a new CPython series (3.16) the major version.

## [Unreleased]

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
