# python-mobile: implementation plan

Status: phases 0 to 3 were approved on 2026-12-29 and are built. Section 10 says what is left in them.
Phase 4 was finished on 2026-12-30. Phase 5 is being built, and nothing is published yet. Phase 6 has not started.

`python-mobile` puts a full CPython inside iOS and Android apps. An app adds one dependency (Swift Package Manager,
CocoaPods or Gradle) and calls Python. There are no Xcode script phases of ours, no project-patching scripts and no
build settings to change by hand.

## 1. What app developers will write

```swift
// iOS, Swift Package Manager: add https://github.com/unofficialmohit/python-mobile, then
import PythonMobile
try await Python.shared.start()
let title = try await Python.shared.call("my_scraper", "fetch_title", "https://example.com")
```

```ruby
# iOS, CocoaPods
source 'https://github.com/unofficialmohit/python-mobile.git'
pod 'python-mobile', '~> 1.0'
```

```kotlin
// Android
implementation("io.github.unofficialmohit:python-mobile:1.0.0")

Python.start(context)
val title = Python.call("my_scraper", "fetch_title", "https://example.com")
```

Both APIs exist now; the [README](../README.md) shows them.

## 2. What was tested before writing this plan

Prototypes were built with CPython 3.15.3 on this Mac and run on an iOS 27.3 simulator and an Android 16 emulator
with 16 KB memory pages.

| Question | Result |
| --- | --- |
| Can iOS ship Python with no script phase? | Yes. All 89 C modules compile into one `Python.framework`, and the standard library sits inside it |
| Does it work through both SPM and CocoaPods? | Yes. 13 of 13 checks passed in each. Interpreter start took 45 to 55 ms |
| Can iOS load normal compiled packages? | Yes. numpy, cffi and markupsafe wheels from PyPI, repackaged as frameworks |
| Can Android use the official python.org build as it is? | Yes. C modules load straight from the APK, with no native code unpacked |
| Can a package with no mobile build be ported? | Yes. `frostwork` (Rust, required by current Scrapy) runs on both. It also compiled for a real iPhone |
| Can CocoaPods work now that its public index is closed? | Yes, with a `Specs/` folder in this same repository. Version ranges and old versions both resolve |

**Corrected later:** the CocoaPods prototype passed with Xcode's script sandbox on, but only because it was built in
`/private/tmp`, where that sandbox allows everything. In a normal build folder the sandbox stops CocoaPods from copying
any framework, so the pod turns it off for the app target. SPM works with it on.

**Not tested yet:** a real iPhone or Android phone, an App Store upload, and Intel simulators. Section 10 says where
these belong.

## 3. What changes compared with jfinder

| jfinder today | python-mobile |
| --- | --- |
| Ruby script edits the Xcode project; run-script phase; script sandboxing turned off | Plain binary dependency. Script sandboxing is off only with CocoaPods |
| No Scrapy in the iOS simulator | Same packages on device and simulator |
| Python 3.14 on iOS, 3.13 on Android | Same Python version on both |
| Old pins on Android (lxml 5.3.0, cryptography 42.0.8) because of Chaquopy | Our own builds, same versions on both platforms |
| Scrapy held at 2.17 | Current Scrapy (2.20) |

## 4. Architecture

```
versions.toml ──► tools/ (build + package) ──► GitHub release assets ──► SPM / CocoaPods / Maven
                        ▲
packages/*/recipe.toml ─┘                                 │
                                                          ▼
          an app's requirements.txt ──► `python-mobile sync` ──► PythonPackages/ ──► the app
```

### iOS
- CPython is compiled from the python.org source for three targets: iPhone, arm64 simulator, Intel simulator.
  It uses CPython's own `MODULE_BUILDTYPE=static` option, so there is one framework instead of about 70.
- One make variable (`LIBHACL_HMAC_OBJS`) is overridden to avoid duplicate symbols at link time. No CPython source is
  patched by us.
- The standard library comes from the *installed* build, not the source folder. Only the installed copy has CPython's
  App Store fix, which removes the `itms-services` string that gets apps rejected.
- Each compiled package module becomes its own signed XCFramework, found through CPython's standard `.fwork` files.
- The file name, framework name and SPM target name must be identical and contain no dots. CocoaPods requires this.
- `Package.swift` lists every target explicitly. SPM caches a manifest that scans folders, and then misses new packages.
- The CocoaPods pod is a static framework, so linking happens in the app.

