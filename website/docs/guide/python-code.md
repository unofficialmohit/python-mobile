---
description: Where your own Python modules belong on iOS and Android.
---

# Your Python code

Your modules live in a folder named `python`. Everything in it becomes part of the app: modules, packages with an
`__init__.py`, and other files such as JSON.

```text
python/
├── greetings.py
└── shop/
    ├── __init__.py
    └── prices.json
```

A file next to your code is a real file on the phone. Read it relative to the module:

```python title="python/shop/__init__.py"
import json
from pathlib import Path

PRICES = json.loads((Path(__file__).parent / "prices.json").read_text())


def price(name):
    return PRICES[name]
```

Call it as `shop` and `price`. A module inside a package has its full name, such as `shop.orders`.

## iOS

Add the folder to your app target. In Xcode, choose **Create folder references**, so that it stays a folder. A new file
in it then becomes part of the next build by itself.

To use other folders, or more than one, name them when you start Python:

```swift
let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
let extra = documents.appendingPathComponent("scripts")
try await Python.shared.start(PythonConfiguration(modulePaths: [extra]))
```

`modulePaths` replaces the default. To keep the folder `python` of the app, list it too.

## Android

The default is `src/main/assets/python`. With the plugin's setting `modules`, your code can stay anywhere, for example
in one folder for both platforms:

```kotlin title="app/build.gradle.kts"
pythonMobile {
    modules.from("../python")
}
```

A folder's contents are copied into the app. Single files work too.

:::warning Folders that start with an underscore
Android leaves out folders whose name starts with `_`, so avoid those.
:::

## Statements without a module

`run` executes statements in Python's `__main__` module. Names defined there stay available for later calls:

```swift
try await Python.shared.run("import math; answer = math.factorial(5)")
```

```kotlin
Python.run("import math; answer = math.factorial(5)")
```

## Environment variables

Both platforms can set values for `os.environ` when Python starts:

```swift
try await Python.shared.start(PythonConfiguration(environment: ["API_URL": "https://example.com"]))
```

```kotlin
Python.start(context, PythonConfiguration(environment = mapOf("API_URL" to "https://example.com")))
```
