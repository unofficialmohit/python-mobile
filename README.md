# python-mobile

Python inside your iOS or Android app, as an ordinary dependency. Add it with Swift Package Manager, CocoaPods or
Gradle, and call Python from Swift or Kotlin. There is no build phase to add. To use packages from
PyPI, list them in a `requirements.txt`.

**Documentation: [python-mobile.github.io](https://python-mobile.github.io)**, also for
[React Native](https://python-mobile.github.io/react-native/).

> **Status:** first versions. Every release passes its tests in the iOS simulator and the Android emulator, with Scrapy
> among them. Tests on real phones are still open, so try your app on one before you publish it. See the
> [plan](docs/PLAN.md).

- CPython 3.15 with its complete standard library: `ssl`, `sqlite3`, `ctypes`, `asyncio` and the rest.
- iOS 15 or later, on devices and on Apple silicon and Intel simulators.
- Android 7 (API 24) or later, on 64-bit devices and emulators (`arm64-v8a`, `x86_64`).
- HTTPS certificates and time zones are included, because phones give Python neither.
- Packages from PyPI, also large ones with compiled code such as Scrapy, lxml and cryptography.

## Install

**Swift Package Manager:** in Xcode choose File > Add Package Dependencies and enter
`https://github.com/unofficialmohit/python-mobile`.

**CocoaPods:** the public CocoaPods index no longer accepts new pods, so this repository is its own index.

```ruby
source 'https://github.com/unofficialmohit/python-mobile.git'
source 'https://cdn.cocoapods.org/'

pod 'python-mobile', '~> 0.2'
```

The pod sets `ENABLE_USER_SCRIPT_SANDBOXING` to `NO` for your app target, because CocoaPods can't copy any framework
into an app while Xcode's script sandbox is on. If your target sets it to `YES` itself, remove that. Swift Package
Manager doesn't need this.

**Gradle:** add the plugin to your app's `build.gradle.kts`. It adds the library too.

```kotlin
plugins {
    id("com.android.application")
    id("io.github.unofficialmohit.python-mobile") version "0.2.0"
}
```

It works with versions 8 and 9 of the Android Gradle plugin; complete apps are tested with 8.13 and 9.5, and with
`compileSdk` 34 to 37.

Python has no 32-bit version for Android. If your app contains other native libraries, limit it to the processors that
Python runs on, with `ndk { abiFilters += listOf("arm64-v8a", "x86_64") }` in `defaultConfig`.

## Add Python packages

List the packages your code imports in a file `requirements.txt`. What those packages need themselves is added for you.

```
scrapy
flask==3.1.3
```

**Which packages work:** all that are written only in Python, which is most of PyPI, and packages with compiled code
that offer it for iOS or Android. python-mobile itself adds these:

`bcrypt`, `brotli`, `cffi`, `cryptography`, `frostwork`, `greenlet`, `lxml`, `msgpack`, `orjson`, `pillow`, `pycares`,
`pydantic-core` (for `pydantic`), `pynacl`, `pyyaml`, `regex`, `rpds-py` and `zope.interface`

`pillow` draws the letters of Arabic, Hindi and similar scripts one by one, without joining them. For any other package
with compiled code, you get a message that names it instead of a broken app.

### Android

Put `requirements.txt` next to your app's `build.gradle.kts`, and build the app as usual. There is nothing to install:
the plugin downloads what it needs, Python included.

The first build writes the exact versions to `pylock.toml` in the same folder. **Commit that file**, so that everybody
builds the same app. Later builds download nothing until you change `requirements.txt`.

| | |
| --- | --- |
| Get newer versions | `./gradlew lockPythonPackages --upgrade`. Without it, versions stay as they are |
| Use a file in another place, for example one for both platforms | `pythonMobile { requirements = file("../requirements.txt") }` |
| Keep the exact versions in another place | `pythonMobile { lockFile = file("../pylock.android.toml") }` |
| A package needs a newer Android than 7 | The message says which. Raise `minSdk` if your app can do without older phones |

### iOS

Put `requirements.txt` next to your Xcode project. You need a Mac with Xcode, and
[uv](https://docs.astral.sh/uv/getting-started/installation/), a small tool that runs Python programs. Install the
command once:

```bash
uv tool install --python 3.15 python-mobile-tools
```

uv downloads Python 3.15 itself if your Mac doesn't have it.

1. **Run it in the folder with `requirements.txt`:**

   ```bash
   python-mobile sync
   ```

   It downloads the packages, prepares them for iPhone and simulator, and puts them into a new folder
   `PythonPackages`. The first run for Scrapy, with its 47 other packages, took about a minute.

2. **Add that folder to your app**, only the first time:
   - **Swift Package Manager:** in Xcode choose File > Add Package Dependencies > Add Local, select `PythonPackages`,
     and add its product `PythonPackages` to your app target.
   - **CocoaPods:** add `pod 'PythonPackages', :path => 'PythonPackages'` to your Podfile, and run `pod install`.

3. **Commit the folder** with your project. Then your team and your build server need neither uv nor this command.

Now `import scrapy` works in your Python code. Run `python-mobile sync` again only after you change `requirements.txt`.

**With CocoaPods, `pod install` can do it for you.** Add this line to your Podfile, above the first `target`:

```ruby
system('python-mobile', 'sync', __dir__, exception: true)
```

From then on, `pod install` also updates the packages after a change in `requirements.txt`. If nothing changed, the line
does nothing and needs no internet. Everybody who runs `pod install` then needs uv and the command.

| | |
| --- | --- |
| Get newer versions | `python-mobile sync --upgrade`. Without it, versions stay as they are |
| Keep the folder or the exact versions in another place | `python-mobile sync --output generated --lock-file pylock.ios.toml` creates `generated/PythonPackages` |
| Your app needs a newer iOS than 15 | `python-mobile sync --ios 17.0`. Some packages, such as numpy, need this. In a Podfile: `'sync', __dir__, '--ios', '17.0'` |
| Keep the folder out of Git | Scrapy's takes about 185 MB on disk. You can commit only `PythonPackages/pylock.toml`, which holds the exact versions: put the lines `PythonPackages/*` and `!PythonPackages/pylock.toml` into a `.gitignore` next to it. Then everybody runs `python-mobile sync` once after cloning, or just `pod install` with the line above |
| `pod install` says `No such file or directory - python-mobile` | The command isn't installed on this computer. Install it as described above, and run `uv tool update-shell` if your terminal can't find it either |

### Make the app smaller

Packages and Python's own library contain a lot that an app never uses. Three settings leave it out. Without them,
everything stays in.

```kotlin
pythonMobile {
    exclude = listOf("**/tests", "**/test", "twisted/conch/ssh")
    sources = false
    developerTools = false
}
```

| Setting | On iOS | What it leaves out |
| --- | --- | --- |
| `exclude` | `python-mobile sync --exclude '**/tests'`, once for each pattern | Files and folders of the packages. `*` stands for any part of a name, `**` for any folders. Compiled modules that match go too, and a pattern that matches nothing gives a warning |
| `sources = false` | `python-mobile sync --no-sources` | The `.py` files. Python runs the compiled `.pyc` files next to them anyway. Error messages then name file and line, but don't show the line itself |
| `developerTools = false` | [`python-mobile slim-python`](https://python-mobile.github.io/reference/command-line) | `pdb`, `profiling`, `unittest`, `_pyrepl`, `pydoc_data` and `_remote_debugging`. `doctest`, `cProfile` and Scrapy's command line need them |

This is what it saves with Scrapy and its 47 packages. "Smallest" also leaves out the parts of Twisted and lxml that
crawling doesn't need; the [Scrapy guide](https://python-mobile.github.io/guide/scrapy) has that list.

| Android (arm64) | Everything | Without tests, sources and developer tools | Smallest |
| --- | --- | --- | --- |
| APK | 64.1 MB | 49.7 MB | 46.4 MB |
| Unpacked on the phone, besides the APK | 84.5 MB | 35.4 MB | 32.1 MB |
| First start after an update | 0.25 s | 0.16 s | 0.15 s |

| iOS (iPhone) | Everything | Without tests, sources and developer tools | Smallest |
| --- | --- | --- | --- |
| Python and packages in the app | 122.6 MB | 72.8 MB | 67.7 MB |
| The same, compressed | 42.6 MB | 28.0 MB | 26.0 MB |

**Test your app after you leave something out.** A module that is missing shows up only when your code imports it.

## Use

Put your modules in a folder named `python`:

- **iOS:** add the folder to the app target. In Xcode, choose "Create folder references" so that it stays a folder.
- **Android:** `src/main/assets/python`, or any other folder with `pythonMobile { modules.from("../python") }`. Android
  leaves out folders whose name starts with `_`, so avoid those. For network access, declare the
  `android.permission.INTERNET` permission in your manifest. The library itself adds only `ACCESS_NETWORK_STATE`, which
  some packages need to find the DNS servers. Android doesn't ask the user about either.

```python
# python/greetings.py
def greet(name, excited=False):
    return {"text": f"Hello {name}" + ("!" if excited else ""), "length": len(name)}
```

```swift
import PythonMobile

try await Python.shared.start()
let result = try await Python.shared.call("greetings", "greet", "Ada", keywords: ["excited": true])
print(result["text"]?.stringValue ?? "")  // Hello Ada!
```

```kotlin
import io.github.unofficialmohit.pythonmobile.Python

Python.start(context)
val result = Python.call("greetings", "greet", "Ada", keywords = mapOf("excited" to true))
println(result["text"]?.stringValue) // Hello Ada!
```

- **Values:** text, numbers, booleans, bytes, lists, dictionaries with text keys, and `nil` or `null` convert both ways.
- **Errors:** a Python exception becomes `PythonError.exception` in Swift and `PythonException.Raised` in Kotlin, with
  its type, message and traceback.
- **Threads:** calls run one after another on one background thread, so they never block your interface. Start a
  [server](#run-a-server) or another endless task in a `threading.Thread` from Python; otherwise later calls wait for
  it.
- **Output:** `print` goes to the system log. On iOS, `PythonConfiguration(output: .standardOutput)` changes that.
- **First start on Android:** Python's library and your packages are copied out of the APK once after every install or
  update. With Scrapy and its 47 packages that took 0.25 seconds on a Galaxy S24, and 0.15 in a
  [smaller app](#make-the-app-smaller). Later starts took 0.06. Emulators and older phones need longer.

### Crawling

An app starts Python once, so run spiders in a way that works more than once. That is `AsyncCrawlerRunner` with
`TWISTED_REACTOR_ENABLED` off; `CrawlerProcess` works only for one crawl per app start.

```python
# python/shop.py
import asyncio

import scrapy
from scrapy.crawler import AsyncCrawlerRunner


SETTINGS = {
    "TWISTED_REACTOR_ENABLED": False,
    "REMOTE_CONTROL_ENABLED": False,  # a local server for developer tools, which an app doesn't need
}


class BookSpider(scrapy.Spider):
    name = "books"
    start_urls = ["https://books.toscrape.com/"]

    def __init__(self, found, **kwargs):
        super().__init__(**kwargs)
        self.found = found

    def parse(self, response):
        self.found += response.css("h3 a::attr(title)").getall()


def titles():
    async def crawl():
        found = []
        await AsyncCrawlerRunner(SETTINGS).crawl(BookSpider, found=found)
        return found

    return asyncio.run(crawl())
```

```swift
let titles = try await Python.shared.call("shop", "titles").arrayValue
```

### Run a server

Start it in a thread, so that other calls don't wait for it. On an iPhone it also needs a check: if the phone is locked
while your app is in the background, iOS closes the server's port, and the server doesn't notice. So connect to the port
whenever the app comes back. If that fails, start a new server with the same address and handler:

```python
# python/server.py
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from python_mobile.lifecycle import on_resume

server = None


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Hello from Python")


def start(port=8000):
    if server is None:
        serve(("127.0.0.1", port), Handler)


def serve(address, handler):
    global server
    server = ThreadingHTTPServer(address, handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()


@on_resume
def restart_if_closed():
    if server is None:
        return
    try:
        socket.create_connection(server.server_address, timeout=2).close()
    except OSError:
        server.shutdown()
        server.server_close()
        serve(server.server_address, server.RequestHandlerClass)
```

```swift
try await Python.shared.call("server", "start")
```

`on_resume` and `on_pause` call any function without arguments when the app comes back or goes to the background, on iOS
and Android. The functions run one after another on a thread of their own, so they never block your interface, and don't
wait for a call that is still running. An error in one goes to the system log and doesn't stop the others.
[The website](https://python-mobile.github.io/guide/server) has more about both.

**To test it,** open the app from the home screen, lock the phone for a minute, unlock it and open the app again. The
server must answer. Don't start the app from Xcode for this: while its debugger is attached, iOS keeps the app running.

## What a phone doesn't allow

iOS apps can't start other programs, so `subprocess` and `multiprocessing` fail there. Android restricts them. There is
no `tkinter`, and packages can't be installed while the app runs.

## Versions

A new CPython patch release raises the minor version. A new CPython series such as 3.16 raises the major version,
because compiled packages have to be rebuilt for it. Released files never change, so an app stays on the version it
uses until you update it. The [changelog](CHANGELOG.md) says which Python each version contains.

## Contributing

See [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md). The code is under the [MIT licence](LICENSE); what the binaries contain
is listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
