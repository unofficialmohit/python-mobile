---
description: The command python-mobile, which adds packages from PyPI to an iOS app.
---

# python-mobile command

It adds packages from PyPI to an iOS app, and can make Python itself smaller. Android apps don't need it, because the
[Gradle plugin](/reference/gradle-plugin) does the same during the build.

## Install

You need a Mac with Xcode, and [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
uv tool install --python 3.15 python-mobile-tools
```

To update it, run `uv tool upgrade python-mobile-tools`.

## `python-mobile sync`

```text
python-mobile sync [--output FOLDER] [--lock-file FILE] [--upgrade] [--ios VERSION]
                   [--exclude PATTERN]... [--no-sources] [--verbose] [folder]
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
| `--exclude PATTERN` | Leave out files or folders of the packages, such as `'**/tests'`. Repeat it for more patterns. See [A smaller app](/guide/app-size#leave-out-parts-of-packages) |
| `--no-sources` | Only the compiled files, without the `.py` files |
| `--verbose` | Show every program that runs |

Give the same options every time. Without `--exclude`, for example, the next `sync` adds everything again.

## `python-mobile slim-python`

```text
python-mobile slim-python [--output PATH] [--no-sources] [--no-developer-tools] [--verbose] library
```

Leaves parts out of Python itself. [A smaller app](/guide/app-size#python-itself) shows how to use it with CocoaPods.

| | |
| --- | --- |
| `library` | `Python.xcframework`, or the `.aar` file of python-mobile for Android |
| `--output PATH` | Where to put the result. By default it replaces `library` |
| `--no-sources` | Only the compiled files, without the `.py` files |
| `--no-developer-tools` | Without the parts for developers, such as `pdb` and `unittest` |

It signs the frameworks again, without a certificate. Xcode replaces that signature with yours when it builds the app.

## In a Podfile

```ruby title="Podfile"
system('python-mobile', 'sync', __dir__, exception: true)
```

Every option is a text of its own: `'sync', __dir__, '--ios', '17.0'`.

## What is in the folder

`PythonPackages` is a local package for the Swift Package Manager and for CocoaPods at the same time. It holds the
packages for iPhone and simulator, and `pylock.toml` with the exact versions. See
[Packages from PyPI](/guide/packages#ios) for how to add it to your app.
