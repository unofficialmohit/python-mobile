---
description: Settings of python-mobile-react-native, and where its downloads come from.
---

# Settings and downloads

## Settings

All are optional. Put them into a file next to your app's `package.json`. Your editor then completes them, and marks
mistakes:

```ts title="python-mobile.config.ts"
import { defineConfig } from 'python-mobile-react-native/config';

export default defineConfig({
  projectDir: 'python',
  exclude: ['**/tests', 'twisted/conch/ssh'],
  sources: false,
  developerTools: false,
  ios: { minimumVersion: '17.0' },
});
```

They take effect when you build the app again for Android, and with `npx pod-install` for iOS, or
`npx react-native spm update` with the [Swift Package Manager](/react-native/swift-package-manager).

### Without TypeScript

`python-mobile.config.ts` needs Node.js 22.18 or later. There are two other ways:

- **In JavaScript:** `python-mobile.config.js`, with the same content.
- **Without a file:** in the app's `package.json`, under `python-mobile`.

```json title="package.json"
{
  "python-mobile": {
    "exclude": ["**/tests"],
    "sources": false
  }
}
```

Use only one of them. The build stops if it finds settings in two places, or one that it doesn't know.

### `projectDir`

The folder with your Python code. By default `python`.

### `exclude`

Files and folders of the Python packages that the app doesn't need:

| Pattern | What it leaves out |
| --- | --- |
| `aiohttp` | A whole package |
| `twisted/conch/ssh` | One part of a package |
| `**/tests` | Every folder or file with this name, at any depth |
| `lxml/html/diff*.so` | Files whose name fits. `*` stands for any part of a name |

Compiled modules that match are left out too. A pattern that matches nothing gives a warning during the build. See
[Leave out parts of packages](/guide/app-size#leave-out-parts-of-packages) for the details, and
[Crawling with Scrapy](/guide/scrapy#make-the-app-smaller) for a complete list.

### `sources`

`false` leaves out the `.py` files of Python's library and of the packages, and keeps the compiled `.pyc` files that
Python runs. By default `true`. Error messages then name the file and the line, but don't show the text of the line.

### `developerTools`

`false` leaves out the parts of Python's library for developers, such as `pdb`, `profiling` and `unittest`. By default
`true`. `doctest`, `cProfile` and Scrapy's command line need them.

[A smaller app](/guide/app-size) shows how much these three settings save.

### `ios.minimumVersion`

For packages that need a newer iOS, such as numpy. The build says which. Your app then has to need it too.

## Where the files come from

| | First | If that fails |
| --- | --- | --- |
| Android | Maven Central | the release on GitHub |
| iOS | the release on GitHub | |

The library names the exact version of python-mobile, and the checksums of the files for iOS. One that doesn't match is
refused.

### If your network can't reach Maven Central

On Android, Gradle asks GitHub only if Maven Central doesn't have the version. If your network can't reach Maven Central
at all, use GitHub from the start:

```properties title="android/gradle.properties"
pythonMobile.source=github
```

This works for versions of python-mobile after 0.1.0.
