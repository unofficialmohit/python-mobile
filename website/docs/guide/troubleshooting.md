---
description: Messages from python-mobile, what they mean and what to do.
---

# Troubleshooting

## Packages

### `… has compiled code, but no version for iPhones` (or `Android`)

Neither PyPI nor python-mobile has a build of this package for phones. Look for another package that does the same and
is written only in Python, or write a recipe for it: the
[development guide](https://github.com/unofficialmohit/python-mobile/blob/main/docs/DEVELOPMENT.md#packages) explains
how.

### `… needs iOS 17.0. If your app does too, add --ios 17.0.`

The package works only on newer systems than your app supports. If your app can do without the older ones, raise its
deployment target and run `python-mobile sync --ios 17.0`.

### `… needs Android API level 26. If your app does too, set minSdk to 26.`

The same for Android: raise `minSdk` in your app's `build.gradle.kts`.

### `No versions fit together`

Two packages want different versions of a third one, or a version in `requirements.txt` doesn't fit to one that
python-mobile has compiled. It has each compiled package in one version, which the message lists. Remove or loosen the
`==` in `requirements.txt`.

### `packages from a … aren't supported, only those from a package index`

`requirements.txt` names a folder, a Git repository or an address. Only packages from an index such as PyPI work. Put
your own code into the folder [`python`](/guide/python-code) instead.

### `… in exclude matches nothing in the Python packages`

This is only a warning. The pattern is misspelt, or a newer version of the package has no such file anymore. Patterns
start at the folder with all packages: `lxml/includes`, not `includes`.

### `ModuleNotFoundError` for a part of a package or of Python

Your settings [leave it out](/guide/app-size). Remove the pattern from `exclude`, or keep the developer tools for modules
such as `unittest`.

## iOS

### `No such file or directory - python-mobile`

`pod install` can't find the command. Install it with `uv tool install --python 3.15 python-mobile-tools`. If your
terminal doesn't find it either, run `uv tool update-shell` and open a new terminal.

### `PythonPackages isn't from python-mobile: move or rename it first.`

A folder with this name exists already, and the command doesn't overwrite what it didn't create.

### CocoaPods can't copy a framework

The message mentions the sandbox. Your app target sets `ENABLE_USER_SCRIPT_SANDBOXING` to `YES`: remove that. See
[Install on iOS](/guide/ios#add-the-library).

### `ModuleNotFoundError` for your own module

The folder `python` isn't in the app, or Xcode added its files as a group. Remove the reference, add the folder again,
and choose **Create folder references**.

### A server refuses connections after the phone was locked

iOS has closed its port. Check it when the app comes back, and start the server again: see
[Run a server](/guide/server).

## Android

### `Apply python-mobile's plugin to the app, not to a library`

The plugin belongs into the module with `com.android.application`. If you write a library that brings Python to other
apps, see [`allowLibrary`](/reference/gradle-plugin#allowlibrary).

### `Python runs on arm64-v8a, x86_64, but this app is only for other processors.`

Your `abiFilters` contain only 32-bit processors. Add `arm64-v8a`, and `x86_64` for emulators.

### The app works on an emulator but not on an old phone

The phone has a 32-bit processor, for which Python has no version. See
[Limit the processors](/guide/android#limit-the-processors).

### A module or file is missing

Android leaves out folders whose name starts with `_`. Rename the folder.

### No internet in Python

Declare the [internet permission](/guide/android#internet-access) in your manifest.

## Calls

### `Python has not been started`

Call `start` before the first `call` or `run`. Calling it more than once is fine.

### A call never returns

An earlier call is still running: calls wait for each other. See [Threads](/guide/calling-python#threads).

### `The Python result can't be converted`

The function returned something without a counterpart, such as a `datetime` or an object of your own class. Convert it
in Python first. Keys of dictionaries must be text.

## Nothing here helps

Open an [issue on GitHub](https://github.com/unofficialmohit/python-mobile/issues) with the complete message, your
`requirements.txt`, and the versions of python-mobile and of Xcode or the Android Gradle plugin.
