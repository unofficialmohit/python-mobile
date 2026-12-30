package io.github.unofficialmohit.pythonmobile.example

import android.app.Activity
import android.os.Bundle
import android.util.Log
import android.widget.ArrayAdapter
import android.widget.ListView
import io.github.unofficialmohit.pythonmobile.Python
import io.github.unofficialmohit.pythonmobile.PythonException
import kotlin.time.measureTime
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.MainScope
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import org.json.JSONObject

/** Runs the checks in device-tests/, which are this app's `assets/python` folder, and shows their results. */
class MainActivity : Activity(), CoroutineScope by MainScope() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val lines = ArrayAdapter<String>(this, android.R.layout.simple_list_item_1)
        setContentView(ListView(this).apply { fitsSystemWindows = true; adapter = lines })
        launch {
            for (result in runChecks()) {
                lines.add("${if (result.ok) "✓" else "✗"} ${result.name}\n${result.detail}")
                result.report()
            }
            Log.i(TAG, "DEVICE_TESTS_FINISHED")
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        cancel()
    }

    private suspend fun runChecks(): List<CheckResult> =
        try {
            val duration = measureTime { Python.start(this) }
            val results = Python.call("device_checks", "run").arrayValue.orEmpty()
            listOf(CheckResult("start", true, "${duration.inWholeMilliseconds} ms")) +
                results.map {
                    CheckResult(
                        name = it["name"]?.stringValue.orEmpty(),
                        ok = it["ok"]?.boolValue == true,
                        detail = it["detail"]?.stringValue.orEmpty(),
                    )
                }
        } catch (error: PythonException) {
            listOf(CheckResult("start", false, error.message.orEmpty()))
        }
}

private const val TAG = "python-mobile"

private class CheckResult(val name: String, val ok: Boolean, val detail: String) {
    /** Lets `python-mobile-tools verify-android` read the result. */
    fun report() {
        // the system log cuts entries off at about 4000 bytes; the end of a traceback says the most
        val entry = JSONObject(mapOf("name" to name, "ok" to ok, "detail" to detail.takeLast(1000)))
        Log.i(TAG, "DEVICE_TEST $entry")
    }
}
