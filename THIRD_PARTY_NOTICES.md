# Third-party software

The code in this repository is MIT licensed. The binaries it builds also contain the software below. An app that ships
them has to follow these licences too, usually by showing them on an acknowledgements screen.

| Software | Licence |
| --- | --- |
| [CPython](https://docs.python.org/3/license.html) | PSF License 2.0 |
| [OpenSSL](https://openssl-library.org/source/license/) | Apache 2.0 |
| [libffi](https://github.com/libffi/libffi/blob/master/LICENSE) | MIT |
| [bzip2](https://sourceware.org/bzip2/) | bzip2 licence (BSD style) |
| [XZ Utils (liblzma)](https://tukaani.org/xz/) | 0BSD |
| [Zstandard](https://github.com/facebook/zstd/blob/dev/LICENSE) | BSD 3-Clause |
| [mpdecimal](https://www.bytereef.org/mpdecimal/) (iOS only) | BSD 2-Clause |
| [Expat](https://github.com/libexpat/libexpat), [HACL*](https://github.com/hacl-star/hacl-star), [mimalloc](https://github.com/microsoft/mimalloc) (inside CPython) | MIT / Apache 2.0 |
| [SQLite](https://sqlite.org/copyright.html) (Android only; iOS has its own) | Public domain |
| [certifi](https://github.com/certifi/python-certifi) | MPL 2.0 |
| [tzdata](https://github.com/python/tzdata) | Apache 2.0; the time zone data is in the public domain |

The Android library also depends on [kotlinx.coroutines](https://github.com/Kotlin/kotlinx.coroutines) (Apache 2.0).

## Compiled packages

These are only in apps that list them in `requirements.txt`, or that use a package which needs them. Everything else in
that file comes from PyPI, where each package names its licence.

| Licence | Packages |
| --- | --- |
| BSD 3-Clause | lxml |
| MIT | brotli, pycares, pydantic-core, PyYAML, rpds-py |
| MIT-0 | cffi |
| MIT-CMU | Pillow |
| MIT and PSF License 2.0 | greenlet |
| Apache 2.0 | bcrypt, frostwork, msgpack, PyNaCl |
| Apache 2.0 and CNRI-Python | regex |
| MPL 2.0, and Apache 2.0 or MIT | orjson |
| Apache 2.0, or a BSD licence if you prefer | cryptography |
| ZPL 2.1 | zope.interface |

Compiled into them:

| Software | In | Licence |
| --- | --- | --- |
| [libxml2, libxslt](https://gitlab.gnome.org/GNOME) | lxml | MIT |
| [GNU libiconv](https://www.gnu.org/software/libiconv/) (Android only) | lxml | LGPL 2.1 or later |
| [c-ares](https://c-ares.org) | pycares | MIT |
| [Brotli](https://github.com/google/brotli) | brotli | MIT |
| [libffi](https://github.com/libffi/libffi) | cffi | MIT |
| [OpenSSL](https://openssl-library.org/source/license/) (iOS; Android shares Python's) | cryptography | Apache 2.0 |
| [libsodium](https://github.com/jedisct1/libsodium/blob/master/LICENSE) | PyNaCl | ISC |
| [LibYAML](https://github.com/yaml/libyaml) | PyYAML | MIT |
| [yyjson](https://github.com/ibireme/yyjson) | orjson | MIT |
| [libjpeg-turbo](https://github.com/libjpeg-turbo/libjpeg-turbo/blob/main/LICENSE.md) (Android) | Pillow | IJG and BSD 3-Clause |
| [OpenJPEG](https://github.com/uclouvain/openjpeg) (Android) | Pillow | BSD 2-Clause |
| [libtiff](https://libtiff.gitlab.io/libtiff/project/license.html) (Android) | Pillow | libtiff licence (BSD style) |
| [libwebp](https://chromium.googlesource.com/webm/libwebp) (Android) | Pillow | BSD 3-Clause |
| [libavif](https://github.com/AOMediaCodec/libavif/blob/main/LICENSE), [libaom](https://aomedia.googlesource.com/aom/) (Android) | Pillow | BSD 2-Clause; libaom also has the AOMedia Patent License 1.0 |
| [FreeType](https://freetype.org/license.html) (Android) | Pillow | FreeType License, which asks for a credit in the app |
| [Little CMS](https://github.com/mm2/Little-CMS) (Android) | Pillow | MIT |
| [LLVM's libc++](https://libcxx.llvm.org) (Android) | greenlet | Apache 2.0 with LLVM exception |
| Rust crates, listed in each package's `Cargo.lock` | bcrypt, cryptography, frostwork, orjson, pydantic-core, rpds-py | Mostly MIT or Apache 2.0; ICU4X uses the Unicode licence |

libiconv is the only one under the LGPL. That licence asks an app to say that it uses libiconv, to point to its source,
and to let users replace it. For that reason it stays a file of its own in the app instead of being part of another one.

The build tools take all of these from CPython's own release and from the versions in [versions.toml](versions.toml) and
[packages/](packages). Pillow for iOS comes from PyPI, which lists the libraries in it.
