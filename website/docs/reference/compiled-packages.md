---
description: The packages with compiled code that python-mobile builds for iOS and Android.
---

# Compiled packages

Most packages on PyPI are written only in Python, and all of those work. Many others offer compiled code for iOS or
Android themselves. For these, python-mobile has builds of its own:

| Package | Platforms | What it is for |
| --- | --- | --- |
| `bcrypt` | iOS, Android | Hashing passwords |
| `brotli` | iOS, Android | Brotli compression |
| `cffi` | iOS, Android | Calling C code, which other packages need |
| `cryptography` | iOS, Android | Encryption and certificates |
| `frostwork` | iOS, Android | Fast HTML extraction, needed by Scrapy |
| `greenlet` | iOS, Android | Lightweight threads, needed by SQLAlchemy |
| `lxml` | iOS, Android | XML and HTML |
| `msgpack` | iOS, Android | The MessagePack format |
| `orjson` | iOS, Android | Fast JSON |
| `pillow` | Android | Images. For iOS, PyPI has it already |
| `pycares` | iOS, Android | DNS lookups |
| `pydantic-core` | iOS, Android | Needed by `pydantic` |
| `pynacl` | iOS, Android | Encryption with libsodium |
| `pyyaml` | iOS, Android | YAML |
| `regex` | iOS, Android | Regular expressions with more features |
| `rpds-py` | iOS | Needed by `jsonschema`. For Android, PyPI has it already |
| `zope.interface` | iOS, Android | Needed by Twisted |

Each release has one version of each. When you list one of these packages, or another package needs it, that version is
used.

`pillow` draws the letters of Arabic, Hindi and similar scripts one by one, without joining them.

## How a version is chosen

For each package, the first of these that fits is used:

1. python-mobile's own build
2. the compiled files on PyPI, if they exist for every device type
3. the version without compiled code
4. the source, if that has no compiled code either

If nothing fits, the build stops and names the package.

## Add another package

A new package needs a recipe, which is a short file with its source and settings. The
[development guide](https://github.com/unofficialmohit/python-mobile/blob/main/docs/DEVELOPMENT.md#packages) explains how
to write one, and [existing ones](https://github.com/unofficialmohit/python-mobile/tree/main/packages) are examples.