### Android
- Uses the official python.org Android build, checked against a fixed hash. We don't compile CPython for Android.
- C modules are stored as `lib/<abi>/libpy_<module>.so` and loaded from the APK by a small import hook.
- The standard library is one uncompressed zip that is copied once per version. The first start took 1.1 to 3.9 s on an
  emulator (up to 29 s on a Mac that was out of memory), later ones 0.1 to 0.5 s. Unpacking it as separate files took
  over 8 s. On a Galaxy S24 with Scrapy, the first start took 0.5 s, and 0.25 s since 0.2.0, which unpacks the packages
  with four threads.
- Python starts once per process. Android recreates activities, and a second start fails.
- Supports arm64-v8a and x86_64, Android 7 (API 24) and later. Official Python has no 32-bit Android build.

### Shared startup code
One small Python package, `python_mobile`, is used by both platforms for the import hook, logging and HTTPS
certificates. Neither platform gives Python a certificate store, so the library bundles `certifi`. It also bundles
`tzdata`, because apps can't count on reading the system's time zones.

## 5. Repository structure

```
python-mobile/
├── Package.swift                 generated; SPM requires it at the root
├── Specs/python-mobile/<ver>/    generated; CocoaPods index, one folder per release
├── versions.toml                 the only file that holds versions and checksums
├── native/CPythonRuntime/        C, used by both platforms: start Python, call it, convert values and errors
├── ios/
│   ├── Sources/PythonMobile/     Swift: public API
│   └── Tests/
├── android/
│   ├── runtime/                  Kotlin public API and JNI bridge (AAR)
│   └── gradle-plugin/            adds packages from an app's requirements.txt
├── python/src/python_mobile/     startup code shared by both platforms
├── packages/<name>/recipe.toml   one folder per ported package, plus patches if needed
├── tools/                        Python project (uv, src layout): the build and packaging code
│   ├── src/python_mobile_tools/{sources,build,package,publish,verify}/ and cli.py
│   └── tests/
├── device-tests/                 the same Python checks, run on both platforms
├── react-native/                 phase 6: npm package on top of the iOS and Android libraries
├── examples/{ios-spm,ios-cocoapods,android}/   phase 6 adds react-native/
├── docs/
└── .github/workflows/
```

Rules that keep it structured:
- Versions live only in `versions.toml`. Manifests are generated, and CI fails if they are out of date.
- Platform code never contains package-specific code. Anything special about a package goes in its recipe.
- In `tools/`, `sources → build → package → publish` may only depend in that direction, enforced by import-linter.

## 6. Package support

**Pure-Python packages** work unchanged, and most of PyPI is pure Python.

**Compiled packages** need a build for each platform. The tool uses our own build if there is one, and otherwise the
PyPI wheels if they exist for every device type. Some packages also come without compiled code; that version is the
fallback.

| Set | Packages to build | When |
| --- | --- | --- |
| Scrapy | lxml, cryptography, cffi, zope.interface, brotli, frostwork, pycares | Phase 3, built |
| Common | pydantic-core, orjson, PyYAML, Pillow (Android), regex, greenlet, msgpack, bcrypt, PyNaCl, rpds-py (iOS) | Phase 4, built |
| Data | pandas, contourpy, matplotlib; scipy needs a Fortran toolchain, so it comes last | After 1.0 |

- numpy already has wheels for both platforms, but its iOS wheel needs iOS 17 or later.
- cffi must be built by us for iPhone. jfinder found that the PyPI wheel crashes on a real device.

**How an app adds packages** (decided 2026-12-29): the developer lists them in `requirements.txt`. The packages come from
PyPI, and our own builds from our GitHub release. The library itself contains no packages, so nobody downloads what
they don't use, and no package needs a repository of its own.

| | What the developer does | State |
| --- | --- | --- |
| iOS with SPM | Runs `python-mobile sync` after changing `requirements.txt`, and commits the result | Built |
| iOS with CocoaPods | The same, then `pod install`. Or one line in the Podfile, and `pod install` does both | Built |
| Android | Nothing: the Gradle plugin does it during the build, and downloads the tools it needs | Built |

SPM can't fetch packages from PyPI by itself, because it blocks downloads while it builds. That is why it needs the
command.

If a package has no mobile build, the tool stops and names it, so the app never crashes later because of it. The
versions of our own builds are fixed for each release. The tool then picks versions of the other packages that work with
them.

**What can't work on a phone, in any library:**
- iOS forbids starting other processes, so `subprocess` and `multiprocessing` fail there. Android restricts them.
- Tools that drive a desktop browser (Selenium, Playwright) and desktop windows (tkinter) don't work.
- Installing compiled packages while the app is running doesn't work.

So "everything normal Python can do" means the full language, the standard library, pure-Python packages and the
ported compiled packages, minus this list.

### Django, Flask and other major libraries in React Native (phase 6)

