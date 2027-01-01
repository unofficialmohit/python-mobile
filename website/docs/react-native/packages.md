---
description: Add packages from PyPI to a React Native app.
---

# Packages from PyPI

List them in `python/requirements.txt`. What they need themselves is added for you.

```text title="python/requirements.txt"
requests
pyyaml==6.0.5
```

- **Android:** build the app.
- **iOS:** run `npx pod-install` after every change of the file, or `npx react-native spm update` with the
  [Swift Package Manager](/react-native/swift-package-manager). This needs Xcode.

## Exact versions

The first build writes the exact versions to `python/pylock.android.toml` and `python/pylock.ios.toml`.

:::tip Commit both files
Then everybody builds the same app.
:::

To get newer versions, delete them.

## Which packages work

All packages that are written only in Python, and many with compiled code, such as `pydantic`, `lxml` and
`cryptography`. See the list of [compiled packages](/reference/compiled-packages). A package that doesn't work stops the
build with a message that names it.

Some packages, such as numpy, need a newer iOS than your app. The build says which. Then set
[`ios.minimumVersion`](/react-native/settings#iosminimumversion).

For Scrapy, see [Crawling with Scrapy](/guide/scrapy).

## Leave out what you don't need

Packages bring tests and other parts that an app never uses. The settings
[`exclude`, `sources` and `developerTools`](/react-native/settings#exclude) leave them out. With Scrapy, an app takes
about 40 % less on the phone.
