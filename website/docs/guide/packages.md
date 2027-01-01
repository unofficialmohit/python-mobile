---
description: Add packages from PyPI to an iOS or Android app with a requirements.txt.
---

# Packages from PyPI

List the packages that your code imports in a file `requirements.txt`. What those packages need themselves is added for
you.

```text title="requirements.txt"
scrapy
flask==3.1.3
```

## Which packages work

- **All that are written only in Python.** That is most of PyPI.
- **Packages with compiled code that offer it for iOS or Android** on PyPI.
- **The ones that python-mobile compiles itself,** such as `cryptography`, `lxml`, `pillow` and `pydantic-core`. See
  the [complete list](/reference/compiled-packages).

For any other package with compiled code, you get a message that names it instead of a broken app.

## Android

Put `requirements.txt` next to your app's `build.gradle.kts`, and build the app as usual. There is nothing to install:
the plugin downloads what it needs, Python included.

The first build writes the exact versions to `pylock.toml` in the same folder.

:::tip Commit `pylock.toml`
Then everybody builds the same app. Later builds download nothing until you change `requirements.txt`.
:::

| You want to | Do this |
| --- | --- |
| Get newer versions | `./gradlew lockPythonPackages --upgrade`. Without it, versions stay as they are |
| Use a file in another place, for example one for both platforms | `pythonMobile { requirements = file("../requirements.txt") }` |
| Keep the exact versions in another place | `pythonMobile { lockFile = file("../pylock.android.toml") }` |
| Use a package that needs a newer Android than 7 | The message says which. Raise `minSdk` if your app can do without older phones |

## iOS

You need a Mac with Xcode, and [uv](https://docs.astral.sh/uv/getting-started/installation/), a small tool that runs
Python programs. Install the command once:

```bash
uv tool install --python 3.15 python-mobile-tools
```

uv downloads Python 3.15 itself if your Mac doesn't have it.

### 1. Run it

Put `requirements.txt` next to your Xcode project, and run this in the same folder:

```bash
python-mobile sync
```

It downloads the packages, prepares them for iPhone and simulator, and puts them into a new folder `PythonPackages`.
The first run for Scrapy, with its 47 other packages, took about a minute.

### 2. Add the folder to your app

This is necessary only the first time.

- **Swift Package Manager:** in Xcode, choose **File > Add Package Dependencies > Add Local**, select `PythonPackages`,
  and add its product `PythonPackages` to your app target.
- **CocoaPods:** add `pod 'PythonPackages', :path => 'PythonPackages'` to your Podfile, and run `pod install`.

### 3. Commit the folder

Then your team and your build server need neither uv nor this command. Run `python-mobile sync` again only after you
change `requirements.txt`.

### Let `pod install` do it

With CocoaPods, add this line to your Podfile, above the first `target`:

```ruby title="Podfile"
system('python-mobile', 'sync', __dir__, exception: true)
```

From then on, `pod install` also updates the packages after a change in `requirements.txt`. If nothing changed, the
line does nothing and needs no internet. Everybody who runs `pod install` then needs uv and the command.

### More options

| You want to | Do this |
| --- | --- |
| Get newer versions | `python-mobile sync --upgrade`. Without it, versions stay as they are |
| Keep the folder or the exact versions in another place | `python-mobile sync --output generated --lock-file pylock.ios.toml` creates `generated/PythonPackages` |
| Use a package that needs a newer iOS than 15, such as numpy | `python-mobile sync --ios 17.0`. In a Podfile: `'sync', __dir__, '--ios', '17.0'` |

All options are in the [command's reference](/reference/command-line).

To leave out what your app doesn't need, such as tests, see [A smaller app](/guide/app-size).

### Keep the folder out of Git

Scrapy's `PythonPackages` takes about 185 MB on disk. You can commit only the exact versions. Put this into a
`.gitignore` next to the folder:

```text title=".gitignore"
PythonPackages/*
!PythonPackages/pylock.toml
```

Then everybody runs `python-mobile sync` once after cloning, or just `pod install` with the line above.

## One list for both platforms

Keep one `requirements.txt` above both projects. Point Gradle to it with `requirements`, and run
`python-mobile sync` in its folder, with `--output` for the place where your Xcode project expects `PythonPackages`.

The exact versions stay apart, one file for each platform, because a package can offer different versions for iOS and
Android.
