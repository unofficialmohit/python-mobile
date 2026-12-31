# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). A new CPython patch release raises the
minor version, a new CPython series (3.16) the major version.

## [Unreleased]

### Added

- The release on GitHub also has the Android library, for React Native apps that can't get it from Maven Central.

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
