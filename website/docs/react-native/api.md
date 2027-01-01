---
description: Every function and type of python-mobile-react-native.
---

# TypeScript API

```ts
import { keywords, Python, PythonError, PythonException } from 'python-mobile-react-native';
```

## Python

### `Python.call`

```ts
function call<Result = PythonValue>(
  moduleName: string,
  name: string,
  args?: readonly PythonArgument[],
  named?: PythonKeywords
): Promise<Result>;
```

Imports a module, calls one of its functions and returns the result. A coroutine, which an `async def` function returns,
runs until it ends. Rejects with a `PythonException` when the Python code raises.

The arguments are converted before the call returns its promise, so later changes to your objects have no effect.

### `Python.module`

```ts
function module<Functions = AnyPythonFunctions>(name: string): PythonModule<Functions>;
```

Returns an object with the functions of a Python module, for calls that TypeScript checks. Each function returns a
promise. Pass arguments by name with `keywords`, after all other arguments.

### `Python.run`

```ts
function run(source: string): Promise<void>;
```

Runs statements in Python's `__main__` module. Names defined there stay available for later calls.

### `Python.start`

```ts
function start(configuration?: PythonConfiguration): Promise<void>;
```

Starts the interpreter. `call` and `run` do that by themselves, so this is only needed for a configuration, or to have
the start behind you before the first call. Calling it again does nothing: the first configuration stays in use. A failed
start fails the same way every time.

## keywords

```ts
function keywords<const Values extends PythonKeywords>(values: Values): Keywords<Values>;
```

Passes arguments by name to a function of `Python.module`.

## PythonConfiguration

| | |
| --- | --- |
| `environment` | `Record<string, string>`: values for Python's `os.environ` |
| `modulePaths` | `string[]`: folders with more Python modules, for example ones that the app has downloaded. Python searches them before the modules that are part of the app |

## PythonValue

A value that Python returned.

| Python | JavaScript |
| --- | --- |
| `None` | `null` |
| `bool` | `boolean` |
| `int` | `number`, or `bigint` outside of the range that `number` holds exactly |
| `float` | `number` |
| `str` | `string` |
| `bytes`, `bytearray` | `Uint8Array` |
| `list`, `tuple`, `set`, `frozenset` | array |
| `dict` with text keys | object |

## PythonArgument

A value that can be passed to Python: `null`, `undefined`, `boolean`, `number`, `bigint`, `string`, `ArrayBuffer`, typed
arrays, and arrays and plain objects of those.

`undefined` becomes `None`, but an object's property with that value is left out.

## PythonError

The base class of all errors from this library. Its `code` is one of these:

| Code | Meaning |
| --- | --- |
| `ERR_PYTHON_START` | The interpreter could not start |
| `ERR_PYTHON_EXCEPTION` | Python code raised an exception. The error is a `PythonException` |
| `ERR_PYTHON_UNSUPPORTED_RESULT` | The result holds something that has no JavaScript counterpart |
| `ERR_PYTHON_BRIDGE` | The connection between JavaScript and Python failed |

## PythonException

Python code raised an exception. It extends `PythonError` with three properties:

| | |
| --- | --- |
| `type` | The name of the exception's class, such as `ValueError` or `json.decoder.JSONDecodeError` |
| `description` | What `str(exception)` returns |
| `traceback` | The text that Python itself would print |
