---
description: Every public type and function of python-mobile for Swift.
---

# Swift

```swift
import PythonMobile
```

Everything is `Sendable`, and every call is `async`.

## Python

### `Python.shared`

The interpreter inside this app. A process can hold only one.

### `start(_:)`

```swift
func start(_ configuration: PythonConfiguration = PythonConfiguration()) async throws
```

Starts the interpreter. Calling it again does nothing: the first configuration stays in use. Python can't be restarted
in the same process, so a failed start fails the same way every time.

### `call(_:_:_:keywords:)`

```swift
@discardableResult
func call(
  _ module: String,
  _ function: String,
  _ arguments: any PythonConvertible...,
  keywords: [String: any PythonConvertible] = [:]
) async throws -> PythonValue
```

Imports `module`, calls its `function` and returns the result. Throws `PythonError.exception` when the Python code
raises.

### `run(_:)`

```swift
func run(_ source: String) async throws
```

Runs statements in Python's `__main__` module. Names defined there stay available for later calls.

## PythonConfiguration

```swift
init(
  modulePaths: [URL]? = nil,
  environment: [String: String] = [:],
  output: Output = .systemLog
)
```

| | |
| --- | --- |
| `modulePaths` | Folders with the app's own Python modules, searched before everything else. By default the folder `python` in the app's resources, if there is one |
| `environment` | Values for Python's `os.environ` |
| `output` | `.systemLog`: `print` writes to the system log, visible in Xcode and Console. `.standardOutput`: it writes to the app's standard output |

## PythonValue

A value that crossed the border between Swift and Python.

```swift
enum PythonValue: Equatable, Sendable {
  case none
  case bool(Bool)
  case int(Int)
  case double(Double)
  case string(String)
  case bytes(Data)
  case array([PythonValue])
  case dictionary([String: PythonValue])
}
```

| Property | Type |
| --- | --- |
| `isNone` | `Bool` |
| `boolValue` | `Bool?` |
| `intValue` | `Int?` |
| `doubleValue` | `Double?`, also when Python returned an `int` |
| `stringValue` | `String?` |
| `bytesValue` | `Data?` |
| `arrayValue` | `[PythonValue]?` |
| `dictionaryValue` | `[String: PythonValue]?` |

`value["key"]` and `value[0]` return an item, or `nil` if the value is no dictionary or array, has no such key, or is
shorter.

## PythonConvertible

The types that can be passed to Python: `Bool`, `Int`, `Double`, `String`, `Data`, `URL`, `PythonValue`, and optionals,
arrays and dictionaries with text keys of those. A `URL` of a file becomes its path, any other its address.

Make a type of your own convertible:

```swift
struct Book {
  let title: String
  let price: Double
}

extension Book: PythonConvertible {
  var pythonValue: PythonValue {
    .dictionary(["title": .string(title), "price": .double(price)])
  }
}
```

## PythonError

| Case | Meaning |
| --- | --- |
| `.notStarted` | `start` has not been called |
| `.startFailed(String)` | The interpreter could not start |
| `.exception(type:message:traceback:)` | Python code raised an exception |
| `.unsupportedResult(String)` | The result holds something that has no Swift counterpart, or is nested more than 200 levels deep |

`localizedDescription` gives a readable text for each.