The goal: a React Native developer installs one npm package and uses Python libraries from JavaScript, without writing
Swift or Kotlin. The names below are a proposal.

```js
import { Python } from "react-native-python-mobile";

// any function
const title = await Python.call("my_scraper", "fetch_title", "https://example.com");

// a whole Django, Flask or FastAPI project, reachable only from this phone
const server = await Python.serve("mysite.wsgi:application");
const books = await server.fetch("/api/books/").then((reply) => reply.json());
```

**Where Python runs**

| | Android | iOS |
| --- | --- | --- |
| Process | Its own: a service with `android:process=":python"` | The app's, on its own threads |
| If Python crashes | The app keeps running and starts Python again | The app closes too |
| In the background | Runs on only with a foreground service, which shows a notification | iOS pauses it with the app. The server starts again when the app returns |

iOS doesn't let an app start another process. The one exception is an app extension on iOS 26 or later, which the app
has to contain. It needs an extra target in Xcode, and a developer reported a 35 MB memory limit for one kind of
extension. Phase 6 tries it with Django and offers it as an option if it works. JavaScript code is the same either way.

**What gets tested**

| Group | Libraries | Compiled code they need |
| --- | --- | --- |
| Web frameworks | Django with its admin, migrations and SQLite; Django REST framework; Flask | MarkupSafe for Flask: PyPI has it for both platforms |
| Web framework | FastAPI | pydantic-core, from phase 4 |
| Servers | waitress for Django and Flask, uvicorn for FastAPI | None |
| Data and pages | SQLAlchemy, Jinja2, Beautiful Soup | None that is required |
| Network | Requests, HTTPX | None |
| Numbers and images | numpy, Pillow | numpy needs our own build for older iOS versions; Pillow for Android comes in phase 4 |

Each library gets a real task, not just an import: Django, for example, creates its database, logs in to its admin and
serves a page with static files. The results become a table of supported libraries in the README, and CI repeats the
tests for every release.

**What the package has to solve**
- Other apps on the phone can reach a local server, so each request needs a secret that changes at every start.
- Android and iOS block plain HTTP by default. The package allows it for `127.0.0.1` only.
- Python starts once per process, so a server has to stop and start again without restarting Python.
- Servers that start more processes don't work: gunicorn, uvicorn with several workers, and Django's automatic reload.
  The same goes for Celery workers.

## 7. Automatic Python updates

GitHub can't notify this repository about a tag in `python/cpython`, so a scheduled workflow checks every 6 hours.

1. Find the newest final 3.15.x tag. Skip alphas, betas and release candidates.
2. Wait until python.org has published the files, then verify their signatures.
3. Update `versions.toml` and regenerate the manifests.
4. Build CPython and every package, then run the device tests on simulator and emulator.
5. All green: raise the minor version, tag, and publish to SPM, CocoaPods and Maven.
6. Anything red: publish nothing and open an issue that links to the failed job. The current version stays the latest.

[RELEASING.md](RELEASING.md) describes how this works in detail, and what it needs.

**Version numbers**

| Change | Example | How |
| --- | --- | --- |
| New Python patch (3.15.3 → 3.15.4) | 1.2.0 → 1.3.0 | Automatic |
| Fix in this library, or a package update | 1.2.0 → 1.2.1 | Normal release |
| New Python series (3.15 → 3.16) | 1.x → 2.0.0 | You approve it (agreed 2026-12-29). An automatic issue reports the new series; a pull request would only fail, because packages and settings need work by hand |

The last row differs from "always raise the minor version", on purpose. Compiled packages built for 3.15 don't load in
3.16, and SPM and CocoaPods install minor updates by themselves. A minor bump there would break existing apps.

**Old versions keep working** because every release is fixed: its files are never changed or deleted, and each version
points to its own files by checksum.

## 8. Publishing

- **SPM:** Git tag plus an XCFramework zip attached to the GitHub release.
- **CocoaPods:** the public index stopped accepting new pods and versions on 2 December 2026. This repository acts as
  its own index, which costs users one extra `source` line.
- **Android:** Maven Central, which needs a free account and a signing key.
- **PyPI:** the name `python-mobile` belongs to an unrelated 2013 project. This affects only the helper tool, which
  would be published as `python-mobile-tools` or run from the repository.

## 9. Code quality, from the two skill repositories

**python-skills** (applies to `tools/` and `python/`):
- uv with a committed lockfile, and `src/` layout.
- Ruff strict profile and strict mypy, both pinned.
- pytest with branch coverage of at least 85%, plus deptry and import-linter.
- GitHub Actions pinned to commit hashes, minimal token permissions, zizmor, and one `all-checks-passed` gate.
- Dependabot with a 7-day delay on new versions.

