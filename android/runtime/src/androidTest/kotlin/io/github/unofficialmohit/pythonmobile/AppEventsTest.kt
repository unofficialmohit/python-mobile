package io.github.unofficialmohit.pythonmobile

import android.app.Activity
import android.content.pm.ActivityInfo
import android.os.ParcelFileDescriptor
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import kotlin.concurrent.thread
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

/** Opens and leaves a real activity, because only Android knows the order of its calls. */
@RunWith(AndroidJUnit4::class)
class AppEventsTest {
    class EmptyActivity : Activity() {
        override fun onStart() {
            super.onStart()
            current = this
            isVisible = true
        }

        override fun onStop() {
            super.onStop() // tells AppEvents
            isVisible = false
        }
    }

    private val instrumentation = InstrumentationRegistry.getInstrumentation()

    @Before
    fun openTheApp() {
        startPython()
        runBlocking { Python.run(EVENTS) }
        open()
        // the app may have been in the background since the test before
        runBlocking { Python.run("import time; time.sleep(0.5); events.clear()") }
    }

    @After
    fun leaveTheApp() = pressHome()

    @Test
    fun functionsRunWhenTheAppLeavesAndComesBack() {
        pressHome()
        // the call itself keeps the Python thread busy while it waits
        assertEquals(listOf("pause"), waitForEvents(1))
        open()
        assertEquals(listOf("pause", "resume"), waitForEvents(2))
        pressHome()
        assertEquals(listOf("pause", "resume", "pause"), waitForEvents(3))
    }

    @Test
    fun aTurnedScreenIsNoEvent() {
        val before = current
        instrumentation.runOnMainSync {
            before?.requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_REVERSE_LANDSCAPE
        }
        waitUntil("the activity is replaced") { current !== before }
        pressHome()
        assertEquals(listOf("pause"), waitForEvents(1))
    }

    @Test
    fun theInterfaceDoesNotWaitForPython() {
        // unlike CDLL, PyDLL keeps Python's lock
        val busy = thread { runBlocking { Python.run("import ctypes; ctypes.PyDLL('libc.so').sleep(8)") } }
        Thread.sleep(500)
        pressHome()
        waitUntil("the activity has stopped") { !isVisible }
        assertTrue("the activity stopped only when Python's lock was free", busy.isAlive)
        busy.join()
        assertEquals(listOf("pause"), waitForEvents(1))
    }

    private fun open() = shell("am start -W -n ${instrumentation.context.packageName}/${EmptyActivity::class.java.name}")

    private fun pressHome() = shell("input keyevent KEYCODE_HOME")

    private fun shell(command: String) {
        val output = instrumentation.uiAutomation.executeShellCommand(command)
        ParcelFileDescriptor.AutoCloseInputStream(output).use { it.readBytes() } // until the command has finished
    }

    private fun waitUntil(goal: String, isReached: () -> Boolean) {
        for (attempt in 1..200) if (isReached()) return else Thread.sleep(50)
        throw AssertionError("10 seconds were not enough until $goal")
    }

    private fun waitForEvents(count: Int): List<String?> =
        runBlocking { Python.call("__main__", "wait_for_events", count) }.arrayValue.orEmpty().map { it.stringValue }

    private companion object {
        @Volatile var current: EmptyActivity? = null
        @Volatile var isVisible = false

        /** Each event has a function that fails before the one that counts. */
        val EVENTS =
            """
            if "events" not in globals():
                import threading
                from python_mobile.lifecycle import on_pause, on_resume

                events = []
                changed = threading.Condition()

                def record(event):
                    with changed:
                        events.append(event)
                        changed.notify_all()

                def wait_for_events(count):
                    with changed:
                        changed.wait_for(lambda: len(events) >= count, timeout=10)
                        return events

                def fail():
                    raise ValueError("on purpose")

                on_pause(fail)
                on_pause(lambda: record("pause"))
                on_resume(fail)
                on_resume(lambda: record("resume"))
            """.trimIndent()
    }
}
