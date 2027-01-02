---
description: Messages from python-mobile-react-native, what they mean and what to do.
---

# Troubleshooting

## Build

### `… has changed. Run npx react-native spm update, and then build again.`

Your app uses the Swift Package Manager, and the packages or this library have changed. Run the command, then build.

### `Python modules can't be copied while the build setting "User Script Sandboxing" is on.`

Set **User Script Sandboxing** to **No** in the build settings of your app target.

### `Python for iOS could not be prepared, see the messages above.`

The real reason is further up in the output of `pod install`. Often it is a package that doesn't work on iOS, or no
connection to GitHub.

### `… has an unknown setting` or `The settings are in …`

The [settings](/react-native/settings) have a name that doesn't exist, often a misspelt one, or are in two places at
once. The message names both.

### `… in exclude matches nothing in the Python packages`

This is only a warning. The pattern is misspelt, or a newer version of the package has no such file anymore. Patterns
start at the folder with all packages: `lxml/includes`, not `includes`.

### `… has compiled code, but no version for iPhones` (or `Android`)

Nobody has built this package for phones. Look for another package that does the same and is written only in Python. See
[Which packages work](/react-native/packages#which-packages-work).

### `No versions fit together`

Two packages want different versions of a third one, or a version in `requirements.txt` doesn't fit to one that
python-mobile has compiled. Remove or loosen the `==` in `requirements.txt`.

### Gradle can't download python-mobile

If your network can't reach Maven Central, [use GitHub instead](/react-native/settings#if-your-network-cant-reach-maven-central).

## While the app runs

### `ModuleNotFoundError` for your own module

Build the app again: reloading the JavaScript doesn't bring new Python files. Check also that the file is in the folder
`python` next to `package.json`, or in your [`projectDir`](/react-native/settings#projectdir).

### `Python.start` fails on an old Android phone

The phone has a 32-bit processor, for which Python has no version. The rest of your app works. Catch the error, and hide
what needs Python.

### `ModuleNotFoundError` for a part of a package or of Python

Your settings leave it out. Remove the pattern from [`exclude`](/react-native/settings#exclude), or set
[`developerTools`](/react-native/settings#developertools) to `true` for modules such as `unittest`.

### A call never returns

An earlier call is still running: calls wait for each other. See [Threads](/react-native/calling-python#threads).

### A server refuses connections after the iPhone was locked

iOS has closed its port. Check it when the app comes back, and start the server again: see
[Run a server](/guide/server).

### The library isn't found in Expo Go

Expo Go can't load native libraries. Use a development build.

## Nothing here helps

Open an [issue on GitHub](https://github.com/unofficialmohit/python-mobile-react-native/issues) with the complete
message, your `requirements.txt`, and the versions of this library and of React Native.
