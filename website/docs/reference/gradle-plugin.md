---
description: Settings and tasks of python-mobile's Gradle plugin for Android.
---

# Gradle plugin

```kotlin title="app/build.gradle.kts"
plugins {
    id("com.android.application")
    id("io.github.unofficialmohit.python-mobile") version "%VERSION%"
}
```

The plugin adds the library in the same version, and the packages from your `requirements.txt`. It works with
versions 8 and 9 of the Android Gradle plugin.

## Settings

All are optional:

```kotlin title="app/build.gradle.kts"
pythonMobile {
    requirements = file("../requirements.txt")
    lockFile = file("../pylock.android.toml")
    abis = setOf("arm64-v8a", "x86_64")
    modules.from("../python")
    exclude = listOf("**/tests")
    sources = false
    developerTools = false
}
```

### `requirements`

The list of Python packages. By default `requirements.txt` next to the app's build file, if there is one.

### `lockFile`

Where the exact versions of the packages are kept. By default `pylock.toml` next to `requirements`.

### `abis`

The processor types to add packages for: `arm64-v8a`, `x86_64` or both. With an empty set, the app gets none. By
default the ones that the app is limited to with `abiFilters`, otherwise both.

### `modules`

The app's own Python modules, if they aren't in `src/main/assets/python`: folders, whose contents are copied into the
app, and single files.

### `exclude`

Files and folders of the packages to leave out, as patterns such as `**/tests`, `twisted/conch/ssh` or
`lxml/html/diff*.so`. By default none. See [A smaller app](/guide/app-size#leave-out-parts-of-packages).

### `sources`

With `false`, the app gets only the compiled files of Python's library and of the packages, without the `.py` files. By
default `true`. See [Leave out the sources](/guide/app-size#leave-out-the-sources).

### `developerTools`

With `false`, the parts of Python's library for developers are left out, such as `pdb` and `unittest`. By default
`true`. See [Leave out the developer tools](/guide/app-size#leave-out-the-developer-tools).

### `allowLibrary`

Lets an Android library use this plugin, which is otherwise refused. It is for a library that brings Python to apps
which don't use this plugin themselves.

:::warning One module per app
Only one module of an app can use the plugin, because two with different versions of the same package couldn't work
together.
:::

## Tasks

The build runs them by itself when they are needed.

| Task | What it does |
| --- | --- |
| `lockPythonPackages` | Chooses the exact versions of the packages and writes them to the lock file. With `--upgrade`, it chooses the newest versions again |
| `preparePythonPackages` | Downloads the packages and arranges them for the APK |
| `copyPythonModules` | Copies the folders from `modules` into the app |
| `slimPythonLibrary` | Creates a smaller copy of python-mobile's library. Exists only with `sources = false` or `developerTools = false` |

## What it downloads

The plugin downloads [uv](https://docs.astral.sh/uv/) once, and uv brings Python along. Both stay on the computer for
all projects, in `caches/python-mobile` of Gradle's home folder. Nothing has to be installed before.