**mobile-native-skills** (general guidance only, so the specifics here are ours):
- Python never runs on the main thread. The API is `async` in Swift and `suspend` in Kotlin.
- No strong reference cycles, and behaviour is defined for backgrounding and activity recreation.
- ProGuard rules ship inside the AAR.
- A privacy manifest ships inside the iOS framework. Apple requires one for OpenSSL.

## 10. Phases

Each phase ends with a check that has to pass before the next one starts.

| # | Work | Done when |
| --- | --- | --- |
| 0 | Repository, `versions.toml`, `tools/` skeleton, CI checks | CI is green on an empty build |
| 1 | iOS runtime: 3 targets, Swift API, SPM and CocoaPods | Both example apps pass the device tests on a simulator **and a real iPhone** |
| 2 | Android runtime: AAR, JNI bridge, Kotlin API | The example app passes the same tests on an emulator and a real phone |
| 3 | Scrapy: 7 ported packages | A real Scrapy crawl over HTTPS works on both platforms, on real devices |
| 4 | Any package from `requirements.txt`: `python-mobile sync`, Gradle plugin, common packages | Scrapy passes its checks on both platforms, added only through `requirements.txt` |
| 5 | Release and the Python update watcher | A trial update from 3.15.2 to 3.15.3 publishes by itself, and a deliberately broken one doesn't |
| 6 | React Native package, tested with Django, Flask, FastAPI and other major libraries (section 6) | A React Native example app uses each of them on both platforms, on real devices. On Android, Python runs in its own process |

**What is left:**
- Phase 0: nothing. The checks for iOS, Android 7 and Android 16 pass in CI. GitHub sometimes has no free Mac and
  cancels the iOS job; that job then has to be started again.
- Phase 1: passes in the simulator, and both example apps compile for a real iPhone. The run on a real iPhone is open.
- Phase 2: passes on emulators with Android 7 and Android 16. `x86_64` passes in CI.
  The run on a real phone is open.
- Phase 3: a crawl over HTTPS passes in the simulator and on emulators with Android 7 and Android 16. The run on real
  phones is open. The set has 48 packages; 7 of them are compiled by us, the others come from PyPI.
- Phase 4: on iOS, Scrapy passes all 28 checks through `requirements.txt` and `python-mobile sync`, with Swift Package
  Manager and with CocoaPods, and both apps compile for a real iPhone. A second app with Flask, numpy and a package
  built from source passes too. On Android, the Gradle plugin does the same during the build; complete apps pass with
  versions 8.13 and 9.2 of Android's own plugin. The ten common packages are built, and each has a check that runs in
  the example apps. The CocoaPods example gets its packages through the line in its Podfile. All 40 checks
  pass on emulators with Android 7 and Android 16, also in CI. The run on real phones is open.
- Phase 5: the release and the update watcher are built, and rehearsed on a Mac with an update from 3.15.2 to 3.15.3.
  Open: a rehearsal on GitHub, the accounts, the first release, and the trial update that publishes by itself.

## 11. Risks

| Risk | Plan |
| --- | --- |
| Apple objects to library files inside a framework | Upload a test build at the end of phase 1. Fallback: ship the standard library as a resource bundle; the API stays the same |
| On iOS a Python crash closes the whole app, because Python can't have its own process | Test the app extension of iOS 26 in phase 6. Fallback: run in the app's process, as phases 1 to 3 do |
| A new Python release breaks a package | The update isn't published until every package builds and passes |
| SPM downloads every file a package names, even unused ones | Solved: packages come from `python-mobile sync`, not from our library |
| Committing synced packages makes an app's repository large (Scrapy: about 40 MB per full change) | The README also describes committing only the lock file. After the first release, let the result point to our compiled files instead of containing them |
| Each iOS compiled module is a separate framework, which slows app launch | Phase 3: Scrapy's 18 frameworks add about 80 ms in the simulator (0.39 instead of 0.31 s). Measure on a real iPhone, again in phase 4, and set a limit |
| GitHub turns off schedules in public repositories after 60 days without activity | Have the watcher report its last run, and alert if it stops |
| App size: the example apps are about 15 MB to download on either platform | Trim unused files and report the size in every release |

## 12. Needed from you

1. Done: the repository is on `github.com/unofficialmohit/python-mobile`, and CI runs there.
2. To finish phases 1 and 2: an iPhone, an Android phone, and an Apple Developer team for a test upload.
3. To finish phase 5: a Maven Central account with a signing key, a PyPI account for `python-mobile-tools`, and a few
   settings on GitHub. [RELEASING.md](RELEASING.md#set-it-up-once) lists the steps.
4. Before phase 6: an npm account, and a decision on the package name.
