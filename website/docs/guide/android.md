---
description: Add python-mobile to an Android app with its Gradle plugin.
---

# Install on Android

python-mobile runs on Android 7 (API 24) and later, on 64-bit devices and emulators.

## Add the plugin

Add the plugin to your **app's** `build.gradle.kts`. It adds the library too, and it is on Maven Central.

```kotlin title="app/build.gradle.kts"
plugins {
    id("com.android.application")
    id("io.github.unofficialmohit.python-mobile") version "%VERSION%"
}
```

If Gradle doesn't find the plugin, let it look for plugins on Maven Central too:

```kotlin title="settings.gradle.kts"
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
```

It works with versions 8 and 9 of the Android Gradle plugin. Complete apps are tested with 8.13 and 9.5, and with
`compileSdk` 34 to 37.

## Limit the processors

Python has no 32-bit version for Android. If your app contains other native libraries, limit it to the processors that
Python runs on:

```kotlin title="app/build.gradle.kts"
android {
    defaultConfig {
        ndk { abiFilters += listOf("arm64-v8a", "x86_64") }
    }
}
```

## Add your Python code

Put your modules into `app/src/main/assets/python`:

```python title="app/src/main/assets/python/greetings.py"
def greet(name):
    return f"Hello {name}"
```

They can also stay in [any other folder](/guide/python-code#android), for example one that your iOS app uses too.

## Call it

`start`, `call` and `run` are suspending functions, so call them from a coroutine. This example uses AndroidX's
`lifecycleScope`:

```kotlin
import android.os.Bundle
import android.widget.TextView
import androidx.activity.ComponentActivity
import androidx.lifecycle.lifecycleScope
import io.github.unofficialmohit.pythonmobile.Python
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val view = TextView(this).also(::setContentView)
        lifecycleScope.launch {
            Python.start(applicationContext)
            view.text = Python.call("greetings", "greet", "Ada").stringValue
        }
    }
}
```

## Internet access

If your Python code uses the network, declare it in your manifest:

```xml title="app/src/main/AndroidManifest.xml"
<uses-permission android:name="android.permission.INTERNET" />
```

The library itself adds only `ACCESS_NETWORK_STATE`, which some packages need to find the DNS servers. Android doesn't
ask the user about either.

## The first start

Python's library and your packages are copied out of the APK once after every install or update. With Scrapy and its 47
packages that took 0.25 seconds on a Galaxy S24, and 0.15 in a [smaller app](/guide/app-size). Later starts took 0.06.
Emulators and older phones need longer. So start Python early, for example while your first screen appears.

## Next steps

- [Calling Python](/guide/calling-python): values, errors and threads
- [Packages from PyPI](/guide/packages#android): `requirements.txt` and Gradle
- [Gradle plugin](/reference/gradle-plugin): all settings and tasks
