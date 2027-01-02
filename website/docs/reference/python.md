---
description: What python-mobile offers to the Python code inside an app.
---

# Python

```python
from python_mobile.lifecycle import on_pause, on_resume
```

The module `python_mobile` is part of every app. It doesn't exist on your computer.

## python_mobile.lifecycle

### `on_pause`

```python
def on_pause(function): ...
```

Calls a function without arguments whenever the app goes to the background: when another app comes to the front, the
user goes to the home screen, or the phone is locked.

Keep it short. iOS waits for your functions, but not longer than about 30 seconds, and stops the whole app afterwards.
Everything goes on when the app comes back. Android can end an app in the background at any time.

### `on_resume`

```python
def on_resume(function): ...
```

Calls a function without arguments whenever the app comes back. On iOS that can include the moment in which the app
opens for the first time, if Python already runs then.

### How the functions run

Both return the function, so they work as decorators too:

```python
@on_pause
def save():
    Path(FILE).write_text(json.dumps(state))
```

- **Order:** one after another, in the order in which you added them. Adding the same function again changes nothing.
- **Thread:** all on one thread that exists only for them, not on Python's main thread. They don't block your interface,
  and don't wait for a call that is still running. An SQLite connection works only in the thread that opened it, so open
  one of its own there.
- **Errors:** the traceback goes to the system log, and the other functions run.

The module with your functions has to be imported first. That happens with the first call to it.

[Run a server](/guide/server) shows a complete example.
