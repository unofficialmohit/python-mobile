---
description: How python-mobile counts its versions, and how to update.
---

# Versions and updates

The newest version is **%VERSION%**, with CPython %PYTHON%. The [changelog](/changelog) lists what each one brought.

## What a number means

| Change | Example |
| --- | --- |
| A fix, or newer packages | the last number |
| A new patch version of CPython | the middle number |
| A new series of CPython, such as 3.16 | the first number, because compiled packages have to be rebuilt |

Released files never change, so an app stays on the version it uses until you update it.

## Update an iOS app

- **Swift Package Manager:** in Xcode, choose **File > Packages > Update to Latest Package Versions**.
- **CocoaPods:** run `pod repo update`, and then `pod update python-mobile`.

If your app uses packages, update the command too, and run it again:

```bash
uv tool upgrade python-mobile-tools
python-mobile sync
```

## Update an Android app

Raise the version of the plugin. It brings the library in the same version.

```kotlin title="app/build.gradle.kts"
id("io.github.unofficialmohit.python-mobile") version "%VERSION%"
```

## Where the files come from

| Place | What |
| --- | --- |
| [Releases on GitHub](https://github.com/unofficialmohit/python-mobile/releases) | Python for iOS, and our compiled packages |
| [Maven Central](https://central.sonatype.com/artifact/io.github.unofficialmohit/python-mobile) | The Android library and its Gradle plugin |
| [PyPI](https://pypi.org/project/python-mobile-tools/) | The command `python-mobile` |
| [npm](https://www.npmjs.com/package/python-mobile-react-native) | The library for React Native |

GitHub builds every release, and publishes it only after all tests have passed.

## Licence

python-mobile is under the [MIT licence](https://github.com/unofficialmohit/python-mobile/blob/main/LICENSE). What the
binaries contain is listed in its
[notices](https://github.com/unofficialmohit/python-mobile/blob/main/THIRD_PARTY_NOTICES.md).
