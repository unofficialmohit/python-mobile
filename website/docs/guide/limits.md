---
description: What Python can't do inside an iOS or Android app.
---

# Limits of a phone

Python itself is complete, but iOS and Android don't let an app do everything that a program on a computer may do.

| | iOS | Android |
| --- | --- | --- |
| `subprocess`, `multiprocessing` | fail: an app can't start other programs | restricted by the system |
| `tkinter` | doesn't exist | doesn't exist |
| Installing packages while the app runs | not possible | not possible |
| A server while the phone is locked | iOS closes its port: [start it again](/guide/server) | keeps its port |
| 32-bit processors | no such iPhone runs iOS 15 | not supported, Python has no version for them |

## In place of these

- **More than one task at a time:** use `threading` or `asyncio` in place of `multiprocessing`.
- **A user interface:** build it in SwiftUI, Jetpack Compose or React Native, and call Python for the work behind it.
- **Packages:** list them in `requirements.txt` before you build the app. See [Packages from PyPI](/guide/packages).
- **New Python code without an update of the app:** `modulePaths` accepts any folder with modules. Check first what the
  App Store and Google Play allow for downloaded code.

## One Python per app

A process holds one interpreter. It starts once, can't be restarted, and keeps its first configuration. If the start
fails, it fails the same way until the app itself starts again.
