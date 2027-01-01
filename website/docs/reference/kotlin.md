---
description: Every public type and function of python-mobile for Kotlin.
---

# Kotlin

```kotlin
import io.github.unofficialmohit.pythonmobile.Python
```

`start`, `call` and `run` are suspending functions. You can call them from any coroutine, also on the main thread.

## Python

### `start`

```kotlin
suspend fun start(context: Context, configuration: PythonConfiguration = PythonConfiguration())
```

Starts the interpreter. Calling it again does nothing: the first configuration stays in use. Python can't be restarted
in the same process, so a failed start fails the same way every time. Throws `PythonException.StartFailed`.

### `call`

```kotlin
suspend fun call(
    module: String,
    function: String,
    vararg arguments: Any?,
    keywords: Map<String, Any?> = emptyMap(),
): PythonValue
```

Imports `module`, calls its `function` and returns the result. Throws `PythonException.Raised` when the Python code
raises, and an `IllegalArgumentException` for an argument that [can't be converted](#pythonvalueof).

### `run`

```kotlin
suspend fun run(source: String)
```

Runs statements in Python's `__main__` module. Names defined there stay available for later calls.

## PythonConfiguration

```kotlin
class PythonConfiguration(
    val modulePaths: List<File>? = null,
    val environment: Map<String, String> = emptyMap(),
)
```

| | |
| --- | --- |
| `modulePaths` | Folders with the app's own Python modules, searched before everything else. By default the folder `python` in the app's assets, if there is one |
| `environment` | Values for Python's `os.environ` |

## PythonValue

A value that crossed the border between Kotlin and Python.

| Property | Type |
| --- | --- |
| `isNone` | `Boolean` |
| `boolValue` | `Boolean?` |
| `intValue` | `Long?` |
| `doubleValue` | `Double?`, also when Python returned an `int` |
| `stringValue` | `String?` |
| `bytesValue` | `ByteArray?` |
| `arrayValue` | `List<PythonValue>?` |
| `dictionaryValue` | `Map<String, PythonValue>?` |

`value["key"]` and `value[0]` return an item, or `null` if the value is no dictionary or array, has no such key, or is
shorter.

### `PythonValue.of`

Converts a Kotlin value. `call` does this with every argument, so you rarely need it. It accepts:

- `null`, booleans, numbers, text and byte arrays
- files, as their path
- lists and other `Iterable`s, arrays, and maps with `String` keys

Anything else throws an `IllegalArgumentException`. `PythonValue.NONE` is Python's `None`.

## PythonException

A sealed class, so a `when` can cover every case.

| Class | Meaning |
| --- | --- |
| `NotStarted` | `start` has not been called |
| `StartFailed` | The interpreter could not start |
| `Raised` | Python code raised an exception |
| `UnsupportedResult` | The result holds something that has no Kotlin counterpart, or is nested more than 200 levels deep |

`Raised` has three properties:

| | |
| --- | --- |
| `type` | The name of the exception's class, such as `ValueError` or `json.decoder.JSONDecodeError` |
| `description` | What `str(exception)` returns |
| `traceback` | The text that Python itself would print |
