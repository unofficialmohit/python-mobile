---
description: Leave tests, sources and developer tools out of an app with Python, and see how much smaller it gets.
---

# A smaller app

Packages and Python's own library contain a lot that an app never uses: tests, source code, tools for developers. Three
settings leave it out. Without them, everything stays in.

React Native has [the same settings](/react-native/settings#exclude).

## What it saves

Measured with Scrapy and its 47 packages:

| Android (arm64) | Everything | Without tests, sources and developer tools | Smallest |
| --- | --- | --- | --- |
| APK | 64.1 MB | 49.7 MB | 46.4 MB |
| Unpacked on the phone, besides the APK | 84.5 MB | 35.4 MB | 32.1 MB |
| First start after an update | 0.25 s | 0.16 s | 0.15 s |

| iOS (iPhone) | Everything | Without tests, sources and developer tools | Smallest |
| --- | --- | --- | --- |
| Python and packages in the app | 122.6 MB | 72.8 MB | 67.7 MB |
| The same, compressed | 42.6 MB | 28.0 MB | 26.0 MB |

"Smallest" is the [list for Scrapy](/guide/scrapy#make-the-app-smaller). The times are the middle of five updates on a
Galaxy S24. iOS has nothing to unpack, so its first start is like any other.

## Android

```kotlin title="app/build.gradle.kts"
pythonMobile {
    exclude = listOf("**/tests", "**/test")
    sources = false
    developerTools = false
}
```

Then build the app as usual.

## iOS

Give the same settings to the command that creates `PythonPackages`:

```bash
python-mobile sync --exclude '**/tests' --exclude '**/test' --no-sources
```

The quotes are necessary, otherwise your terminal replaces the pattern.

### Python itself

`sync` changes only the packages. Python's own library is inside `Python.xcframework`, which comes with python-mobile.
With CocoaPods, make it smaller in your Podfile:

```ruby title="Podfile"
post_install do |installer|
  python = "#{installer.sandbox.root}/python-mobile/build/ios/artifacts/Python.xcframework"
  system('python-mobile', 'slim-python', python, '--no-sources', '--no-developer-tools', exception: true)
end
```

The Swift Package Manager accepts only the original file, so there Python's library stays complete.

## Leave out parts of packages

`exclude` takes patterns. They are seen from the folder that contains all packages, so write a name the way you import
it, with `/` in place of the dots:

| Pattern | What it leaves out |
| --- | --- |
| `aiohttp` | A whole package |
| `twisted/conch/ssh` | One part of a package |
| `**/tests` | Every folder or file with this name, at any depth |
| `lxml/html/diff*.so` | Files whose name fits. `*` stands for any part of a name |

- **Compiled modules** that match are left out too, as if they had never been there.
- **A package's version and licence** stay as long as any other file of it does, because other packages ask for them.
- **A pattern that matches nothing** gives a warning during the build. It's probably misspelt, or the package changed.
- Only the packages are searched, never your own modules or Python's library.

Small and capital letters count: `**/Tests` doesn't find `tests`.

## Leave out the sources

Python runs compiled files, `.pyc`. The `.py` files next to them are only for reading. Without them:

- Error messages name the file and the line as before, but don't show the text of the line.
- `inspect.getsource` fails. A few packages need it, for example to compile functions while the app runs.

Your own modules in the folder `python` stay as they are.

## Leave out the developer tools

These parts of Python's library go: `pdb`, `profiling`, `unittest`, `_pyrepl`, the help texts in `pydoc_data`, and
`_remote_debugging`. On iOS the last one stays, because it's inside of Python's only binary.

`doctest`, `cProfile`, `asyncio`'s command line tools and Scrapy's command line need them and don't work without.
Crawling does.

:::warning Test your app afterwards
A missing module shows up only when your code imports it. So try everything in your app that uses Python, on a phone.
:::
