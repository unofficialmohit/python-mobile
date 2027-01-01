---
description: Settings of python-mobile-react-native, and where its downloads come from.
---

# Settings and downloads

## Settings

All are optional, and belong into the app's `package.json`:

```json title="package.json"
{
  "python-mobile": {
    "projectDir": "python",
    "ios": { "minimumVersion": "17.0" }
  }
}
```

### `projectDir`

The folder with your Python code. By default `python`.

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
