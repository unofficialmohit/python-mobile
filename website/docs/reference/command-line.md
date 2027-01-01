---
description: The command python-mobile, which adds packages from PyPI to an iOS app.
---

# python-mobile command

It adds packages from PyPI to an iOS app. Android apps don't need it, because the
[Gradle plugin](/reference/gradle-plugin) does the same during the build.

## Install

You need a Mac with Xcode, and [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
uv tool install --python 3.15 python-mobile-tools
```

To update it, run `uv tool upgrade python-mobile-tools`.

## `python-mobile sync`

```text
python-mobile sync [--output FOLDER] [--lock-file FILE] [--upgrade] [--ios VERSION] [--verbose] [folder]
```

Creates or updates the folder `PythonPackages` from `requirements.txt`. If nothing changed, it does nothing and needs no
internet.

| | |
| --- | --- |
| `folder` | The folder with `requirements.txt`. By default the current one |
| `--output FOLDER` | Where to create `PythonPackages`. By default next to `requirements.txt` |
| `--lock-file FILE` | Where to keep the exact versions. By default `pylock.toml` in `PythonPackages` |
| `--upgrade` | Choose the newest versions again |
| `--ios VERSION` | The oldest iOS that your app supports, such as `17.0`. Necessary only for packages that need a newer one than 15 |
| `--verbose` | Show every program that runs |

## In a Podfile

```ruby title="Podfile"
system('python-mobile', 'sync', __dir__, exception: true)
```

Every option is a text of its own: `'sync', __dir__, '--ios', '17.0'`.

## What is in the folder

`PythonPackages` is a local package for the Swift Package Manager and for CocoaPods at the same time. It holds the
packages for iPhone and simulator, and `pylock.toml` with the exact versions. See
[Packages from PyPI](/guide/packages#ios) for how to add it to your app.
