package io.github.unofficialmohit.pythonmobile

import android.app.Activity
import android.app.Application
import android.os.Bundle
import android.util.Log
import java.util.concurrent.Executors

/**
 * Tells `python_mobile.lifecycle` when the app goes to the background and when it comes back.
 *
 * The app is in the background while none of its activities is visible. Android reports them on the main thread. That
 * one must not wait for Python's lock, so Python is called on another thread. It isn't the one for the app's own calls,
 * because a long call would delay the events.
 */
internal class AppEvents : Application.ActivityLifecycleCallbacks {
    private val executor = Executors.newSingleThreadExecutor { Thread(null, it, "python-events", Python.STACK_SIZE) }

    // both used only on the main thread
    private val visible = mutableSetOf<Activity>()
    private var isPaused = false

    override fun onActivityStarted(activity: Activity) {
        visible += activity
        if (!isPaused) return
        isPaused = false
        notify("resume")
    }

    override fun onActivityStopped(activity: Activity) {
        visible -= activity
        // a change such as a turned screen stops the activity only to replace it
        if (isPaused || visible.isNotEmpty() || activity.isChangingConfigurations) return
        isPaused = true
        notify("pause")
    }

    private fun notify(event: String) {
        executor.execute {
            try {
                Interpreter.call("python_mobile.lifecycle", "notify", listOf(PythonValue.of(event)), emptyMap())
            } catch (error: PythonException) {
                Log.w("python-mobile", "Python doesn't know of the event $event", error)
            }
        }
    }

    override fun onActivityCreated(activity: Activity, savedInstanceState: Bundle?) = Unit

    override fun onActivityResumed(activity: Activity) = Unit

    override fun onActivityPaused(activity: Activity) = Unit

    override fun onActivitySaveInstanceState(activity: Activity, outState: Bundle) = Unit

    override fun onActivityDestroyed(activity: Activity) = Unit
}
